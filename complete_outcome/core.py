"""Completeness contracts for agent results, streams and tool observations.

The rule this module enforces: never guess what "complete" means. Declare a
contract, then ask whether the value or the stream satisfies it. An empty value,
a missing key, a null and a short value each get their own verdict, and a stream
that ends without completion evidence is a separate failure.

This module is deterministic, stdlib-only and makes no network calls. It cannot
prove that a producer finished; it enforces the evidence the producer declared.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Iterable, Iterator, Mapping, Optional

OK = "ok"
EMPTY_COMPLETE = "empty_complete"
EMPTY_NOT_ALLOWED = "empty_not_allowed"
MISSING_KEY = "missing_key"
NULL_VALUE = "null_value"
TYPE_MISMATCH = "type_mismatch"
TOO_SHORT = "too_short"
INCOMPLETE = "incomplete"
INVALID_JSON = "invalid_json"
INVALID_CONTRACT = "invalid_contract"
CONTRACT_VIOLATION = "contract_violation"

_TYPE_NAMES = (
    "string",
    "integer",
    "number",
    "boolean",
    "array",
    "object",
    "null",
)


@dataclass(frozen=True)
class Verdict:
    """The result of one completeness check.

    code is stable and machine-readable; ok is the convenience flag; path points
    at the part of the value that failed; expected/actual hold the two sides of
    the rule so a human can see why without re-reading the contract.
    """

    code: str
    ok: bool
    path: str = "$"
    expected: str = ""
    actual: str = ""
    detail: str = ""

    def as_dict(self) -> dict:
        return {
            "code": self.code,
            "ok": self.ok,
            "path": self.path,
            "expected": self.expected,
            "actual": self.actual,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class Contract:
    """What one producer promises about one value.

    required_keys: keys that must be present in an object value.
    allow_empty: whether an empty string/array/object is legitimate.
    allow_null: whether a required key may be null.
    min_items: minimum length for a list or minimum key count for an object.
    min_length: minimum length for a string.
    types: per-key expected type name. The key "$" denotes the top-level value.
    Unknown type names are rejected when the
    contract is loaded, not silently treated as a mismatch.
    """

    name: str = "value"
    required_keys: tuple = ()
    allow_empty: bool = False
    allow_null: bool = False
    min_items: Optional[int] = None
    min_length: Optional[int] = None
    types: Mapping[str, str] = field(default_factory=dict)


def _type_name(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, (list, tuple)):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _matches(value: Any, expected: str) -> bool:
    if expected == "null":
        return value is None
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "string":
        return isinstance(value, str)
    if expected == "array":
        return isinstance(value, (list, tuple))
    if expected == "object":
        return isinstance(value, dict)
    return False


def _shape_verdict(value: Any, contract: Contract, path: str, apply_min: bool) -> Verdict:
    """Apply emptiness and minimum-length rules to one value."""
    if value is None:
        if contract.allow_null:
            return Verdict(OK, True, path=path, detail="null; allow_null declared")
        return Verdict(
            NULL_VALUE,
            False,
            path=path,
            expected="not null",
            actual="null",
            detail="null is not allowed by this contract",
        )

    if isinstance(value, str):
        if apply_min and contract.min_items is not None:
            return Verdict(
                TOO_SHORT,
                False,
                path=path,
                expected=f"min_items={contract.min_items}",
                actual="string",
                detail="min_items only applies to arrays and objects",
            )
        if len(value) == 0:
            if contract.allow_empty:
                return Verdict(EMPTY_COMPLETE, True, path=path, detail="empty string; allow_empty declared")
            return Verdict(
                EMPTY_NOT_ALLOWED,
                False,
                path=path,
                expected="non-empty string",
                actual="empty string",
                detail="empty string is not allowed",
            )
        if apply_min and contract.min_length is not None and len(value) < contract.min_length:
            return Verdict(
                TOO_SHORT,
                False,
                path=path,
                expected=f"length >= {contract.min_length}",
                actual=f"length {len(value)}",
                detail="string is shorter than min_length",
            )
        return Verdict(OK, True, path=path, detail="string satisfies the contract")

    if isinstance(value, (list, tuple)):
        if apply_min and contract.min_length is not None:
            return Verdict(
                TOO_SHORT,
                False,
                path=path,
                expected=f"min_length={contract.min_length}",
                actual="array",
                detail="min_length only applies to strings",
            )
        if len(value) == 0:
            if contract.allow_empty:
                return Verdict(EMPTY_COMPLETE, True, path=path, detail="empty array; allow_empty declared")
            return Verdict(
                EMPTY_NOT_ALLOWED,
                False,
                path=path,
                expected="non-empty array",
                actual="empty array",
                detail="empty array is not allowed",
            )
        if apply_min and contract.min_items is not None and len(value) < contract.min_items:
            return Verdict(
                TOO_SHORT,
                False,
                path=path,
                expected=f"items >= {contract.min_items}",
                actual=f"items {len(value)}",
                detail="array is shorter than min_items",
            )
        return Verdict(OK, True, path=path, detail="array satisfies the contract")

    if isinstance(value, dict):
        if apply_min and contract.min_length is not None:
            return Verdict(
                TOO_SHORT,
                False,
                path=path,
                expected=f"min_length={contract.min_length}",
                actual="object",
                detail="min_length only applies to strings",
            )
        if len(value) == 0:
            if contract.allow_empty:
                return Verdict(EMPTY_COMPLETE, True, path=path, detail="empty object; allow_empty declared")
            return Verdict(
                EMPTY_NOT_ALLOWED,
                False,
                path=path,
                expected="non-empty object",
                actual="empty object",
                detail="empty object is not allowed",
            )
        if apply_min and contract.min_items is not None and len(value) < contract.min_items:
            return Verdict(
                TOO_SHORT,
                False,
                path=path,
                expected=f"keys >= {contract.min_items}",
                actual=f"keys {len(value)}",
                detail="object has fewer keys than min_items",
            )
        return Verdict(OK, True, path=path, detail="object satisfies the contract")

    if isinstance(value, (bool, int, float)):
        if apply_min and (contract.min_items is not None or contract.min_length is not None):
            return Verdict(
                TOO_SHORT,
                False,
                path=path,
                expected="a value whose kind accepts the declared minimum",
                actual=_type_name(value),
                detail="scalar cannot satisfy a collection or length constraint",
            )
        return Verdict(OK, True, path=path, detail=f"{_type_name(value)} value is acceptable")

    return Verdict(
        TYPE_MISMATCH,
        False,
        path=path,
        expected="JSON value",
        actual=_type_name(value),
        detail="value is not a JSON type",
    )


def check_value(value: Any, contract: Optional[Contract]) -> Verdict:
    """Check one value against one contract.

    Rules are not recursive: required_keys are checked on the top-level object,
    and each required key's value gets the null/type/empty rules. min_items and
    min_length apply to the top-level value only.
    """
    if contract is None:
        return Verdict(OK, True, detail="no contract declared; nothing to check")

    top_type = contract.types.get("$")
    if top_type is not None and not _matches(value, top_type):
        return Verdict(
            TYPE_MISMATCH,
            False,
            path="$",
            expected=top_type,
            actual=_type_name(value),
            detail="top-level value does not match the declared type",
        )

    if contract.required_keys and not isinstance(value, dict):
        return Verdict(
            TYPE_MISMATCH,
            False,
            path="$",
            expected="object",
            actual=_type_name(value),
            detail="required_keys require an object value",
        )

    if isinstance(value, dict):
        for key in contract.required_keys:
            path = f"$.{key}"
            if key not in value:
                return Verdict(
                    MISSING_KEY,
                    False,
                    path=path,
                    expected="present",
                    actual="absent",
                    detail=f"required key {key!r} is missing",
                )
            child = value[key]
            expected = contract.types.get(key)
            if expected is not None and not _matches(child, expected):
                return Verdict(
                    TYPE_MISMATCH,
                    False,
                    path=path,
                    expected=expected,
                    actual=_type_name(child),
                    detail=f"key {key!r} has type {_type_name(child)}",
                )
            child_verdict = _shape_verdict(child, contract, path, apply_min=False)
            if not child_verdict.ok:
                return child_verdict

    return _shape_verdict(value, contract, "$", apply_min=True)


class CompletenessError(RuntimeError):
    """Base class for stream failures. Carries the verdict that explains it."""

    def __init__(self, verdict: Verdict):
        super().__init__(f"{verdict.code} at {verdict.path}: {verdict.detail}")
        self.verdict = verdict


class ContractViolation(CompletenessError):
    """A value or a fully consumed stream broke the contract (exit 2)."""


class IncompleteStream(CompletenessError):
    """A marker-mode stream ended without completion evidence (exit 3)."""


class StreamGuard:
    """Validate items as they arrive and report the state of the whole stream.

    mode="end": the end of the iterator is the completion signal. A stream with
    zero items is empty_complete when allow_empty is declared, otherwise a
    ContractViolation.

    mode="marker": complete_when must become true at least once. If the iterator
    ends first, the result is IncompleteStream. The marker is evidence, not a
    stop signal: items after the marker are still consumed and validated.

    A contract violation on any item raises immediately and does not yield that
    item, so a caller cannot accidentally feed a bad observation downstream.

    The stream verdict is final only after the iterator is exhausted. Every
    non-OK terminal state raises (ContractViolation or IncompleteStream), so a
    caller that exhausts the loop without an exception has a valid stream. If a
    caller stops early (break), it must check ``guard.result()`` itself; the
    generator cannot know that the caller abandoned the stream.
    """

    def __init__(
        self,
        contract: Optional[Contract] = None,
        mode: str = "end",
        complete_when: Optional[Callable[[Any], bool]] = None,
        allow_empty: Optional[bool] = None,
    ):
        if mode not in ("end", "marker"):
            raise ValueError("mode must be 'end' or 'marker'")
        if mode == "marker" and complete_when is None:
            raise ValueError("marker mode requires complete_when")
        self.contract = contract
        self.mode = mode
        self.complete_when = complete_when
        self.allow_empty = allow_empty
        self.items = 0
        self.completed = False
        self.verdict: Optional[Verdict] = None

    def stream(self, iterable: Iterable[Any]) -> Iterator[Any]:
        count = 0
        for item in iterable:
            count += 1
            if self.contract is not None:
                verdict = check_value(item, self.contract)
                if not verdict.ok:
                    verdict = replace(verdict, path=f"[{count}]")
                    self.verdict = verdict
                    raise ContractViolation(verdict)
            if self.complete_when is not None and self.complete_when(item):
                self.completed = True
            self.items = count
            yield item

        if self.mode == "marker" and not self.completed:
            self.verdict = Verdict(
                INCOMPLETE,
                False,
                detail="iterator ended without completion evidence",
            )
            raise IncompleteStream(self.verdict)

        allowed = self.allow_empty
        if allowed is None:
            allowed = self.contract.allow_empty if self.contract is not None else False

        if count == 0:
            if allowed:
                self.verdict = Verdict(
                    EMPTY_COMPLETE,
                    True,
                    detail="stream ended with zero items; allow_empty declared",
                )
            else:
                self.verdict = Verdict(
                    EMPTY_NOT_ALLOWED,
                    False,
                    detail="stream ended with zero items; empty not allowed",
                )
                raise ContractViolation(self.verdict)
        elif self.verdict is None:
            self.verdict = Verdict(OK, True, detail=f"{count} item(s) passed the contract")

    def result(self) -> Verdict:
        if self.verdict is None:
            raise RuntimeError("stream was not exhausted")
        return self.verdict


def check_stream(
    iterable: Iterable[Any],
    contract: Optional[Contract] = None,
    mode: str = "end",
    complete_when: Optional[Callable[[Any], bool]] = None,
    allow_empty: Optional[bool] = None,
) -> Verdict:
    """Consume an iterable and return the final verdict.

    Returns the verdict instead of raising, so callers do not duplicate
    try/except boilerplate. Use StreamGuard directly when you want fail-fast
    exceptions (ContractViolation or IncompleteStream) at the point of failure.
    """
    guard = StreamGuard(
        contract=contract,
        mode=mode,
        complete_when=complete_when,
        allow_empty=allow_empty,
    )
    try:
        for _ in guard.stream(iterable):
            pass
    except CompletenessError:
        return guard.result()
    return guard.result()


__all__ = [
    "OK",
    "EMPTY_COMPLETE",
    "EMPTY_NOT_ALLOWED",
    "MISSING_KEY",
    "NULL_VALUE",
    "TYPE_MISMATCH",
    "TOO_SHORT",
    "INCOMPLETE",
    "INVALID_JSON",
    "INVALID_CONTRACT",
    "CONTRACT_VIOLATION",
    "Verdict",
    "Contract",
    "check_value",
    "CompletenessError",
    "ContractViolation",
    "IncompleteStream",
    "StreamGuard",
    "check_stream",
]