from __future__ import annotations

import pytest

from dev.config import Config, ConfigError, load_config

SECRET_URL = "postgresql://app:hunter2-secret@db.internal:5432/app"  # noqa: S105 - fake


def problems_for(env: dict[str, str]) -> tuple[str, ...]:
    with pytest.raises(ConfigError) as caught:
        load_config(env)
    return caught.value.problems


def test_full_configuration() -> None:
    config = load_config(
        {
            "DATABASE_URL": SECRET_URL,
            "PORT": "9000",
            "DEBUG": "true",
            "ALLOWED_ORIGINS": "https://app.example, https://admin.example:8443",
        }
    )
    assert config == Config(
        SECRET_URL, 9000, True, ("https://app.example", "https://admin.example:8443")
    )


def test_defaults_apply_only_to_optional_settings() -> None:
    config = load_config({"DATABASE_URL": SECRET_URL})
    assert (config.port, config.debug, config.allowed_origins) == (8080, False, ())
    assert problems_for({}) == ("DATABASE_URL is required",)


def test_database_url_scheme_is_checked_without_echoing_the_value() -> None:
    problems = problems_for({"DATABASE_URL": "mysql://app:hunter2-secret@db/app"})
    assert problems == ("DATABASE_URL must be a postgresql:// URL",)
    assert "hunter2" not in repr(problems)


def test_repr_hides_the_database_url() -> None:
    config = load_config({"DATABASE_URL": SECRET_URL})
    assert "hunter2" not in repr(config)
    assert "port=8080" in repr(config)


@pytest.mark.parametrize("port", ["1", "80", "65535"])
def test_valid_ports(port: str) -> None:
    assert load_config({"DATABASE_URL": SECRET_URL, "PORT": port}).port == int(port)


@pytest.mark.parametrize(
    "port",
    ["0", "65536", "99999", "", "abc", " 80", "80 ", "+80", "-1", "8_0", "٨٠٨٠", "0x50", "8.0"],
)
def test_invalid_ports(port: str) -> None:
    # int() accepts several of these (" 80", "+80", "8_0", Arabic-Indic digits).
    assert problems_for({"DATABASE_URL": SECRET_URL, "PORT": port}) == (
        "PORT must be a number from 1 to 65535",
    )


@pytest.mark.parametrize(("raw", "expected"), [("true", True), ("false", False)])
def test_debug_accepts_exactly_true_or_false(raw: str, expected: bool) -> None:
    assert load_config({"DATABASE_URL": SECRET_URL, "DEBUG": raw}).debug is expected


@pytest.mark.parametrize("raw", ["True", "FALSE", "1", "0", "yes", "", "false "])
def test_debug_rejects_everything_else(raw: str) -> None:
    # bool("false") is True, so a lenient parser would turn debugging on.
    assert problems_for({"DATABASE_URL": SECRET_URL, "DEBUG": raw}) == (
        'DEBUG must be "true" or "false"',
    )


@pytest.mark.parametrize(
    "origins",
    [
        "*",
        "http://app.example",
        "https://app.example/",
        "https://app.example/path",
        "https://app.example,",
        "https://APP.example",
        "https://user@app.example",
        "https://app.example,javascript:alert(1)",
        "*,http://app.example",  # reported once, not once per entry
    ],
)
def test_origins_must_be_exact_https_origins(origins: str) -> None:
    assert problems_for({"DATABASE_URL": SECRET_URL, "ALLOWED_ORIGINS": origins}) == (
        "ALLOWED_ORIGINS entries must be https:// origins without a path",
    )


def test_every_problem_is_reported_at_once() -> None:
    problems = problems_for({"PORT": "http", "DEBUG": "on", "ALLOWED_ORIGINS": "*"})
    assert [p.split()[0] for p in problems] == ["DATABASE_URL", "PORT", "DEBUG", "ALLOWED_ORIGINS"]


def test_config_is_frozen() -> None:
    config = load_config({"DATABASE_URL": SECRET_URL})
    with pytest.raises(AttributeError):
        config.debug = True  # type: ignore[misc]
