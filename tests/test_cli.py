"""Tests for the complete-outcome command line interface.

Run with: python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

from complete_outcome.cli import _parse_scalar  # noqa: E402


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, payload):
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as handle:
            if isinstance(payload, str):
                handle.write(payload)
            else:
                json.dump(payload, handle)
        return path

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "complete_outcome.cli", *args],
            capture_output=True,
            text=True,
            cwd=REPO,
        )

    def test_check_ok_exit_zero(self):
        payload = self.write("payload.json", {"rows": [1, 2], "as_of": "2026-01-01"})
        contract = self.write(
            "contract.json",
            {
                "name": "quote",
                "required_keys": ["rows", "as_of"],
                "types": {"rows": "array", "as_of": "string"},
                "min_items": 2,
            },
        )
        result = self.run_cli("check", payload, "--contract", contract)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ok", result.stdout)

    def test_check_empty_string_exit_two(self):
        payload = self.write("payload.json", '""')
        contract = self.write("contract.json", {"name": "text"})
        result = self.run_cli("check", payload, "--contract", contract)
        self.assertEqual(result.returncode, 2)
        self.assertIn("empty_not_allowed", result.stdout)

    def test_check_json_output_is_machine_readable(self):
        payload = self.write("payload.json", {"rows": []})
        contract = self.write("contract.json", {"name": "quote", "required_keys": ["rows"]})
        result = self.run_cli("check", payload, "--contract", contract, "--json")
        self.assertEqual(result.returncode, 2)
        data = json.loads(result.stdout)
        self.assertFalse(data["ok"])
        self.assertEqual(data["code"], "empty_not_allowed")

    def test_check_stdin(self):
        contract = self.write("contract.json", {"name": "text"})
        result = subprocess.run(
            [sys.executable, "-m", "complete_outcome.cli", "check", "-", "--contract", contract],
            capture_output=True,
            text=True,
            cwd=REPO,
            input='{"a": 1}',
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_stream_complete_marker_exit_zero(self):
        stream = self.write(
            "stream.jsonl",
            '{"done": false}\n{"done": true}\n',
        )
        contract = self.write("contract.json", {"name": "item", "required_keys": ["done"]})
        result = self.run_cli(
            "stream",
            stream,
            "--contract",
            contract,
            "--mode",
            "marker",
            "--complete-field",
            "done",
            "--complete-value",
            "true",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ok", result.stdout)

    def test_stream_missing_marker_exit_three(self):
        stream = self.write("stream.jsonl", '{"done": false}\n{"done": false}\n')
        contract = self.write("contract.json", {"name": "item", "required_keys": ["done"]})
        result = self.run_cli(
            "stream",
            stream,
            "--contract",
            contract,
            "--mode",
            "marker",
            "--complete-field",
            "done",
            "--complete-value",
            "true",
        )
        self.assertEqual(result.returncode, 3)
        self.assertIn("incomplete", result.stdout.lower())

    def test_stream_empty_not_allowed_exit_two(self):
        stream = self.write("stream.jsonl", "")
        contract = self.write("contract.json", {"name": "item"})
        result = self.run_cli("stream", stream, "--contract", contract)
        self.assertEqual(result.returncode, 2)
        self.assertIn("empty_not_allowed", result.stdout)

    def test_stream_empty_allowed_exit_zero(self):
        stream = self.write("stream.jsonl", "")
        contract = self.write("contract.json", {"name": "item", "allow_empty": True})
        result = self.run_cli("stream", stream, "--contract", contract)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("empty_complete", result.stdout)

    def test_stream_bad_item_exit_two(self):
        stream = self.write("stream.jsonl", '{"id": 1}\n{"nope": 2}\n')
        contract = self.write("contract.json", {"name": "item", "required_keys": ["id"]})
        result = self.run_cli("stream", stream, "--contract", contract)
        self.assertEqual(result.returncode, 2)
        self.assertIn("missing_key", result.stdout)

    def test_stream_invalid_json_exit_two(self):
        stream = self.write("stream.jsonl", '{"id": 1}\nnot json\n')
        contract = self.write("contract.json", {"name": "item", "required_keys": ["id"]})
        result = self.run_cli("stream", stream, "--contract", contract)
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid_json", result.stdout)

    def test_invalid_contract_exit_two(self):
        payload = self.write("payload.json", {"a": 1})
        contract = self.write("contract.json", {"types": {"a": "wat"}})
        result = self.run_cli("check", payload, "--contract", contract)
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid_contract", result.stdout)

    def test_missing_contract_file_exit_two(self):
        payload = self.write("payload.json", {"a": 1})
        result = self.run_cli("check", payload, "--contract", os.path.join(self.tmp.name, "nope.json"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("contract", result.stderr.lower())

    def test_check_success_line_is_pinned(self):
        payload = self.write("payload.json", '"hello"')
        contract = self.write("contract.json", {"name": "text"})
        result = self.run_cli("check", payload, "--contract", contract)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "ok: $ - string satisfies the contract")

    def test_stream_success_line_is_pinned(self):
        stream = self.write("stream.jsonl", '{"done": false}\n{"done": true}\n')
        contract = self.write("contract.json", {"name": "item", "required_keys": ["done"]})
        result = self.run_cli(
            "stream",
            stream,
            "--contract",
            contract,
            "--mode",
            "marker",
            "--complete-field",
            "done",
            "--complete-value",
            "true",
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout.strip(),
            "ok: 2 record(s) - ok - 2 item(s) passed the contract",
        )

    def test_stream_incomplete_line_is_pinned(self):
        stream = self.write("stream.jsonl", '{"done": false}\n{"done": false}\n')
        contract = self.write("contract.json", {"name": "item", "required_keys": ["done"]})
        result = self.run_cli(
            "stream",
            stream,
            "--contract",
            contract,
            "--mode",
            "marker",
            "--complete-field",
            "done",
            "--complete-value",
            "true",
        )
        self.assertEqual(result.returncode, 3)
        self.assertEqual(
            result.stdout.strip(),
            "FAIL $: incomplete - iterator ended without completion evidence",
        )

    def test_stream_bad_item_line_is_pinned(self):
        stream = self.write("stream.jsonl", '{"id": 1}\n{"nope": 2}\n')
        contract = self.write("contract.json", {"name": "item", "required_keys": ["id"]})
        result = self.run_cli("stream", stream, "--contract", contract)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(
            result.stdout.strip(),
            "FAIL [2]: missing_key - required key 'id' is missing",
        )

    def test_stream_empty_line_is_pinned(self):
        stream = self.write("stream.jsonl", "")
        contract = self.write("contract.json", {"name": "item"})
        result = self.run_cli("stream", stream, "--contract", contract)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(
            result.stdout.strip(),
            "FAIL $: empty_not_allowed - stream ended with zero items; empty not allowed",
        )

    def test_stream_json_keeps_unicode(self):
        stream = self.write("stream.jsonl", '{"id": 1}\n')
        contract = self.write("contract.json", {"name": "café", "required_keys": ["café"]})
        result = self.run_cli("stream", stream, "--contract", contract, "--json")
        self.assertEqual(result.returncode, 2)
        data = json.loads(result.stdout)
        self.assertIn("café", data["detail"])
        self.assertNotIn("\\u00e9", result.stdout)

    def test_parse_scalar_keeps_version_strings(self):
        self.assertEqual(_parse_scalar("1.0"), "1.0")
        self.assertEqual(_parse_scalar("42"), 42)
        self.assertEqual(_parse_scalar("true"), True)
        self.assertEqual(_parse_scalar("null"), None)

    def test_complete_value_version_string_is_not_coerced(self):
        stream = self.write(
            "stream.jsonl",
            '{"version": "1.0", "done": false}\n{"version": "1.0", "done": true}\n',
        )
        contract = self.write(
            "contract.json",
            {"name": "item", "required_keys": ["version", "done"]},
        )
        result = self.run_cli(
            "stream",
            stream,
            "--contract",
            contract,
            "--mode",
            "marker",
            "--complete-field",
            "version",
            "--complete-value",
            "1.0",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ok", result.stdout)

    def test_whitespace_only_line_is_invalid_json(self):
        stream = self.write("stream.jsonl", '{"id": 1}\n   \n{"id": 2}\n')
        contract = self.write("contract.json", {"name": "item", "required_keys": ["id"]})
        result = self.run_cli("stream", stream, "--contract", contract, "--json")
        self.assertEqual(result.returncode, 2)
        data = json.loads(result.stdout)
        self.assertEqual(data["code"], "invalid_json")

    def test_empty_line_is_skipped(self):
        stream = self.write("stream.jsonl", '{"id": 1}\n\n{"id": 2}\n')
        contract = self.write("contract.json", {"name": "item", "required_keys": ["id"]})
        result = self.run_cli("stream", stream, "--contract", contract)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("2 record(s)", result.stdout)

    def test_example_output_is_pinned(self):
        result = subprocess.run(
            [sys.executable, os.path.join(REPO, "examples", "basic.py")],
            capture_output=True,
            text=True,
            cwd=REPO,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("observation='' code=empty_not_allowed ok=False", result.stdout)
        self.assertIn("blocked: empty_not_allowed at [1]", result.stdout)
        self.assertIn("empty stream code=empty_complete ok=True", result.stdout)


if __name__ == "__main__":
    unittest.main()