"""Tests for complete-outcome value contracts.

Each test pins one rule: an empty value, a missing key, a null and a short value
each get their own verdict instead of being folded into success.
"""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from complete_outcome import (  # noqa: E402
    CONTRACT_VIOLATION,
    INCOMPLETE,
    MISSING_KEY,
    NULL_VALUE,
    OK,
    EMPTY_COMPLETE,
    EMPTY_NOT_ALLOWED,
    TYPE_MISMATCH,
    TOO_SHORT,
    Contract,
    ContractViolation,
    IncompleteStream,
    StreamGuard,
    check_stream,
    check_value,
)


class CheckValueTests(unittest.TestCase):
    def test_non_empty_string_is_ok(self):
        verdict = check_value("hello", Contract(name="text"))
        self.assertTrue(verdict.ok)
        self.assertEqual(verdict.code, OK)

    def test_empty_string_is_rejected_by_default(self):
        verdict = check_value("", Contract(name="text"))
        self.assertFalse(verdict.ok)
        self.assertEqual(verdict.code, EMPTY_NOT_ALLOWED)
        self.assertEqual(verdict.path, "$")

    def test_empty_string_allowed_is_empty_complete(self):
        verdict = check_value("", Contract(name="text", allow_empty=True))
        self.assertTrue(verdict.ok)
        self.assertEqual(verdict.code, EMPTY_COMPLETE)

    def test_missing_required_key_reports_path(self):
        verdict = check_value(
            {"as_of": "2026-01-01"},
            Contract(name="quote", required_keys=("rows", "as_of")),
        )
        self.assertFalse(verdict.ok)
        self.assertEqual(verdict.code, MISSING_KEY)
        self.assertEqual(verdict.path, "$.rows")

    def test_null_rejected_by_default(self):
        verdict = check_value(
            {"rows": None},
            Contract(name="quote", required_keys=("rows",)),
        )
        self.assertFalse(verdict.ok)
        self.assertEqual(verdict.code, NULL_VALUE)
        self.assertEqual(verdict.path, "$.rows")

    def test_null_allowed_when_declared(self):
        verdict = check_value(
            {"rows": None},
            Contract(name="quote", required_keys=("rows",), allow_null=True),
        )
        self.assertTrue(verdict.ok)
        self.assertEqual(verdict.code, OK)

    def test_top_level_null_rejected_and_allowed(self):
        self.assertEqual(check_value(None, Contract(name="x")).code, NULL_VALUE)
        self.assertEqual(check_value(None, Contract(name="x", allow_null=True)).code, OK)

    def test_type_mismatch_reports_path_and_types(self):
        verdict = check_value(
            {"rows": "nope"},
            Contract(name="quote", required_keys=("rows",), types={"rows": "array"}),
        )
        self.assertFalse(verdict.ok)
        self.assertEqual(verdict.code, TYPE_MISMATCH)
        self.assertEqual(verdict.path, "$.rows")
        self.assertEqual(verdict.expected, "array")
        self.assertEqual(verdict.actual, "string")

    def test_integer_is_not_a_number_bool(self):
        self.assertEqual(
            check_value(
                True,
                Contract(name="flag", required_keys=("flag",), types={"flag": "integer"}),
            ).code,
            TYPE_MISMATCH,
        )

    def test_empty_array_rejected_by_default(self):
        verdict = check_value([], Contract(name="list"))
        self.assertFalse(verdict.ok)
        self.assertEqual(verdict.code, EMPTY_NOT_ALLOWED)

    def test_empty_array_allowed(self):
        verdict = check_value([], Contract(name="list", allow_empty=True))
        self.assertTrue(verdict.ok)
        self.assertEqual(verdict.code, EMPTY_COMPLETE)

    def test_empty_dict_rejected_and_allowed(self):
        self.assertEqual(check_value({}, Contract(name="obj")).code, EMPTY_NOT_ALLOWED)
        self.assertEqual(
            check_value({}, Contract(name="obj", allow_empty=True)).code, EMPTY_COMPLETE
        )

    def test_min_items_on_list(self):
        verdict = check_value([1], Contract(name="list", min_items=2))
        self.assertFalse(verdict.ok)
        self.assertEqual(verdict.code, TOO_SHORT)

    def test_min_items_on_dict_counts_keys(self):
        verdict = check_value({"a": 1}, Contract(name="obj", min_items=2))
        self.assertFalse(verdict.ok)
        self.assertEqual(verdict.code, TOO_SHORT)

    def test_min_length_on_string(self):
        verdict = check_value("ab", Contract(name="text", min_length=3))
        self.assertFalse(verdict.ok)
        self.assertEqual(verdict.code, TOO_SHORT)

    def test_min_items_on_string_is_too_short(self):
        verdict = check_value("abc", Contract(name="text", min_items=2))
        self.assertFalse(verdict.ok)
        self.assertEqual(verdict.code, TOO_SHORT)

    def test_scalar_with_declared_minimum_is_too_short(self):
        self.assertEqual(check_value(42, Contract(name="n", min_length=3)).code, TOO_SHORT)
        self.assertEqual(check_value(42, Contract(name="n", min_items=2)).code, TOO_SHORT)
        self.assertEqual(check_value(True, Contract(name="b", min_length=1)).code, TOO_SHORT)

    def test_min_length_on_array_is_too_short(self):
        self.assertEqual(check_value([1], Contract(name="a", min_length=2)).code, TOO_SHORT)

    def test_unknown_python_object_is_not_ok(self):
        verdict = check_value(object(), Contract(name="obj"))
        self.assertFalse(verdict.ok)
        self.assertEqual(verdict.code, TYPE_MISMATCH)

    def test_top_level_type_is_enforced(self):
        self.assertEqual(
            check_value(42, Contract(name="n", types={"$": "string"})).code, TYPE_MISMATCH
        )
        self.assertEqual(check_value("42", Contract(name="n", types={"$": "string"})).code, OK)
        self.assertEqual(check_value([1], Contract(name="n", types={"$": "array"})).code, OK)

    def test_set_is_not_ok(self):
        self.assertEqual(check_value(set([1, 2]), Contract(name="my_set")).code, TYPE_MISMATCH)

    def test_tuple_is_an_array(self):
        self.assertEqual(check_value((1, 2), Contract(name="t", types={"$": "array"})).code, OK)

    def test_valid_payload_passes_all_declared_rules(self):
        payload = {"rows": [1, 2], "as_of": "2026-01-01"}
        contract = Contract(
            name="quote",
            required_keys=("rows", "as_of"),
            types={"rows": "array", "as_of": "string"},
            min_items=2,
        )
        verdict = check_value(payload, contract)
        self.assertTrue(verdict.ok)
        self.assertEqual(verdict.code, OK)


