"""SPF evaluation and record checks (RFC 7208), without macros.

`evaluate` answers "may this IP address send mail for this domain?" the way a receiver
does, including the limits that turn a record into a permanent error: more than ten
terms that need DNS lookups, or more than two lookups that return nothing.
`check_record` reports problems a domain owner should fix before publishing.
"""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass, field

from dns.rdtypes.ANY.MX import MX

from dnslab.records import Records

LOOKUP_LIMIT = 10  # RFC 7208, section 4.6.4
VOID_LOOKUP_LIMIT = 2  # RFC 7208, section 4.6.4
MX_NAME_LIMIT = 10  # RFC 7208, section 4.6.4
LOOKUP_TERMS = {"include", "a", "mx", "ptr", "exists"}
QUALIFIERS = {"+": "pass", "-": "fail", "~": "softfail", "?": "neutral"}

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address


class PermError(Exception):
    """The record cannot be evaluated; receivers treat this as a permanent error."""


@dataclass
class _Budget:
    lookups: int = 0
    void_lookups: int = 0

    def spend(self) -> None:
        self.lookups += 1
        if self.lookups > LOOKUP_LIMIT:
            raise PermError(f"more than {LOOKUP_LIMIT} DNS-querying terms")

    def void(self) -> None:
        self.void_lookups += 1
        if self.void_lookups > VOID_LOOKUP_LIMIT:
            raise PermError(f"more than {VOID_LOOKUP_LIMIT} lookups returned no records")


@dataclass(frozen=True)
class Result:
    result: str  # pass, fail, softfail, neutral, none, permerror
    lookups: int
    detail: str = ""


@dataclass(frozen=True)
class Term:
    qualifier: str
    name: str
    domain: str | None
    cidr4: int | None
    cidr6: int | None
    value: str | None = None


@dataclass
class Record:
    terms: list[Term] = field(default_factory=list)
    redirect: str | None = None


def spf_records(records: Records, domain: str) -> list[str]:
    return [
        text
        for text in records.txt(domain)
        if text.lower() == "v=spf1" or text.lower().startswith("v=spf1 ")
    ]


def _split_cidr(spec: str) -> tuple[str, int | None, int | None]:
    cidr6 = None
    if "//" in spec:
        spec, six = spec.split("//", 1)
        cidr6 = int(six)
    cidr4 = None
    if "/" in spec:
        spec, four = spec.split("/", 1)
        cidr4 = int(four)
    return spec, cidr4, cidr6


def parse(text: str) -> Record:
    record = Record()
    for token in text.split()[1:]:
        if "=" in token and ":" not in token.split("=", 1)[0]:
            key, value = token.split("=", 1)
            if "%" in value:
                raise PermError(f"macros are not supported: {token}")
            if key.lower() == "redirect":
                record.redirect = value
            continue  # exp= and unknown modifiers do not affect the result
        qualifier = token[0] if token[0] in QUALIFIERS else "+"
        body = token[1:] if token[0] in QUALIFIERS else token
        name, _, argument = body.partition(":")
        name = name.lower()
        if "%" in body:
            raise PermError(f"macros are not supported: {token}")
        if name in {"ip4", "ip6"}:
            record.terms.append(Term(qualifier, name, None, None, None, argument))
            continue
        if name in {"a", "mx"} or name.startswith(("a/", "mx/")):
            base, cidr4, cidr6 = _split_cidr(body.lower())
            mechanism, _, domain = base.partition(":")
            record.terms.append(Term(qualifier, mechanism, domain or None, cidr4, cidr6))
            continue
        if name in {"include", "exists", "ptr", "all"}:
            record.terms.append(Term(qualifier, name, argument or None, None, None))
            continue
        raise PermError(f"unknown mechanism: {token}")
    return record


def _addresses(records: Records, name: str, budget: _Budget) -> list[IPAddress]:
    found: list[IPAddress] = []
    for rdtype in ("A", "AAAA"):
        found.extend(
            ipaddress.ip_address(rdata.to_text()) for rdata in records.rdatas(name, rdtype)
        )
    if not found:
        budget.void()
    return found


def _in_network(ip: IPAddress, address: IPAddress, cidr4: int | None, cidr6: int | None) -> bool:
    if ip.version != address.version:
        return False
    prefix = (cidr4 if cidr4 is not None else 32) if ip.version == 4 else (cidr6 or 128)
    return ip in ipaddress.ip_network(f"{address}/{prefix}", strict=False)


