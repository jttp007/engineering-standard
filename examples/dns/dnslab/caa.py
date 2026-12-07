"""CAA evaluation as a certificate authority performs it (RFC 8659, RFC 8657).

A CA finds the relevant CAA record set by climbing from the requested name towards the
root, stopping at the first name that has CAA records. It may issue only if those
records name it, and, when RFC 8657 parameters are present, only to the named ACME
account and with the named validation methods. CA/Browser Forum ballot SC-098v2 makes
processing of those parameters mandatory from 2027-03-15.
"""

from __future__ import annotations

from dataclasses import dataclass

from dns.rdtypes.ANY.CAA import CAA
from dns.rdtypes.ANY.CNAME import CNAME

from dnslab.records import Records

CRITICAL = 128
KNOWN_TAGS = {
    "issue",
    "issuewild",
    "iodef",
    "contactemail",
    "contactphone",
    "issuemail",
    "issuevmc",
}


@dataclass(frozen=True)
class Decision:
    allowed: bool
    relevant_at: str | None
    reason: str


def _caa_at(records: Records, name: str) -> list[CAA]:
    """CAA records at a name, following CNAMEs as a resolver would."""
    for _ in range(8):
        found = [r for r in records.rdatas(name, "CAA") if isinstance(r, CAA)]
        if found:
            return found
        aliases = [r for r in records.rdatas(name, "CNAME") if isinstance(r, CNAME)]
        if not aliases:
            return []
        name = aliases[0].target.to_text().rstrip(".")
    return []


def relevant_rrset(records: Records, name: str) -> tuple[str | None, list[CAA]]:
    """Climb from the name to the top-level domain (RFC 8659, section 3)."""
    labels = name.lower().removeprefix("*.").rstrip(".").split(".")
    while labels:
        current = ".".join(labels)
        found = _caa_at(records, current)
        if found:
            return current, found
        labels = labels[1:]
    return None, []


def _parse_value(value: str) -> tuple[str, dict[str, str]]:
    issuer, *parts = [part.strip() for part in value.split(";")]
    parameters = {}
    for part in parts:
        key, separator, parameter = part.partition("=")
        if separator:
            parameters[key.strip().lower()] = parameter.strip()
    return issuer.lower(), parameters


def may_issue(
    records: Records,
    name: str,
    ca_domain: str,
    *,
    account_uri: str | None = None,
    method: str | None = None,
) -> Decision:
    """Whether the CA identified by ca_domain may issue for name (a leading *. is wildcard)."""
    wildcard = name.startswith("*.")
    at, rrset = relevant_rrset(records, name)
    if not rrset:
        return Decision(True, None, "no CAA records: any CA may issue")
    for record in rrset:
        tag = record.tag.decode().lower()
        if record.flags & CRITICAL and tag not in KNOWN_TAGS:
            return Decision(False, at, f"unknown critical property '{tag}'")
    issue = [r for r in rrset if r.tag.decode().lower() == "issue"]
    issuewild = [r for r in rrset if r.tag.decode().lower() == "issuewild"]
    candidates = issuewild if wildcard and issuewild else issue
    if not candidates:
        return Decision(True, at, "no issue properties for this request")
    for record in candidates:
        issuer, parameters = _parse_value(record.value.decode())
        if issuer != ca_domain.lower():
            continue
        allowed_account = parameters.get("accounturi")
        if allowed_account is not None and allowed_account != account_uri:
            continue
        methods = parameters.get("validationmethods")
        if methods is not None and method not in methods.split(","):
            continue
        return Decision(True, at, f"authorized by {record.to_text()}")
    return Decision(False, at, f"no matching {'issuewild' if candidates is issuewild else 'issue'}")
