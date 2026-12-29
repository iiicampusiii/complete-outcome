# Review resolution — pass 1 (gemini-3.1-flash-lite)

Pass 1 returned VERDICT: PASS with three minor findings. How each was handled:

1. `cli.py` claimed to close `sys.stdin` when the input is `-`.
   Checked: `cmd_stream` sets `close_after = args.stream != "-"` and the
   `finally` block closes only when `close_after` is true, so stdin is never
   closed. Added an explicit comment at that site. No code change was needed.

2. `StreamGuard.stream` yields items before the stream-level verdict is known.
   This is inherent to streaming. The guard now documents that a non-OK terminal
   state raises, so exhausting the loop without an exception means the stream is
   valid; stopping early is a caller decision and must be checked with
   `guard.result()`. Updated the `StreamGuard` docstring and `evidence/DESIGN.md`.
   No behavior change: the generator already raises for every non-OK terminal state.

3. Whitespace-only line treated as invalid JSON (fail closed) is deliberate and
   was already implemented before this pass. The reviewer preferred skipping it;
   skipping would reintroduce silent data loss, which is the exact pain this
   project targets. Kept strict, with `test_whitespace_only_line_is_invalid_json`
   and `test_empty_line_is_skipped` pinning both behaviors.

No finding was left as a guess: each was either verified against the code,
documented as a streaming invariant, or kept as an explicit fail-closed choice.

## Pass 2 (gemini-3.5-flash-lite), including this resolution

Returned VERDICT: PASS. The single item was a re-read of the stdin `finally`
concern; the reviewer concluded "No actual defect found here" after confirming
`close_after` is false for `-` and that `handle` is bound before the `finally`.
No code change was needed. The earlier pass-1 fixes (marker completion order,
`check_stream` returning a verdict, fail-closed minimums, `$` top-level type,
version-like `--complete-value` strings) were all present in the reviewed tree.