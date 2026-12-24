"""Shared size and JSON checks for the host and wheel CLIs."""

import json

LIMIT = 4_000_000


def unique_fields(pairs):
    obj = {}
    for name, value in pairs:
        if name in obj:
            raise ValueError("Duplicate JSON field")
        obj[name] = value
    return obj


def reject_constant(_):
    raise ValueError("Invalid numeric constant")


def read_case(path):
    with path.open("rb") as handle:
        data = handle.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Use a case of at most 4,000,000 bytes")
    case = json.loads(
        data.decode("utf-8-sig"), object_pairs_hook=unique_fields, parse_constant=reject_constant
    )
    if not isinstance(case, dict):
        raise ValueError("Supply a JSON object")
    return case
