# complete-outcome

**Declare what complete means, then enforce it.**

![complete-outcome cover](docs/cover.png)

An empty string, a missing key, a null, a short list and a stream that stops without
its completion marker all reach a consumer that has to decide what they mean. Usually
it guesses. `complete-outcome` makes the decision explicit and fails loudly when the
evidence does not match the contract.

## The problem

Three open reports, three different stacks, one hole:

- "The tool itself never fails. The corruption happens strictly in the bridge between
  the tool node's output and what the LangChain Agent's tool-calling loop reads as the
  observation." — [n8n-io/n8n #38870](https://github.com/n8n-io/n8n/issues/38870)
  (34 comments, opened 2026-09-16)
- "A perfectly legitimate runnable: it decides to yield zero chunks" — and the framework
  replaced it with a fallback, or raised a misleading RuntimeError.
  — [langchain-ai/langchain #38892](https://github.com/langchain-ai/langchain/issues/38892)
  (24 comments, opened 2026-07-16)
- "API Error: Stream idle timeout - partial response received" — the partial stream was
  reported as a hard timeout.
  — [anthropics/claude-code #46987](https://github.com/anthropics/claude-code/issues/46987)
  (184 comments, opened 2026-04-12)

Full quotes, dates and the one-sentence statement of the pain:
[evidence/PAIN.md](evidence/PAIN.md). Design boundaries:
[evidence/DESIGN.md](evidence/DESIGN.md).

## What it does

- `check_value` returns a verdict with a path: `ok`, `empty_complete`,
  `empty_not_allowed`, `missing_key`, `null_value`, `type_mismatch`, `too_short`.
- An empty value is never successful by default. `allow_empty` must be declared, and
  the result is then reported as `empty_complete`, a distinct code.
- `StreamGuard` validates every item as it arrives. A bad item raises immediately and
  is never yielded, so it cannot pass downstream by accident.
- `end` mode treats the end of the iterator as the completion signal. `marker` mode
  requires declared completion evidence and raises `IncompleteStream` when the iterator
  ends first.
- CLI with distinct exit codes: `0` ok or `empty_complete`, `2` contract violation or
  invalid input, `3` incomplete stream. `--json` gives a stable machine-readable object.

## What it does not do

- It cannot prove that a producer really finished. It enforces the evidence the
  producer declared. If no marker is declared and mode is `end`, the end of the
  iterator is the contract — a choice the caller makes, not a guess.
- It does not validate meaning or business rules. It does not know whether a price is
  correct, only that it is a non-empty string of the declared type.
- It does not retry, schedule or execute anything. It returns a verdict; the caller
  decides what to do next.
- It is not a streaming proxy. It wraps an iterable; the caller owns transport.
- No network, no dependencies, no tokens, no runtime cost.

## Install

```bash
python3 -m pip install -e .
```

Python 3.9 or newer. No third-party dependencies.

## Verify

```bash
python3 -m unittest discover -s tests -v
```

57 tests pass, exit code 0.

Demo:

```bash
python3 examples/basic.py
```

```
observation='' code=empty_not_allowed ok=False
blocked: empty_not_allowed at [1]
empty stream code=empty_complete ok=True
```

## CLI

```bash
# one value against a contract
python3 -m complete_outcome.cli check payload.json --contract contract.json
ok: $ - string satisfies the contract

# an empty string is rejected unless the contract allows it
python3 -m complete_outcome.cli check empty.json --contract contract.json
FAIL $: empty_not_allowed - empty string is not allowed

# a stream that never produces its completion marker
python3 -m complete_outcome.cli stream stream.jsonl --contract contract.json \
  --mode marker --complete-field done --complete-value true
FAIL $: incomplete - iterator ended without completion evidence

# a bad item is reported with its position
python3 -m complete_outcome.cli stream stream.jsonl --contract contract.json
FAIL [2]: missing_key - required key 'id' is missing
```

Every quoted line is pinned by a test: `test_check_success_line_is_pinned`,
`test_stream_incomplete_line_is_pinned`, `test_stream_bad_item_line_is_pinned` and
`test_stream_empty_line_is_pinned`.

## Architecture

![complete-outcome architecture](docs/architecture.svg)

## License

MIT.