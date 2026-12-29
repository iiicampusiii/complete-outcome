#!/usr/bin/env python3
"""Command line interface for complete-outcome.

Exit codes:
  0 = ok, or empty_complete when the contract allows an empty result
  2 = contract violation, empty_not_allowed, invalid JSON, invalid contract
  3 = marker-mode stream ended without completion evidence
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any, Iterable, Iterator, Optional

from .core import (
    INVALID_CONTRACT,
    INVALID_JSON,
    Contract,
    ContractViolation,
    IncompleteStream,
    StreamGuard,
    Verdict,
    check_value,
)


class ContractError(Exception):
    """The contract or the input could not be read or is malformed."""


class InvalidRecord(Exception):
    """A JSONL line is not valid JSON. Carries the verdict for the CLI."""

    def __init__(self, verdict: Verdict):
        super().__init__(verdict.detail)
        self.verdict = verdict


def load_json(path: str, what: str) -> Any:
    try:
        if path == "-":
            return json.load(sys.stdin)
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError as exc:
        raise ContractError(f"{what} not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ContractError(f"invalid {what} JSON: {exc.msg} at line {exc.lineno}") from exc
    except OSError as exc:
        raise ContractError(f"cannot read {what} {path}: {exc.strerror}") from exc


def build_contract(raw: Any) -> Contract:
    if not isinstance(raw, dict):
        raise ContractError("contract must be a JSON object")
    types = raw.get("types", {})
    if not isinstance(types, dict):
        raise ContractError("types must be a JSON object")
    allowed = {"string", "integer", "number", "boolean", "array", "object", "null"}
    for key, expected in types.items():
        if not isinstance(key, str) or not isinstance(expected, str) or expected not in allowed:
            raise ContractError(f"invalid type for {key!r}: {expected!r}")
    min_items = raw.get("min_items")
    min_length = raw.get("min_length")
    for label, value in (("min_items", min_items), ("min_length", min_length)):
        if value is not None and (
            not isinstance(value, int) or isinstance(value, bool) or value < 0
        ):
            raise ContractError(f"{label} must be a non-negative integer")
    required = raw.get("required_keys", [])
    if not isinstance(required, list) or not all(isinstance(key, str) for key in required):
        raise ContractError("required_keys must be an array of strings")
    return Contract(
        name=str(raw.get("name", "value")),
        required_keys=tuple(required),
        allow_empty=bool(raw.get("allow_empty", False)),
        allow_null=bool(raw.get("allow_null", False)),
        min_items=min_items,
        min_length=min_length,
        types=dict(types),
    )


def emit(verdict: Verdict, as_json: bool) -> None:
    if as_json:
        print(json.dumps(verdict.as_dict(), ensure_ascii=False, sort_keys=True))
        return
    if verdict.ok:
        print(f"ok: {verdict.path} - {verdict.detail}")
    else:
        print(f"FAIL {verdict.path}: {verdict.code} - {verdict.detail}")


def load_contract(path: str) -> Contract:
    try:
        return build_contract(load_json(path, "contract"))
    except ContractError as exc:
        text = str(exc)
        if " not found" in text or text.startswith("cannot read"):
            print(f"ERROR {text}", file=sys.stderr)
        else:
            emit(Verdict(INVALID_CONTRACT, False, detail=text), False)
        raise SystemExit(2)


def _parse_scalar(text: str) -> Any:
    if text == "true":
        return True
    if text == "false":
        return False
    if text == "null":
        return None
    if re.fullmatch(r"-?(0|[1-9]\d*)", text):
        return int(text)
    # Anything else, including version-like strings such as "1.0", stays a string.
    return text


def read_records(handle: Iterable[str]) -> Iterator[Any]:
    for lineno, raw in enumerate(handle, 1):
        text = raw.rstrip("\r\n")
        if text == "":
            continue
        if text.strip() == "":
            raise InvalidRecord(
                Verdict(
                    INVALID_JSON,
                    False,
                    path=f"line {lineno}",
                    detail="whitespace-only line is not valid JSON",
                )
            )
        try:
            yield json.loads(text)
        except json.JSONDecodeError as exc:
            raise InvalidRecord(
                Verdict(
                    INVALID_JSON,
                    False,
                    path=f"line {lineno}",
                    detail=f"invalid JSON: {exc.msg} at column {exc.colno}",
                )
            ) from exc


def cmd_check(args: argparse.Namespace) -> int:
    try:
        contract = load_contract(args.contract)
        payload = load_json(args.payload, "payload")
    except SystemExit as exc:
        return int(exc.code or 2)
    except ContractError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2
    verdict = check_value(payload, contract)
    emit(verdict, args.json)
    return 0 if verdict.ok else 2


def cmd_stream(args: argparse.Namespace) -> int:
    try:
        contract = load_contract(args.contract)
    except SystemExit as exc:
        return int(exc.code or 2)

    complete_when = None
    if args.mode == "marker":
        if not args.complete_field:
            print("ERROR --mode marker requires --complete-field", file=sys.stderr)
            return 2
        expected = _parse_scalar(args.complete_value)

        def is_complete(item: Any) -> bool:
            return isinstance(item, dict) and item.get(args.complete_field) == expected

        complete_when = is_complete

    guard = StreamGuard(
        contract,
        mode=args.mode,
        complete_when=complete_when,
        allow_empty=True if args.allow_empty else None,
    )

    close_after = args.stream != "-"
    try:
        handle = sys.stdin if not close_after else open(args.stream, encoding="utf-8")
    except OSError as exc:
        print(f"ERROR cannot read stream {args.stream}: {exc.strerror}", file=sys.stderr)
        return 2

    records = 0
    try:
        if close_after:
            with handle:
                for _ in guard.stream(read_records(handle)):
                    records += 1
        else:
            for _ in guard.stream(read_records(handle)):
                records += 1
    except ContractViolation as exc:
        emit(exc.verdict, args.json)
        return 2
    except IncompleteStream as exc:
        emit(exc.verdict, args.json)
        return 3
    except InvalidRecord as exc:
        emit(exc.verdict, args.json)
        return 2
    except ContractError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2
    finally:
        if close_after:
            # Files are closed here. stdin is never closed: the process owns it
            # and closing it would break any wrapper that pipes into this CLI.
            handle.close()

    verdict = guard.result()
    if args.json:
        print(
            json.dumps(
                {
                    "records": records,
                    "code": verdict.code,
                    "ok": verdict.ok,
                    "path": verdict.path,
                    "detail": verdict.detail,
                },
                sort_keys=True,
                ensure_ascii=False,  # keep unicode details readable (pinned below)
            )
        )
    else:
        if verdict.ok:
            print(f"ok: {records} record(s) - {verdict.code} - {verdict.detail}")
        else:
            print(f"FAIL {verdict.path}: {verdict.code} - {verdict.detail}")
    return 0 if verdict.ok else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="complete-outcome",
        description="Declare what complete means, then enforce it.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="check one JSON value against a contract")
    check.add_argument("payload", help="JSON file, or - for stdin")
    check.add_argument("--contract", required=True, help="contract JSON file")
    check.add_argument("--json", action="store_true", help="machine-readable output")
    check.set_defaults(func=cmd_check)

    stream = sub.add_parser("stream", help="check a JSONL stream for completeness")
    stream.add_argument("stream", help="JSONL file, or - for stdin (use ./- for a file named -)")
    stream.add_argument("--contract", required=True, help="contract JSON file")
    stream.add_argument("--mode", choices=["end", "marker"], default="end")
    stream.add_argument("--complete-field", help="field that marks completion (marker mode)")
    stream.add_argument("--complete-value", default="true", help="value of the completion field")
    stream.add_argument("--allow-empty", action="store_true", help="allow a zero-record stream")
    stream.add_argument("--json", action="store_true", help="machine-readable output")
    stream.set_defaults(func=cmd_stream)
    return parser


def main(argv: Optional[list] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())