"""Kubernetes manifests: admission checks run against any API server; workload checks need a cluster
that can run the demo image (CI creates one with kind and sets RUN_K8S_WORKLOADS=1)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from collections.abc import Iterator

import pytest
from conftest import ROOT

MANIFESTS = ROOT / "kubernetes"
NAMESPACE = "es-demo"
OUTSIDE = "es-demo-outside"
IMAGE = "es-infra-demo:test"
RESTRICTED_CONTAINER = {
    "allowPrivilegeEscalation": False,
    "readOnlyRootFilesystem": True,
    "capabilities": {"drop": ["ALL"]},
}
RESTRICTED_POD = {
    "runAsNonRoot": True,
    "runAsUser": 10001,
    "seccompProfile": {"type": "RuntimeDefault"},
}


def kubectl(
    *args: str, stdin: str | None = None, check: bool = True
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["kubectl", "--request-timeout=30s", *args],
        input=stdin, capture_output=True, text=True, check=False, timeout=180,
    )  # fmt: skip
    if check and result.returncode != 0:
        raise AssertionError(f"kubectl {' '.join(args)}: {result.stderr}")
    return result


@pytest.fixture(scope="module")
def cluster() -> None:
    reachable = shutil.which("kubectl") is not None and (
        subprocess.run(
            ["kubectl", "--request-timeout=5s", "version"], capture_output=True, check=False
        ).returncode
        == 0
    )
    if not reachable:
        if os.environ.get("REQUIRE_KUBERNETES") == "1":
            pytest.fail("REQUIRE_KUBERNETES=1 but no Kubernetes API server is reachable")
        pytest.skip("no Kubernetes API server is reachable (set KUBECONFIG)")


@pytest.fixture(scope="module")
def namespace(cluster: None) -> Iterator[str]:
    kubectl("apply", "-f", str(MANIFESTS / "namespace.yaml"))
    try:
        yield NAMESPACE
    finally:
        kubectl("delete", "namespace", NAMESPACE, OUTSIDE, "--ignore-not-found", "--wait=false")


@pytest.fixture(scope="module")
def workloads(namespace: str) -> str:
    if os.environ.get("RUN_K8S_WORKLOADS") != "1":
        pytest.skip("set RUN_K8S_WORKLOADS=1 on a cluster that has the demo image loaded")
    kubectl(
        "apply", "-f", str(MANIFESTS / "app.yaml"), "-f", str(MANIFESTS / "network-policy.yaml")
    )
    kubectl("-n", namespace, "rollout", "status", "deployment/demo", "--timeout=180s")
    return namespace


def client_pod(name: str, namespace: str, labels: dict[str, str]) -> str:
    script = (
        "import urllib.request; "
        "urllib.request.urlopen('http://demo.es-demo.svc.cluster.local:8080/healthz', timeout=5); "
        "print('reached demo')"
    )
    pod = {
        "apiVersion": "v1",
        "kind": "Pod",
        "metadata": {"name": name, "namespace": namespace, "labels": labels},
        "spec": {
            "restartPolicy": "Never",
            "activeDeadlineSeconds": 60,
            "automountServiceAccountToken": False,
            "securityContext": RESTRICTED_POD,
            "containers": [
                {
                    "name": "client",
                    "image": IMAGE,
                    "imagePullPolicy": "IfNotPresent",
                    "command": ["python", "-c", script],
                    "securityContext": RESTRICTED_CONTAINER,
                }
            ],
        },
    }
    return json.dumps(pod)


def wait_for_phase(name: str, namespace: str, timeout: float = 90) -> str:
    deadline = time.monotonic() + timeout
    phase = ""
    while time.monotonic() < deadline:
        phase = kubectl(
            "-n", namespace, "get", "pod", name, "-o", "jsonpath={.status.phase}"
        ).stdout
        if phase in ("Succeeded", "Failed"):
            break
        time.sleep(1)
    return phase


def test_manifests_pass_server_side_validation_without_warnings(namespace: str) -> None:
    result = kubectl(
        "apply", "--dry-run=server",
        "-f", str(MANIFESTS / "app.yaml"), "-f", str(MANIFESTS / "network-policy.yaml"),
    )  # fmt: skip
    assert "deployment.apps/demo created (server dry run)" in result.stdout
    assert "Warning" not in result.stderr, result.stderr


def test_restricted_profile_rejects_a_privileged_pod(namespace: str) -> None:
    pod = {
        "apiVersion": "v1",
        "kind": "Pod",
        "metadata": {"name": "privileged", "namespace": namespace},
        "spec": {
            "containers": [{"name": "c", "image": IMAGE, "securityContext": {"privileged": True}}]
        },
    }
    result = kubectl("apply", "--dry-run=server", "-f", "-", stdin=json.dumps(pod), check=False)
    assert result.returncode != 0
    assert 'violates PodSecurity "restricted:v1.37"' in result.stderr
    for reason in ("privileged", "runAsNonRoot", "seccompProfile", "capabilities.drop"):
        assert reason in result.stderr


def test_unsafe_deployment_is_accepted_but_its_pods_are_refused(namespace: str) -> None:
    # Pod Security admission checks Pods, not Deployments: the Deployment is created with only a
    # warning, and the ReplicaSet then fails to create every pod. Check pods, not just applies.
    deployment = {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {"name": "loose", "namespace": namespace},
        "spec": {
            "selector": {"matchLabels": {"app": "loose"}},
            "template": {
                "metadata": {"labels": {"app": "loose"}},
                "spec": {"containers": [{"name": "c", "image": IMAGE}]},
            },
        },
    }
    created = kubectl("apply", "-f", "-", stdin=json.dumps(deployment))
    try:
        assert "would violate PodSecurity" in created.stderr
        deadline = time.monotonic() + 60
        messages = ""
        while time.monotonic() < deadline and "violates PodSecurity" not in messages:
            time.sleep(1)
            messages = kubectl(
                "-n", namespace, "get", "events",
                "--field-selector", "reason=FailedCreate", "-o", "jsonpath={.items[*].message}",
            ).stdout  # fmt: skip
        assert "violates PodSecurity" in messages
        pods = kubectl("-n", namespace, "get", "pods", "-l", "app=loose", "-o", "name").stdout
        assert pods.strip() == ""
    finally:
        kubectl("-n", namespace, "delete", "deployment", "loose", "--ignore-not-found")


def test_deployment_runs_as_non_root_on_a_read_only_filesystem(workloads: str) -> None:
    status = json.loads(kubectl("-n", workloads, "get", "deployment", "demo", "-o", "json").stdout)
    assert status["status"]["readyReplicas"] == 2
    exec_ = ("-n", workloads, "exec", "deployment/demo", "--")
    assert kubectl(*exec_, "id", "-u").stdout.strip() == "10001"
    write = kubectl(*exec_, "sh", "-c", "echo x > /tmp/probe", check=False)
    assert write.returncode != 0
    assert "Read-only file system" in write.stderr


def test_disruption_budget_keeps_one_replica(workloads: str) -> None:
    pdb = json.loads(kubectl("-n", workloads, "get", "pdb", "demo", "-o", "json").stdout)
    assert pdb["status"]["currentHealthy"] == 2
    assert pdb["status"]["disruptionsAllowed"] == 1


def test_network_policy_admits_labelled_clients_only(workloads: str) -> None:
    kubectl("create", "namespace", OUTSIDE, check=False)
    kubectl(
        "label",
        "namespace",
        OUTSIDE,
        "pod-security.kubernetes.io/enforce=restricted",
        "--overwrite",
    )
    kubectl("apply", "-f", "-", stdin=client_pod("allowed", workloads, {"role": "client"}))
    kubectl("apply", "-f", "-", stdin=client_pod("unlabelled", workloads, {}))
    kubectl("apply", "-f", "-", stdin=client_pod("other-namespace", OUTSIDE, {"role": "client"}))

    assert wait_for_phase("allowed", workloads) == "Succeeded"
    assert "reached demo" in kubectl("-n", workloads, "logs", "allowed").stdout
    # No egress rule matches: even DNS is denied by the namespace's default-deny policy.
    assert wait_for_phase("unlabelled", workloads) == "Failed"
    # The label matches, but ingress rules without a namespaceSelector apply to this namespace only.
    assert wait_for_phase("other-namespace", OUTSIDE) == "Failed"


def rollout_deployment(namespace: str) -> str:
    container = {
        "name": "app",
        "image": IMAGE,
        "imagePullPolicy": "IfNotPresent",
        "ports": [{"containerPort": 8080}],
        "readinessProbe": {
            "httpGet": {"path": "/healthz", "port": 8080},
            "periodSeconds": 2,
            "failureThreshold": 1,
        },
        "securityContext": RESTRICTED_CONTAINER,
    }
    deployment = {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {"name": "rollout", "namespace": namespace},
        "spec": {
            "replicas": 2,
            # Declare the rollout failed if it makes no progress for this long.
            "progressDeadlineSeconds": 30,
            "strategy": {"rollingUpdate": {"maxUnavailable": 0, "maxSurge": 1}},
            "selector": {"matchLabels": {"app": "rollout"}},
            "template": {
                "metadata": {"labels": {"app": "rollout"}},
                "spec": {
                    "automountServiceAccountToken": False,
                    "securityContext": RESTRICTED_POD,
                    "containers": [container],
                },
            },
        },
    }
    return json.dumps(deployment)


def deployment_status(namespace: str) -> dict[str, object]:
    document = json.loads(
        kubectl("-n", namespace, "get", "deployment", "rollout", "-o", "json").stdout
    )
    status: dict[str, object] = document["status"]
    return status


def test_a_failed_rollout_keeps_old_pods_serving_until_it_is_undone(workloads: str) -> None:
    rollout = ("-n", workloads, "rollout")
    kubectl("apply", "-f", "-", stdin=rollout_deployment(workloads))
    try:
        kubectl(*rollout, "status", "deployment/rollout", "--timeout=120s")

        # A bad release: the new version never becomes ready.
        kubectl(
            "-n", workloads, "patch", "deployment", "rollout", "--type=json", "-p",
            '[{"op": "replace", "value": "/missing",'
            ' "path": "/spec/template/spec/containers/0/readinessProbe/httpGet/path"}]',
        )  # fmt: skip
        failed = kubectl(*rollout, "status", "deployment/rollout", "--timeout=120s", check=False)
        assert failed.returncode != 0
        assert "exceeded its progress deadline" in failed.stderr

        # maxUnavailable: 0 kept both old pods in service; only the surge pod is unready.
        status = deployment_status(workloads)
        assert status["readyReplicas"] == 2
        assert status["updatedReplicas"] == 1
        conditions = status["conditions"]
        assert isinstance(conditions, list)
        progressing = next(c for c in conditions if c["type"] == "Progressing")
        assert progressing["reason"] == "ProgressDeadlineExceeded"

        # Rolling back restores the previous template, and the rollout completes.
        kubectl(*rollout, "undo", "deployment/rollout")
        kubectl(*rollout, "status", "deployment/rollout", "--timeout=120s")
        probe = kubectl(
            "-n", workloads, "get", "deployment", "rollout", "-o",
            "jsonpath={.spec.template.spec.containers[0].readinessProbe.httpGet.path}",
        ).stdout  # fmt: skip
        assert probe == "/healthz"
        status = deployment_status(workloads)
        assert status["readyReplicas"] == 2
        assert status["updatedReplicas"] == 2
    finally:
        kubectl("-n", workloads, "delete", "deployment", "rollout", "--ignore-not-found")
