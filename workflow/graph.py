"""A read-only projection of a validated case. References index this view, never saved inputs."""

from collections import defaultdict
from datetime import datetime


def _observations(view, start, end):
    # ReviewCase rejects conflicting values for a (source, event ID). A second receipt
    # is another witness, not a second event. Never collapse IDs across sources.
    seen = {}
    for ri, receipt in enumerate(view["evidence"]):
        if not receipt["included"]:
            continue
        for offset, event in enumerate(receipt["rows"]):
            at = datetime.fromisoformat(event["time"])
            if start <= at < end:
                key = receipt["source"], event["id"]
                if key not in seen:
                    seen[key] = dict(
                        at=at, row=offset, refs=[], replays=[], delivery=None,
                    )
                refs = seen[key]["refs"]
                if not refs or refs[-1] != ri:
                    refs.append(ri)
    return sorted(seen.values(), key=lambda e: e["at"])


def _replay_index(view):
    index = defaultdict(list)
    for i, rule in enumerate(view["rules"]):
        # A generated ID cannot be tied to an independent receipt.
        if rule["generated"]:
            continue
        for point in rule["timeline"]:
            key = rule["profile"], point["id"], datetime.fromisoformat(point["time"])
            index[key].append(i)
    return index


def tool_links(view):
    """Separate evidence joins, workflow references, scenario inputs and training."""
    links = []

    def connect(a, b, kind):
        links.append(dict(source=a, target=b, kind=kind))

    studies = view["studies"]
    connect("MissedSignal", "ClosureLens", "replay")
    connect("ClosureLens", "ShiftTrace", "handover")
    if "ExposureLedger" in studies:
        mail = studies["ExposureLedger"]
        connect("ExposureLedger", "ClosureLens", "traces" if mail["corroborated"] else "context")
    if "BlockImpact" in studies:
        if studies["BlockImpact"]["domain_deliveries"]:
            connect("ExposureLedger", "BlockImpact", "domain")
        else:
            connect("ClosureLens", "BlockImpact", "context")
    if "SightImpact" in studies:
        if studies["SightImpact"]["links"]:
            connect("MissedSignal", "SightImpact", "rule")
        else:
            connect("ClosureLens", "SightImpact", "scenario")
    if "QueueTwin" in studies:
        plan = studies["QueueTwin"]
        if plan["origin"] == "runs" and not plan["stale"]:
            connect("MissedSignal", "QueueTwin", "counts")
        else:
            connect("ClosureLens", "QueueTwin", "scenario")
    if "SecondLook" in studies:
        connect("ClosureLens", "SecondLook", "practice")
    for name, study in studies.items():
        if study["work"] in ("open", "resolved"):
            connect(name, "ShiftTrace", study["work"])
    return links


def investigation_graph(view):
    """Construct graph edges solely from received, in-window evidence and checked outputs."""
    start, end = (datetime.fromisoformat(view[k]) for k in ("start", "end"))
    receipts = view["evidence"]
    events = _observations(view, start, end)
    mail = view["studies"].get("ExposureLedger", {})
    delivered = {
        (d["trace"], datetime.fromisoformat(d["time"])): i
        for i, d in enumerate(mail.get("deliveries", []))
    }
    replay = _replay_index(view)
    candidates = defaultdict(list)
    sign_in = None
    first_delivery = None
    for i, node in enumerate(events):
        receipt = receipts[node["refs"][0]]
        row = receipt["rows"][node["row"]]
        when = node.pop("at")
        pair = receipt["source"], row["action"]
        if pair == ("authentication", "success") and sign_in is None:
            sign_in = i, when
        if pair == ("mail", "forwarded"):
            node["delivery"] = delivered.get((row["id"], when))
            if node["delivery"] is not None and first_delivery is None:
                first_delivery = i, when
        for profile in sorted({receipts[ref]["profile"] for ref in node["refs"]}):
            key = profile, row["id"], when
            if key in replay:
                candidates[key].append(i)

    ambiguous = 0
    for key, indices in candidates.items():
        if len(indices) == 1:
            events[indices[0]]["replays"].extend(replay[key])
        else:
            # Same profile, ID and instant on different sources cannot identify a single event.
            ambiguous += 1

    timing = None
    if first_delivery and sign_in:
        # Limit the comparison to the first independently paired delivery and observed success.
        # Incomplete receipts cannot rule out earlier, unseen activity.
        timing = dict(
            delivery=first_delivery[0],
            login=sign_in[0],
            seconds=(sign_in[1] - first_delivery[1]).total_seconds(),
        )
    return dict(
        events=events,
        timing=timing,
        ambiguous=ambiguous,
        tools=tool_links(view),
        replay_links=sum(len(e["replays"]) for e in events),
        missing_receipts=sum(
            r["outcome"] == "confirmed" and not r["linked"] for r in mail.get("rows", [])
        ),
    )
