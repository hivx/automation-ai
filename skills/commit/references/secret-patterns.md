# Reading a `secret` finding of diff-guard

`python3 "<kit>/scripts/diff-guard.py" --staged` scans every added line, documents included, and prints the location and the pattern name, never the value. The patterns live only in that script (`SECRETS`); add one there with a test in the kit's `scripts/tests/test_diff_guard.sh`.

| Pattern name | Catches |
|---|---|
| `password` | a hard-coded password assignment |
| `key-or-token` | a quoted secret, token or API/access key |
| `private-key` | the header of a private key |
| `aws-access-key` | AWS-style access keys |
| `github-token` | GitHub tokens |
| `slack-token` | Slack tokens |
| `password-in-url` | user:password inside a URL |

- A real secret → stop; report `file:line` and the pattern name. It is already in the working copy, so it must be rotated, not only removed (STD-SEC-8).
- A false positive (a sample value in a test, a placeholder in a document) → one line in the report: the location and why it is not a secret. Never rewrite the line only to dodge the pattern, and never skip the scan.
- The scan sees one line at a time: a secret split over lines, or read from a file, is still yours to notice when you reread the diff.