def _check_host(ip: IPAddress, domain: str, records: Records, budget: _Budget) -> str:
    texts = spf_records(records, domain)
    if not texts:
        return "none"
    if len(texts) > 1:
        raise PermError(f"{domain} publishes {len(texts)} SPF records")
    record = parse(texts[0])
    for term in record.terms:
        target = term.domain or domain
        matched = False
        if term.name in LOOKUP_TERMS:
            budget.spend()
        if term.name == "all":
            matched = True
        elif term.name in {"ip4", "ip6"}:
            network = ipaddress.ip_network(term.value or "", strict=False)
            matched = ip.version == network.version and ip in network
        elif term.name == "a":
            matched = any(
                _in_network(ip, address, term.cidr4, term.cidr6)
                for address in _addresses(records, target, budget)
            )
        elif term.name == "mx":
            exchanges = [r for r in records.rdatas(target, "MX") if isinstance(r, MX)]
            if not exchanges:
                budget.void()
            if len(exchanges) > MX_NAME_LIMIT:
                raise PermError(f"{target} has more than {MX_NAME_LIMIT} MX names")
            matched = any(
                _in_network(ip, address, term.cidr4, term.cidr6)
                for exchange in exchanges
                for address in _addresses(records, exchange.exchange.to_text(), budget)
            )
        elif term.name == "exists":
            matched = bool(records.rdatas(target, "A"))
            if not matched:
                budget.void()
        elif term.name == "include":
            if term.domain is None:
                raise PermError("include needs a domain")
            inner = _check_host(ip, term.domain, records, budget)
            if inner == "none":
                raise PermError(f"include:{term.domain} has no SPF record")
            matched = inner == "pass"
        elif term.name == "ptr":
            matched = False  # deprecated (RFC 7208, section 5.5); never matched here
        if matched:
            return QUALIFIERS[term.qualifier]
    if record.redirect is not None:
        budget.spend()
        result = _check_host(ip, record.redirect, records, budget)
        if result == "none":
            raise PermError(f"redirect={record.redirect} has no SPF record")
        return result
    return "neutral"


def evaluate(ip: str, domain: str, records: Records) -> Result:
    budget = _Budget()
    try:
        result = _check_host(ipaddress.ip_address(ip), domain, records, budget)
    except PermError as error:
        return Result("permerror", budget.lookups, str(error))
    return Result(result, budget.lookups)


def _worst_case_lookups(domain: str, records: Records, seen: frozenset[str]) -> int:
    if domain in seen:
        raise PermError(f"include loop through {domain}")
    texts = spf_records(records, domain)
    if len(texts) != 1:
        return 0
    record = parse(texts[0])
    total = 0
    for term in record.terms:
        if term.name in LOOKUP_TERMS:
            total += 1
        if term.name == "include" and term.domain:
            total += _worst_case_lookups(term.domain, records, seen | {domain})
    if record.redirect:
        total += 1 + _worst_case_lookups(record.redirect, records, seen | {domain})
    return total


def check_record(domain: str, records: Records) -> list[str]:
    """Problems that make the record unsafe, ineffective, or fragile."""
    texts = spf_records(records, domain)
    if not texts:
        return ["no SPF record"]
    if len(texts) > 1:
        return [f"{len(texts)} SPF records; receivers return permerror"]
    problems = []
    try:
        record = parse(texts[0])
        lookups = _worst_case_lookups(domain, records, frozenset())
    except PermError as error:
        return [str(error)]
    if lookups > LOOKUP_LIMIT:
        problems.append(
            f"{lookups} DNS-querying terms when fully expanded; the limit is {LOOKUP_LIMIT}"
        )
    final = next((term for term in record.terms if term.name == "all"), None)
    if final is None and record.redirect is None:
        problems.append("no 'all' term: unlisted senders get neutral, not fail")
    elif final is not None and final.qualifier in {"+", "?"}:
        problems.append(f"'{final.qualifier}all' lets any server pass or stay neutral")
    if any(term.name == "ptr" for term in record.terms):
        problems.append("'ptr' is deprecated and slow (RFC 7208, section 5.5)")
    return problems
