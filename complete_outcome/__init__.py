"""complete-outcome: enforce what complete means for agent results and streams."""

from __future__ import annotations

from .core import (
    CONTRACT_VIOLATION,
    EMPTY_COMPLETE,
    EMPTY_NOT_ALLOWED,
    INCOMPLETE,
    INVALID_JSON,
    INVALID_CONTRACT,
    MISSING_KEY,
    NULL_VALUE,
    OK,
    TOO_SHORT,
    TYPE_MISMATCH,
    Contract,
    ContractViolation,
    IncompleteStream,
    StreamGuard,
    Verdict,
    check_stream,
    check_value,
)

__version__ = "1.0.0"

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
    "check_stream",
    "StreamGuard",
    "ContractViolation",
    "IncompleteStream",
]