class StreamGuardTests(unittest.TestCase):
    def test_end_mode_accepts_items(self):
        guard = StreamGuard(Contract(name="item", min_items=1))
        produced = list(guard.stream([{"a": 1}, {"a": 2}]))
        self.assertEqual(len(produced), 2)
        self.assertEqual(guard.result().code, OK)
        self.assertEqual(guard.items, 2)

    def test_end_mode_empty_not_allowed_raises(self):
        guard = StreamGuard(Contract(name="item"))
        with self.assertRaises(ContractViolation):
            list(guard.stream([]))
        self.assertEqual(guard.result().code, EMPTY_NOT_ALLOWED)

    def test_end_mode_empty_allowed(self):
        guard = StreamGuard(Contract(name="item", allow_empty=True))
        list(guard.stream([]))
        self.assertTrue(guard.result().ok)
        self.assertEqual(guard.result().code, EMPTY_COMPLETE)

    def test_marker_mode_incomplete_without_marker(self):
        guard = StreamGuard(
            Contract(name="item"),
            mode="marker",
            complete_when=lambda item: isinstance(item, dict) and item.get("done") is True,
        )
        with self.assertRaises(IncompleteStream):
            list(guard.stream([{"done": False}, {"done": False}]))
        self.assertEqual(guard.result().code, INCOMPLETE)

    def test_marker_mode_complete(self):
        guard = StreamGuard(
            Contract(name="item"),
            mode="marker",
            complete_when=lambda item: isinstance(item, dict) and item.get("done") is True,
        )
        produced = list(guard.stream([{"done": False}, {"done": True}]))
        self.assertEqual(len(produced), 2)
        self.assertEqual(guard.result().code, OK)

    def test_marker_mode_requires_complete_when(self):
        with self.assertRaises(ValueError):
            StreamGuard(Contract(name="item"), mode="marker")

    def test_bad_item_fails_fast_and_is_not_yielded(self):
        guard = StreamGuard(Contract(name="item", required_keys=("id",)))
        seen = []
        with self.assertRaises(ContractViolation):
            for item in guard.stream([{"id": 1}, {"nope": 2}]):
                seen.append(item)
        self.assertEqual(seen, [{"id": 1}])
        self.assertEqual(guard.result().code, MISSING_KEY)

    def test_items_excludes_failed_item(self):
        guard = StreamGuard(Contract(name="item", required_keys=("id",)))
        with self.assertRaises(ContractViolation):
            list(guard.stream([{"id": 1}, {"nope": 2}]))
        self.assertEqual(guard.items, 1)
        self.assertEqual(guard.result().code, MISSING_KEY)

    def test_invalid_marker_does_not_mark_completed(self):
        guard = StreamGuard(
            Contract(name="item", required_keys=("id",)),
            mode="marker",
            complete_when=lambda item: isinstance(item, dict) and item.get("done") is True,
        )
        with self.assertRaises(ContractViolation):
            list(guard.stream([{"done": True}]))
        self.assertFalse(guard.completed)

    def test_check_stream_returns_verdict_instead_of_raising(self):
        verdict = check_stream([], Contract(name="item"))
        self.assertFalse(verdict.ok)
        self.assertEqual(verdict.code, EMPTY_NOT_ALLOWED)

    def test_marker_mode_still_validates_each_item(self):
        guard = StreamGuard(
            Contract(name="item", required_keys=("id",)),
            mode="marker",
            complete_when=lambda item: isinstance(item, dict) and item.get("done") is True,
        )
        with self.assertRaises(ContractViolation):
            list(guard.stream([{"done": False}, {"done": True}]))
        self.assertEqual(guard.result().code, MISSING_KEY)


if __name__ == "__main__":
    unittest.main()