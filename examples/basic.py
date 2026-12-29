"""Demo: an empty tool observation must not reach the model as if it were data.

Run: python3 examples/basic.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from complete_outcome import (  # noqa: E402
    Contract,
    ContractViolation,
    StreamGuard,
    check_stream,
    check_value,
)

OBSERVATION = ""
STRICT = Contract(name="tool_observation", min_length=1)
LEGITIMATE_EMPTY = Contract(name="filter", allow_empty=True)


def main() -> int:
    verdict = check_value(OBSERVATION, STRICT)
    print(f"observation={OBSERVATION!r} code={verdict.code} ok={verdict.ok}")

    try:
        list(StreamGuard(STRICT).stream([OBSERVATION]))
    except ContractViolation as exc:
        print(f"blocked: {exc.verdict.code} at {exc.verdict.path}")

    empty_stream = check_stream([], LEGITIMATE_EMPTY)
    print(f"empty stream code={empty_stream.code} ok={empty_stream.ok}")
    return 0


if __name__ == "__main__":
    sys.exit(main())