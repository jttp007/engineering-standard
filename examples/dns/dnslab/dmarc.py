"""DMARC policy discovery and identifier alignment (RFC 9989, May 2026).

RFC 9989 replaced the Public Suffix List with a DNS tree walk: a receiver queries
`_dmarc` at the author domain and then at each parent, stops at a record carrying a
`psd` tag, and picks the organizational domain from the records it found. A domain
owner uses the same walk to see which policy covers a subdomain it never configured.
"""

from __future__ import annotations

from dataclasses import dataclass

from dnslab.records import Records

POLICIES = {"none", "quarantine", "reject"}
MAX_WALK_LABELS = 7  # RFC 9989, section 4.10: longer names are shortened to seven labels


@dataclass(frozen=True)
class DmarcRecord:
    tags: dict[str, str]

    def tag(self, name: str) -> str | None:
        return self.tags.get(name)

    @property
    def report_uris(self) -> list[str]:
        value = self.tags.get("rua", "")
        return [uri.strip() for uri in value.split(",") if uri.strip().startswith("mailto:")]


def parse(text: str) -> DmarcRecord | None:
    """A record whose first tag is not v=DMARC1 is not a DMARC record."""
    parts = [part.strip() for part in text.split(";") if part.strip()]
    if not parts or parts[0].replace(" ", "") != "v=DMARC1":
        return None
    tags = {}
    for part in parts[1:]:
        key, separator, value = part.partition("=")
        if separator:
            tags[key.strip().lower()] = value.strip()
    return DmarcRecord(tags)


def lookup(records: Records, domain: str) -> DmarcRecord | None:
    """The single valid record at _dmarc.<domain>; several valid records count as none."""
    found = [record for text in records.txt(f"_dmarc.{domain}") if (record := parse(text))]
    return found[0] if len(found) == 1 else None


def tree_walk(records: Records, start: str) -> list[tuple[str, DmarcRecord]]:
    """Records found from the start domain upwards, longest name first."""
    labels = start.rstrip(".").lower().split(".")
    found = []
    record = lookup(records, ".".join(labels))
    if record is not None:
        found.append((".".join(labels), record))
        if record.tag("psd") in {"y", "n"}:
            return found
    labels = labels[-MAX_WALK_LABELS:] if len(labels) > MAX_WALK_LABELS + 1 else labels[1:]
    while labels:
        name = ".".join(labels)
        record = lookup(records, name)
        if record is not None:
            found.append((name, record))
            if record.tag("psd") in {"y", "n"}:
                break
        labels = labels[1:]
    return found


def organizational_domain(start: str, found: list[tuple[str, DmarcRecord]]) -> str:
    """RFC 9989, section 4.10.2: psd=n marks its own domain, psd=y the domain one label
    below it; otherwise the record with the fewest labels wins."""
    start = start.rstrip(".").lower()
    start_labels = start.split(".")
    for name, record in found:
        if record.tag("psd") == "n":
            return name
        if record.tag("psd") == "y" and name != start:
            depth = len(name.split(".")) + 1
            return ".".join(start_labels[-depth:])
    if found:
        return min(found, key=lambda item: len(item[0].split(".")))[0]
    return start


@dataclass(frozen=True)
class Policy:
    """The policy a receiver applies to mail that fails DMARC for one author domain."""

    applies: bool
    disposition: str | None  # none, quarantine, reject; None when DMARC does not apply
    record_domain: str | None
    organizational_domain: str
    reason: str


def _choose(record: DmarcRecord, tags: tuple[str, ...]) -> tuple[str | None, bool]:
    """The first present tag's value, and whether the record's policy tags are valid.

    A missing or unknown p, or an unknown sp or np, makes the policy invalid; the caller
    then falls back to p=none if the record has a usable rua address (section 4.10.1).
    """
    p = record.tag("p")
    if p is None or p.lower() not in POLICIES:
        return None, False
    for name in ("sp", "np"):
        value = record.tag(name)
        if value is not None and value.lower() not in POLICIES:
            return None, False
    for name in tags:
        value = record.tag(name)
        if value is not None:
            return value.lower(), True
    return p.lower(), True


def discover(records: Records, author_domain: str) -> Policy:
    author = author_domain.rstrip(".").lower()
    found = tree_walk(records, author)
    organization = organizational_domain(author, found)
    own = found[0][1] if found and found[0][0] == author else None
    tags: tuple[str, ...]
    if own is not None:
        record, record_domain, tags = own, author, ("p",)
        reason = "the author domain publishes its own record"
    else:
        by_name = dict(found)
        psd = next((item for item in found if item[1].tag("psd") == "y"), None)
        if organization in by_name:
            record_domain = organization
        elif psd is not None:
            record_domain = psd[0]
        else:
            return Policy(False, None, None, organization, "no DMARC record found")
        record = by_name[record_domain]
        if records.exists(author):
            tags, reason = ("sp", "p"), "existing subdomain: sp, else p"
        else:
            tags, reason = ("np", "sp", "p"), "non-existent subdomain: np, else sp, else p"
    disposition, valid = _choose(record, tags)
    if not valid:
        if record.report_uris:
            return Policy(True, "none", record_domain, organization, "invalid policy with rua")
        return Policy(False, None, record_domain, organization, "invalid policy and no rua")
    return Policy(True, disposition, record_domain, organization, reason)


def aligned(records: Records, author_domain: str, authenticated_domain: str, mode: str) -> bool:
    """Identifier alignment: strict needs the same name; relaxed, the same organization."""
    author = author_domain.rstrip(".").lower()
    other = authenticated_domain.rstrip(".").lower()
    if mode == "s":
        return author == other
    org_author = organizational_domain(author, tree_walk(records, author))
    org_other = organizational_domain(other, tree_walk(records, other))
    return org_author == org_other


def evaluate(
    records: Records,
    author_domain: str,
    *,
    spf_pass_domain: str | None = None,
    dkim_pass_domains: tuple[str, ...] = (),
) -> tuple[str, Policy]:
    """'pass' when a passing SPF or DKIM identifier aligns with the author domain."""
    policy = discover(records, author_domain)
    if not policy.applies:
        return "none", policy
    record = lookup(records, policy.record_domain or author_domain)
    aspf = (record.tag("aspf") if record else None) or "r"
    adkim = (record.tag("adkim") if record else None) or "r"
    if spf_pass_domain and aligned(records, author_domain, spf_pass_domain, aspf):
        return "pass", policy
    if any(aligned(records, author_domain, domain, adkim) for domain in dkim_pass_domains):
        return "pass", policy
    return "fail", policy
