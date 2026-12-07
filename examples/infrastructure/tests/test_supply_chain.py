"""Build evidence: reproducible digests, SLSA provenance, and an SBOM that matches the image."""

from __future__ import annotations

import json
import os
import re
import subprocess
import tarfile
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from conftest import DOCKER_DIR, ROOT, require_docker, run

# 2026-01-01T00:00:00Z. In CI, use the commit time: git log -1 --format=%ct
SOURCE_DATE_EPOCH = "1767225600"
PROVENANCE_V1 = "https://slsa.dev/provenance/v1"
SPDX = "https://spdx.dev/Document"


@pytest.fixture(scope="module")
def builder() -> Iterator[list[str]]:
    """Builder arguments for OCI output with attestations.

    The default builder exports OCI layouts only with the containerd image store (the default
    for new Docker Engine 29 installs). Otherwise, use a temporary docker-container builder.
    """
    require_docker()
    status = run("docker", "info", "--format", "{{json .DriverStatus}}")
    if "io.containerd.snapshotter" in status:
        yield []
        return
    name = f"es-supply-chain-{uuid.uuid4().hex[:8]}"
    run("docker", "buildx", "create", "--name", name, "--driver", "docker-container")
    try:
        yield ["--builder", name]
    finally:
        run("docker", "buildx", "rm", "--force", name, check=False)


def build_oci(builder: list[str], dest: Path, *extra: str, epoch: str | None = None) -> Path:
    """Build the demo image into an OCI layout directory and return it."""
    env = dict(os.environ)
    env.pop("SOURCE_DATE_EPOCH", None)
    output = f"type=oci,dest={dest}.tar"
    if epoch is not None:
        env["SOURCE_DATE_EPOCH"] = epoch
        output += ",rewrite-timestamp=true"
    run(
        "docker", "buildx", "build", *builder, "--quiet", "--no-cache", *extra,
        "--output", output, str(DOCKER_DIR), env=env, timeout=600,
    )  # fmt: skip
    dest.mkdir()
    with tarfile.open(f"{dest}.tar") as archive:
        archive.extractall(dest, filter="data")
    return dest


def blob(layout: Path, digest: str) -> Any:
    return json.loads((layout / "blobs" / "sha256" / digest.removeprefix("sha256:")).read_text())


def top_digest(layout: Path) -> str:
    digest: str = json.loads((layout / "index.json").read_text())["manifests"][0]["digest"]
    return digest


def attestations(layout: Path) -> tuple[str, dict[str, Any]]:
    """Return the image manifest digest and the in-toto statements attached to it."""
    index = blob(layout, top_digest(layout))
    image = next(m for m in index["manifests"] if m["platform"]["os"] == "linux")
    statements: dict[str, Any] = {}
    for entry in index["manifests"]:
        annotations = entry.get("annotations", {})
        if annotations.get("vnd.docker.reference.type") != "attestation-manifest":
            continue
        assert annotations["vnd.docker.reference.digest"] == image["digest"]
        for layer in blob(layout, entry["digest"])["layers"]:
            statement = blob(layout, layer["digest"])
            statements[statement["predicateType"]] = statement
    return image["digest"], statements


def test_pinned_inputs_and_a_fixed_timestamp_give_the_same_digest_twice(
    builder: list[str], tmp_path: Path
) -> None:
    fixed = ("--provenance=false",)
    pinned = [
        top_digest(build_oci(builder, tmp_path / f"pinned-{n}", *fixed, epoch=SOURCE_DATE_EPOCH))
        for n in (1, 2)
    ]
    unpinned = [top_digest(build_oci(builder, tmp_path / f"unpinned-{n}", *fixed)) for n in (1, 2)]
    assert pinned[0] == pinned[1], "two clean builds of the same commit should be identical"
    assert unpinned[0] != unpinned[1], "without SOURCE_DATE_EPOCH, timestamps change the digest"


@pytest.fixture(scope="module")
def attested(builder: list[str], tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_oci(
        builder,
        tmp_path_factory.mktemp("attested") / "image",
        "--provenance=mode=max",
        "--sbom=true",
        "--build-arg",
        "PROBE_VALUE=visible-in-max-provenance",
        epoch=SOURCE_DATE_EPOCH,
    )


def test_provenance_names_the_exact_base_image_and_source_revision(attested: Path) -> None:
    _, statements = attestations(attested)
    provenance = statements[PROVENANCE_V1]["predicate"]
    pinned = re.search(r"@sha256:([0-9a-f]{64})", (DOCKER_DIR / "Dockerfile").read_text())
    assert pinned is not None
    resolved = provenance["buildDefinition"]["resolvedDependencies"]
    base = [d for d in resolved if d["uri"].startswith("pkg:docker/python@")]
    assert [d["digest"]["sha256"] for d in base] == [pinned.group(1)]

    head = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=False
    )
    if head.returncode != 0:
        pytest.skip("not a git checkout, so BuildKit records no source revision")
    vcs = provenance["runDetails"]["metadata"]["buildkit_metadata"]["vcs"]
    assert vcs["revision"] == head.stdout.strip()


def test_max_provenance_records_build_arguments(attested: Path, tmp_path: Path) -> None:
    # Fine for provenance, fatal for secrets: anyone who can pull the image can read this.
    _, statements = attestations(attested)
    request = statements[PROVENANCE_V1]["predicate"]["buildDefinition"]["externalParameters"]
    assert "visible-in-max-provenance" in json.dumps(request)


def test_sbom_lists_the_packages_the_image_actually_runs(attested: Path, demo_image: str) -> None:
    _, statements = attestations(attested)
    sbom = statements[SPDX]["predicate"]
    assert sbom["spdxVersion"].startswith("SPDX-")
    versions = {package["name"]: package.get("versionInfo", "") for package in sbom["packages"]}
    assert "openssl" in versions
    # The same Dockerfile and base digest are built by the demo_image fixture.
    running = run(
        "docker", "run", "--rm", "--entrypoint", "python", demo_image,
        "-c", "import platform; print(platform.python_version())",
    ).strip()  # fmt: skip
    assert versions.get("python") == running
