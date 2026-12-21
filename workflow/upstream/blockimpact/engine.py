"""A retrospective indicator review. No lookups, device calls or enforcement actions."""

from collections import Counter, defaultdict
from datetime import timedelta
from ipaddress import ip_address, ip_network
import re
from typing import Annotated, Literal

from pydantic import AfterValidator, Field, StrictBool, StrictInt, StringConstraints, model_validator
from formats import Strict, replace_rows
from .scope import Key, Scope, Time, distinct

NAME, PORT, RELEASE = "BlockImpact", 8772, "1.0.0"
IMPORTS = {
    "connections": {
        "fields": {
            "id": "str",
            "time": "clock",
            "endpoint": "str",
            "app": "str",
            "ip": "str",
            "domain": "str",
            "result": "str",
            "count": "int",
        },
        "optional": ["domain", "ip", "app"],
        "limit": 10000,
    }
}


def address(value):
    if "%" in value:
        raise ValueError("Scoped addresses are outside this model")
    a = ip_address(value)
    return str(getattr(a, "ipv4_mapped", None) or a)


def hostname(raw):
    if not raw.isascii():
        raise ValueError("Supply a normalized ASCII domain")
    name = raw.lower().removesuffix(".")
    labels = name.split(".")
    if (
        len(name) > 253
        or len(labels) < 2
        or labels[-1].isdigit()
        or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", s) for s in labels)
    ):
        raise ValueError("Use an exact fully qualified domain, without paths or wildcards")
    return name


IP = Annotated[str, StringConstraints(strip_whitespace=True, max_length=60), AfterValidator(address)]
Domain = Annotated[str, StringConstraints(strip_whitespace=True, max_length=254), AfterValidator(hostname)]


class Target(Strict):
    kind: Literal["ip", "domain"]
    value: str = Field(min_length=1, max_length=254)
    subdomains: StrictBool = False

    @model_validator(mode="after")
    def normalized(self):
        if self.kind == "ip":
            if self.subdomains:
                raise ValueError("Subdomain matching applies only to domain names")
            self.value = address(self.value.strip())
        else:
            self.value = hostname(self.value.strip())
        return self


class Intel(Target):
    issued: Time
    expires: Time
    confidence: Literal["low", "medium", "high"]


class ExceptionEntry(Strict):
    id: Key
    kind: Literal["network", "domain", "ip"]
    value: str = Field(min_length=1, max_length=254)
    subdomains: StrictBool = False
    start: Time
    end: Time

    @model_validator(mode="after")
    def normalized(self):
        if self.start >= self.end or (self.subdomains and self.kind != "domain"):
            raise ValueError("Invalid exception interval or scope")
        if self.kind == "network":
            if "/" not in self.value or "%" in self.value:
                raise ValueError("Use a canonical network prefix")
            network = ip_network(self.value.strip(), strict=True)
            if getattr(network.network_address, "ipv4_mapped", None):
                raise ValueError("Use the corresponding IPv4 network for mapped addresses")
            self.value = str(network)
        else:
            self.value = Target(kind=self.kind, value=self.value, subdomains=self.subdomains).value
        return self


class Entity(Strict):
    id: Key
    critical: StrictBool
    owner: Key | None = None


class Connection(Strict):
    id: Key
    time: Time
    endpoint: Key
    app: Key | None = None
    ip: IP | None = None
    domain: Domain | None = None
    result: Literal["allowed", "denied"]
    count: StrictInt = Field(ge=1, le=100000000)


class Case(Scope):
    as_of: Time
    lookback_days: StrictInt = Field(default=7, ge=1, le=90)
    review_days: StrictInt = Field(default=0, ge=0, le=365)
    freshness_days: StrictInt = Field(default=30, ge=1, le=365)
    coverage_start: Time
    coverage_end: Time
    complete: StrictBool
    indicator: Intel
    endpoints: list[Entity] = Field(max_length=5000)
    applications: list[Entity] = Field(max_length=2000)
    exceptions: list[ExceptionEntry] = Field(max_length=200)
    connections: list[Connection] = Field(max_length=10000)

    @model_validator(mode="after")
    def coherent(self):
        if self.coverage_start >= self.coverage_end or self.indicator.issued >= self.indicator.expires:
            raise ValueError("Check the coverage and indicator validity periods")
        for values in [self.endpoints, self.applications, self.exceptions]:
            distinct(x.id for x in values)
        if any(not (x.ip or x.domain) for x in self.connections):
            raise ValueError("Every observation needs an IP address or domain")
        return self


def apply_import(case, upload):
    return replace_rows(case, upload, IMPORTS)


def in_domain(name, parent, subs):
    return bool(name and (name == parent or (subs and name.endswith("." + parent))))


