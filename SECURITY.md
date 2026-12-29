# Security

## Threat model

`complete-outcome` is a local, deterministic checker. It parses JSON, walks the
declared contract, and prints a verdict. It does not execute the values it inspects
and it does not import them.

## Properties

- No network calls of any kind.
- No `eval`, no `exec`, no shell invocation, no plugin loading.
- No dynamic import of data-derived code.
- No credentials, tokens or secrets are read or accepted. A contract contains no
  secret fields by design; adding one would be rejected in review.
- The CLI reads the paths you pass. It does not search the filesystem.
- JSON parsing is the parser's own hardening; the tool adds no parser of its own.

## Reporting

Open a private security advisory or a normal issue with a minimal reproduction.
Do not post secrets, tokens or customer data in a public issue. If you report a
buffer-style or parser bug, include the input, the contract and the exact exit code.

## Supported versions

Only the current major release receives fixes. The tool has no servers, so there is
no remote attack surface; the main risk is a caller feeding it untrusted input and
treating `ok` as semantic approval, which is a usage error, not a vulnerability.