# PAIN — an empty, a partial and a legitimately empty result are each given the wrong verdict

Three open issues, three different stacks, one hole. Every quote below is copied
from the issue body; dates are the opening dates and comment counts are the counts
at the time of writing.

## 1. An empty tool observation is accepted as a normal result

[n8n-io/n8n #38870](https://github.com/n8n-io/n8n/issues/38870) — "AI Agent tool responses (observation) intermittently return
empty even though the tool executed successfully — toolWorkflow / toolCode + Agent
(LangChain)" — 34 comments, opened 2026-09-16, last updated 2026-12-20, state open.

> "An AI Agent node with 4 connected tools ... intermittently receives an EMPTY
> observation from a tool call, even though the tool's own execution completes
> successfully and returns the correct data. This causes the agent to either
> hallucinate plausible-but-fake values, or (with the right system prompt) honestly
> report "the tool didn't return anything" — both are bad outcomes for a production agent."

> "Literally the 2-character string `""` — not an error, not null, just an empty
> JSON string — while the SAME sub-workflow's own execution record ... shows it
> computed and returned the correct object"

> "The tool itself never fails. The corruption happens strictly in the bridge between
> the tool node's output and what the LangChain Agent's tool-calling loop reads as the observation."

The tool succeeded, the transport carried an empty string, and the agent loop had no
rule that said an empty observation is not data.

## 2. A legitimately empty stream is treated as a failure and replaced

[langchain-ai/langchain #38892](https://github.com/langchain-ai/langchain/issues/38892) — "RunnableWithFallbacks.stream()/astream() misinterpret
a legitimately empty upstream stream as a failure" — 24 comments, opened 2026-07-16,
last updated 2026-09-10, state open.

> "A perfectly legitimate runnable: it decides to yield zero chunks (e.g. an LLM
> returning empty content, a filtering step, a moderation-blocked response)."

> "Case 1: fallback configured -> fallback silently replaces a valid empty output
> Actual: ['FALLBACK-OUTPUT'] Expected: []"

> "Case 2: no fallback configured -> misleading RuntimeError instead of an empty stream"

The same zero-chunk stream is a valid empty result here and a failure there. The
framework picks the verdict by accident of configuration.

## 3. A partial stream is reported as a hard timeout and the work is lost

[anthropics/claude-code #46987](https://github.com/anthropics/claude-code/issues/46987) — "[BUG] API Error: Stream idle timeout - partial
response received - multiple time today" — 184 comments, opened 2026-04-12, last
updated 2026-11-20, state open.

> "Claude shows API Error: Stream idle timeout - partial response received after
> stuck in between tool calls"

> "Claude should create a .md file for a plan."

> "API Error: Stream idle timeout - partial response received"

The stream produced work and then stopped early. The user-visible verdict was a
timeout error, so the partial output was not treated as partial at all.

## The pain in one sentence

An empty observation, a legitimately empty stream and a partial stream each get
collapsed into a single wrong verdict — silent success, silent fallback, or a hard
timeout — and nothing tells the caller which one it got, so the next layer cannot
decide what to do.

## Why this needs a tool and not a bigger model

All three reports are about the boundary between a producer and a consumer: what the
consumer was allowed to conclude from an empty or incomplete value. A model cannot
repair a missing contract; the contract has to be declared where the value is
produced or consumed, and enforced deterministically before the value is acted on.