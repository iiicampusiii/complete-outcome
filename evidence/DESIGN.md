# DESIGN — complete-outcome

## The problem it solves

A value arrives at a boundary and the consumer must decide whether it is complete.
Today that decision is made by truthiness, by configuration, or by an error string.
`complete-outcome` makes the decision explicit: the producer or the consumer declares
a contract, and the tool returns a verdict with a path and a reason.

## What it does

1. `check_value(value, contract)` classifies one JSON-like value:
   - `ok` — the value satisfies the contract.
   - `empty_complete` — the value is empty and `allow_empty` was declared. This is
     a legitimate empty result, not a failure.
   - `empty_not_allowed` — the value is empty and nothing declared it legitimate.
   - `missing_key` — a required key is absent; the path is reported.
   - `null_value` — a required key is null and `allow_null` was not declared.
   - `type_mismatch` — a key or the top-level value (`$`) has a declared type and
     does not match it.
   - `too_short` — `min_items` / `min_length` is not met. A declared minimum that
     cannot apply to the value's kind (for example `min_items` on a string, or
     `min_length` on a number) is also `too_short`: the tool fails closed instead
     of silently passing a value that cannot satisfy the rule.
2. `StreamGuard` consumes an iterable item by item:
   - mode `end`: the end of the iterator is the completion signal. Zero items is
     `empty_complete` only when `allow_empty` is declared; otherwise it is a
     `ContractViolation` (`empty_not_allowed`).
   - mode `marker`: `complete_when` must become true at least once. If the iterator
     ends first, the result is `IncompleteStream` (`incomplete`) with exit code 3.
   - every item is checked against the contract; a bad item raises immediately and
     is never yielded, so a caller cannot pass it downstream by accident.
   A non-OK terminal state also raises, so exhausting the loop without an
   exception means the stream is valid. Stopping early is a caller decision; if
   you stop early, check `guard.result()` before treating the stream as valid.
3. A CLI (`check` / `stream`) with exit codes: 0 ok or `empty_complete`; 2 contract
   violation, empty-not-allowed, invalid JSON or invalid contract; 3 incomplete
   stream. `--json` gives a stable object with `code`, `ok`, `path`, `expected`,
   `actual`, `detail`.

## What it explicitly does NOT do

- It does not know whether a producer really finished. It enforces the evidence the
  producer declared. If no completion marker is declared and mode is `end`, the end
  of the iterator is the contract; that is a choice the caller makes, not a guess.
- It does not validate meaning, schema semantics or business rules. It does not know
  whether a price is correct, only that it is a non-empty string of the declared type.
- It does not retry, re-drive or schedule anything. It returns a verdict; the caller
  decides what to do next.
- It does not parse proprietary formats, MCP envelopes, OpenAI chunks or n8n node
  payloads. The caller unwraps the value and passes the plain JSON value.
- It does not call any network service, does not read the clock, and has no runtime
  cost beyond the check itself.
- It is not a streaming proxy. It wraps an iterable; the caller owns transport.

## Why the fix is honest

- A verdict is derived only from the declared contract and the observed value. There
  is no hidden fallback, no truthiness shortcut and no "it looked non-empty" rule.
- `empty_complete` requires an explicit `allow_empty`. An empty value is never
  silently successful by default.
- `incomplete` requires a declared marker in marker mode. A stream that never
  produced the evidence is not reported as `ok`.
- The bad item is not yielded. A caller cannot consume a failed item and then claim
  the stream succeeded.
- Exit codes are distinct (0 / 2 / 3) so a shell or a CI step cannot confuse a
  contract violation with an incomplete stream.
- Zero dependencies, zero tokens, zero network: the fix runs on free tiers and adds
  no runtime cost.

## Evidence the design targets

- n8n-io/n8n #38870 — empty observation accepted as a normal result (34 comments,
  opened 2026-09-16).
- langchain-ai/langchain #38892 — a legitimately empty stream replaced by a fallback
  or replaced by a misleading RuntimeError (24 comments, opened 2026-07-16).
- anthropics/claude-code #46987 — a partial stream reported as a hard idle timeout
  (184 comments, opened 2026-04-12).

## Non-goals for this release

- No async API, no plugin system, no configuration file format beyond the contract
  JSON, no Windows-specific behaviour.
- No claim of exactly-once delivery or of detecting a peer that is still working.