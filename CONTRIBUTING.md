# Contributing

Thanks for helping. This project is small and deliberate: one rule per test, no
new runtime dependencies, no network calls.

## Before you change anything

Run the suite and read the failures:

```bash
python3 -m unittest discover -s tests -v
```

The suite is stdlib-only and runs in about a second. Python 3.9 or newer.

## Rules for a pull request

1. **One behaviour, one test.** Every rule in `core.py` has a test that fails when
   the rule is removed. A fix without a failing-before test is not accepted.
2. **No new dependencies.** The package is stdlib-only. If you think a dependency
   is necessary, explain what it replaces first.
3. **No network, no clock, no randomness in the core.** The verdict must be
   reproducible from the value and the contract alone.
4. **Do not weaken a default.** Empty is not allowed unless `allow_empty` is
   declared. A default that makes empty success would reopen the original pain.
5. **English only** in code, docs, comments, commit messages and tests. The project
   has no non-Latin text by design.
6. **No personal data.** No tokens, keys, emails, private paths or chat ids in any
   file. Use `config.example.yaml`-style placeholders if an example needs a value.
7. **Update the docs with the code.** If a CLI line changes, update the README example
   and the test that pins it. A stale number in a README is a defect.

## Design constraints

- The tool never guesses completeness. It enforces a declared contract.
- `empty_complete` must require an explicit declaration.
- `incomplete` must require declared completion evidence in marker mode.
- A failed item must never be yielded.
- Exit codes stay stable: 0 ok/`empty_complete`, 2 contract violation, 3 incomplete.

## Reporting a bug

Include the minimal JSON value, the contract, the command, the exit code and the
exact output. If the output is empty, say so — an empty report is itself a finding.