# complete-outcome

Declare what complete means, then enforce it.

## About (repository description)

Classify empty, missing, null, short and partial agent results into distinct verdicts
with a path and an exit code. Stdlib only, no runtime cost.

## Topics

`agent-runtime` `streaming` `completeness` `validation` `cli` `python` `stdlib`
`fail-fast` `deterministic` `tool-calls` `data-pipelines`

## Pain targeted

- "The tool itself never fails. The corruption happens strictly in the bridge between
  the tool node's output and what the LangChain Agent's tool-calling loop reads as
  the observation." — n8n-io/n8n #38870 (34 comments, opened 2026-09-16)
- "A perfectly legitimate runnable: it decides to yield zero chunks" was replaced by
  a fallback, or raised a misleading RuntimeError. — langchain-ai/langchain #38892
  (24 comments, opened 2026-07-16)
- "API Error: Stream idle timeout - partial response received" — the partial stream
  was reported as a hard timeout. — anthropics/claude-code #46987 (184 comments,
  opened 2026-04-12)

Three stacks, one hole: empty, partial and legitimately empty all get collapsed into
one verdict, and the caller cannot tell which.

## Install

```bash
python3 -m pip install -e .
```

No third-party dependencies. Python 3.9 or newer.

## Verify

```bash
python3 -m unittest discover -s tests -v
```

57 tests pass with exit code 0.

## Signature

iiicamposiii