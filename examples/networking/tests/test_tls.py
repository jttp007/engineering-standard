"""Certificate verification, protocol versions, mutual TLS, and renewal timing."""

from __future__ import annotations

import datetime as dt
import ssl
import warnings

import pytest
from conftest import PKI

from netlab.tls import (
    client_context,
    get,
    https_server,
    presented_validity,
    renewal_due,
    server_context,
)

NOW = dt.datetime.now(dt.UTC)


def test_valid_certificate_is_accepted_over_tls_1_3(pki: PKI) -> None:
    identity = pki.internal.issue("api", dns_names=("localhost",))
    with https_server(server_context(identity)) as server:
        assert (
            get(server.server_port, client_context(pki.internal.cert_path)) == "hello anonymous\n"
        )
    assert server.versions == ["TLSv1.3"]


def test_tls_1_2_is_still_accepted(pki: PKI) -> None:
    identity = pki.internal.issue("api", dns_names=("localhost",))
    client = client_context(pki.internal.cert_path)
    client.maximum_version = ssl.TLSVersion.TLSv1_2
    with https_server(server_context(identity)) as server:
        get(server.server_port, client)
    assert server.versions == ["TLSv1.2"]


def test_tls_1_1_is_refused_by_the_server(pki: PKI) -> None:
    identity = pki.internal.issue("api", dns_names=("localhost",))
    legacy = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    legacy.load_verify_locations(cafile=pki.internal.cert_path)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        legacy.minimum_version = ssl.TLSVersion.TLSv1
        legacy.maximum_version = ssl.TLSVersion.TLSv1_1
    legacy.set_ciphers("DEFAULT:@SECLEVEL=0")
    with https_server(server_context(identity)) as server, pytest.raises(ssl.SSLError) as error:
        get(server.server_port, legacy)
    if "no protocols available" in str(error.value).lower():
        pytest.skip("this OpenSSL build cannot send a TLS 1.1 ClientHello")
    assert "protocol version" in str(error.value).lower()


def test_certificate_for_another_name_is_rejected(pki: PKI) -> None:
    identity = pki.internal.issue("billing", dns_names=("billing.internal.example",))
    with (
        https_server(server_context(identity)) as server,
        pytest.raises(ssl.SSLCertVerificationError, match="Hostname mismatch"),
    ):
        get(server.server_port, client_context(pki.internal.cert_path), host="localhost")


def test_common_name_without_subject_alternative_name_is_rejected(pki: PKI) -> None:
    identity = pki.internal.issue("localhost")  # host name in the subject CN only, no SAN
    python_default = ssl.create_default_context(cafile=str(pki.internal.cert_path))
    with https_server(server_context(identity)) as server:
        # Python's default context still falls back to the CN and accepts this certificate.
        assert python_default.hostname_checks_common_name
        assert get(server.server_port, python_default) == "hello anonymous\n"
        # The hardened context matches the SAN only, as browsers and Go do.
        with pytest.raises(ssl.SSLCertVerificationError, match="Hostname mismatch"):
            get(server.server_port, client_context(pki.internal.cert_path))


def test_expired_certificate_is_rejected(pki: PKI) -> None:
    identity = pki.internal.issue(
        "api",
        dns_names=("localhost",),
        valid_from=NOW - dt.timedelta(days=50),
        valid_until=NOW - dt.timedelta(days=3),
    )
    with (
        https_server(server_context(identity)) as server,
        pytest.raises(ssl.SSLCertVerificationError, match="certificate has expired"),
    ):
        get(server.server_port, client_context(pki.internal.cert_path))


def test_certificate_from_an_untrusted_ca_is_rejected(pki: PKI) -> None:
    impostor = pki.attacker.issue("impostor", dns_names=("localhost",))
    with (
        https_server(server_context(impostor)) as server,
        pytest.raises(ssl.SSLCertVerificationError, match="unable to get local issuer certificate"),
    ):
        get(server.server_port, client_context(pki.internal.cert_path))


def test_disabling_verification_lets_an_impostor_through_silently(pki: PKI) -> None:
    # This is what `verify=False`, `rejectUnauthorized: false`, or `curl -k` does in production.
    impostor = pki.attacker.issue("impostor", dns_names=("evil.example",))
    insecure = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    insecure.check_hostname = False
    insecure.verify_mode = ssl.CERT_NONE
    with https_server(server_context(impostor)) as server:
        assert get(server.server_port, insecure) == "hello anonymous\n"


def test_mutual_tls_admits_only_clients_with_a_certificate_from_the_client_ca(pki: PKI) -> None:
    identity = pki.internal.issue("api", dns_names=("localhost",))
    trusted = pki.internal.cert_path
    service = pki.internal.issue("billing-service", client=True)
    outsider = pki.attacker.issue("billing-service", client=True)
    with https_server(server_context(identity, client_ca=trusted)) as server:
        port = server.server_port
        assert get(port, client_context(trusted, identity=service)) == "hello billing-service\n"
        # With TLS 1.3 the client learns of the rejection on its first read, as an alert.
        with pytest.raises(ssl.SSLError, match="alert certificate required"):
            get(port, client_context(trusted))
        with pytest.raises(ssl.SSLError, match="alert unknown ca"):
            get(port, client_context(trusted, identity=outsider))


@pytest.mark.parametrize("lifetime_days", [398, 200, 100, 64, 47, 6])
def test_renewal_is_due_after_two_thirds_of_any_lifetime(lifetime_days: int) -> None:
    start = dt.datetime(2027, 3, 15, tzinfo=dt.UTC)
    lifetime = dt.timedelta(days=lifetime_days)
    assert not renewal_due(start, start + lifetime, start + lifetime * 0.66)
    assert renewal_due(start, start + lifetime, start + lifetime * 0.67)


def test_fixed_days_before_expiry_rule_fails_for_short_lifetimes() -> None:
    # "Renew 30 days before expiry" renews a 6-day certificate on every check and gives a
    # 47-day certificate a 17-day head start; the fraction rule scales with the lifetime.
    start = dt.datetime(2029, 3, 15, tzinfo=dt.UTC)
    six_days = start + dt.timedelta(days=6)
    assert six_days - start < dt.timedelta(days=30)
    assert not renewal_due(start, six_days, start + dt.timedelta(days=1))


def test_monitoring_reads_the_certificate_that_is_actually_served(pki: PKI) -> None:
    client = client_context(pki.internal.cert_path)
    fresh = pki.internal.issue("api", dns_names=("localhost",))
    aging = pki.internal.issue(
        "api",
        dns_names=("localhost",),
        valid_from=NOW - dt.timedelta(days=7),
        valid_until=NOW + dt.timedelta(days=2),
    )
    with https_server(server_context(fresh)) as server:
        not_before, not_after = presented_validity(server.server_port, client, "localhost")
    assert not renewal_due(not_before, not_after, NOW)
    with https_server(server_context(aging)) as server:
        not_before, not_after = presented_validity(server.server_port, client, "localhost")
    assert renewal_due(not_before, not_after, NOW)
