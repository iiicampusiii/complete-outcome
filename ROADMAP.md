# ROADMAP

## Shipped in 1.0.0

- `check_value` with `ok`, `empty_complete`, `empty_not_allowed`, `missing_key`,
  `null_value`, `type_mismatch` and `too_short` verdicts.
- `StreamGuard` in `end` and `marker` modes, with fail-fast item validation.
- CLI with exit codes 0 / 2 / 3 and `--json` output.
- 37 tests, each pinning one rule.
- The three upstream reports this project targets, quoted in `evidence/PAIN.md`.

## Next

- Async iterables (`check_stream` for `AsyncIterable`) for agents that stream with
  `async for`.
- An `explain` command that prints the exact rule that fired, for support tickets.
- JSON Schema (draft 2020-12) subset import for shape-only contracts: `type`,
  `required`, `minItems`, `minLength`, `additionalProperties: false`. No semantics,
  no `$ref` resolution beyond local files.
- A JSONL stream report that writes one verdict line per record for audit trails.

## Not planned

- Semantic validation, business rules or schema logic beyond shape.
- Retry, scheduling or execution logic. This project decides; the caller acts.
- A network service or a hosted dashboard. The value is the deterministic check.

## Principles

1. Never guess completeness.
2. Empty is not success unless declared.
3. A bad item never flows downstream.
4. Zero dependencies, zero tokens, zero runtime cost.