"""Minimal on-device JSON interface for the review engine."""

import argparse
import json
from pathlib import Path

from pydantic import ValidationError

from . import analyze
from .reader import read_case


def main():
    parser = argparse.ArgumentParser(description="Review one synthetic case locally. Output is unmasked.")
    parser.add_argument("case", type=Path)
    args = parser.parse_args()
    try:
        result = analyze(read_case(args.case))
        print(json.dumps(result, indent=2, allow_nan=False))
    except ValidationError as exc:
        problem = exc.errors(include_input=False, include_context=False, include_url=False)[0]
        parser.error("Invalid case. " + problem["msg"][:140])
    except (OSError, ValueError, RecursionError, OverflowError, TypeError, KeyError, IndexError):
        parser.error("Check the UTF-8 case, file size, clock offsets and evidence references.")


if __name__ == "__main__":
    main()