def conflicts(c, at, addresses, domains):
    out = []
    i = c.indicator
    for x in c.exceptions:
        if not x.start <= at < x.end:
            continue
        if x.kind == "domain":
            direct = i.kind == "domain" and (
                in_domain(i.value, x.value, x.subdomains) or in_domain(x.value, i.value, i.subdomains)
            )
            linked = i.kind == "ip" and any(in_domain(v, x.value, x.subdomains) for v in domains)
        else:
            network = ip_network(x.value)
            direct = i.kind == "ip" and ip_address(i.value) in network
            linked = i.kind == "domain" and any(ip_address(v) in network for v in addresses)
        if direct or linked:
            out.append(dict(id=x.id, scope="direct" if direct else "associated", end=x.end.isoformat()))
    return out


def assess(c):
    stop = c.as_of
    start = stop - timedelta(days=c.lookback_days)
    review = stop + timedelta(days=c.review_days)
    i = c.indicator
    unique = {}
    for row in c.connections:
        if row.id in unique and row != unique[row.id]:
            raise ValueError("Conflicting rows share a connection ID")
        unique[row.id] = row
    events = sorted((x for x in unique.values() if start <= x.time < stop), key=lambda x: (x.time, x.id))
    matches = []
    unknown = 0
    names = defaultdict(set)
    addresses = set()
    domains = set()
    endpoints = Counter()
    apps = Counter()
    unattributed = 0
    days = [
        dict(time=(start + timedelta(days=n)).isoformat(), allowed=0, denied=0)
        for n in range(c.lookback_days)
    ]
    for x in events:
        if x.ip and x.domain and x.result == "allowed":
            names[x.ip].add(x.domain)
        dest = x.ip if i.kind == "ip" else x.domain
        if not dest:
            unknown += x.count
            continue
        if not (dest == i.value if i.kind == "ip" else in_domain(dest, i.value, i.subdomains)):
            continue
        days[(x.time - start).days][x.result] += x.count
        matches.append(x)
        if x.result == "denied":
            continue
        if x.ip:
            addresses.add(x.ip)
        if x.domain:
            domains.add(x.domain)
        endpoints[x.endpoint] += x.count
        if x.app:
            apps[x.app] += x.count
        else:
            unattributed += x.count

    def group(index, counts):
        known = {e.id: e for e in index}
        return [
            dict(
                id=k,
                count=v,
                critical=known[k].critical if k in known else None,
                owner=known[k].owner if k in known else None,
            )
            for k, v in sorted(counts.items(), key=lambda p: (-p[1], p[0]))
        ]

    asset_rows = group(c.endpoints, endpoints)
    app_rows = group(c.applications, apps)
    protected = conflicts(c, review, addresses, domains)
    linked = sorted(addresses | ({i.value} if i.kind == "ip" else set()))
    shared = [dict(ip=k, domains=sorted(names[k])) for k in linked if len(names[k]) > 1]
    critical_assets = sum(x["critical"] is True for x in asset_rows)
    critical_apps = sum(x["critical"] is True for x in app_rows)
    allowed = sum(x["allowed"] for x in days)
    denied = sum(x["denied"] for x in days)
    issues = []

    def flag(condition, code):
        if condition:
            issues.append(code)

    state = (
        "future"
        if review < i.issued
        else "expired"
        if review >= i.expires
        else "stale"
        if review - i.issued >= timedelta(days=c.freshness_days)
        else "current"
    )
    complete = c.complete and c.coverage_start <= start and c.coverage_end >= stop
    flag(state != "current", state.upper())
    flag(protected, "EXCEPTION")
    flag(critical_assets or critical_apps, "CRITICAL")
    flag(shared, "SHARED")
    flag(not complete, "PARTIAL")
    flag(unknown, "UNSCOPED")
    flag(
        unattributed or any(x["critical"] is None or not x["owner"] for x in asset_rows + app_rows),
        "INVENTORY",
    )
    flag(i.confidence != "high", "CONFIDENCE")
    flag(allowed, "DEPENDENCY")
    return dict(
        review=review.isoformat(),
        start=start.isoformat(),
        end=stop.isoformat(),
        expires=i.expires.isoformat(),
        state=state,
        freshness_deadline=(i.issued + timedelta(days=c.freshness_days)).isoformat(),
        history_complete=complete,
        flags=issues,
        disposition=issues[0] if issues else "MANUAL",
        enforcement=False,
        allowed=allowed,
        denied=denied,
        unknown=unknown,
        unattributed=unattributed,
        critical_assets=critical_assets,
        critical_apps=critical_apps,
        assets=asset_rows,
        apps=app_rows,
        conflicts=protected,
        shared=shared,
        series=days,
        matches=[
            dict(
                id=x.id,
                time=x.time.isoformat(),
                endpoint=x.endpoint,
                app=x.app,
                count=x.count,
                result=x.result,
            )
            for x in matches
        ],
        duplicates=len(c.connections) - len(unique),
        outside=len(unique) - len(events),
    )


def analyze(payload):
    c = Case.model_validate(payload)
    r = assess(c)
    return dict(
        tool=NAME,
        release=RELEASE,
        version=1,
        case_id=c.case_id,
        metrics={
            "Allowed connections": r["allowed"],
            "Distinct endpoints": len(r["assets"]),
            "Applications": len(r["apps"]),
            "Critical endpoints": r["critical_assets"],
        },
        **r,
    )
