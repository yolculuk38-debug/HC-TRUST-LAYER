# HC Cross-Format Verification Benchmark v0.1

This offline example compares two checks on the same public TRACE v0.2 test
record. The HC package verifier compares the exact file bytes to a local
manifest. A separate example check uses HC's RFC 8785 canonicalization and
the `cryptography` Ed25519 implementation to verify the TRACE signature
against the public test key from a separate upstream context vector.

## Reproduce

Use Python 3.14, starting from the HC-TRUST-LAYER checkout. The example
requires an extra dependency only in its environment. After setup, the
benchmark reads local files and needs no network or service account.

```bash
git clone https://github.com/agentrust-io/trace-spec.git /tmp/hc-trace-reference
git -C /tmp/hc-trace-reference checkout --detach 516fae0709642ea09a0b1f299f8a75f7fb5dc358
python3.14 -m venv /tmp/hc-trace-benchmark-env
/tmp/hc-trace-benchmark-env/bin/python -m pip install -e . 'cryptography==51.0.0'
/tmp/hc-trace-benchmark-env/bin/python examples/trace-cross-format/run.py /tmp/hc-trace-reference
```

The program pins the SHA-256 digests of both
[the record](https://github.com/agentrust-io/trace-spec/blob/516fae0709642ea09a0b1f299f8a75f7fb5dc358/conformance/tests/vectors/signed_root.json)
and
[the context with the fixture key](https://github.com/agentrust-io/trace-spec/blob/516fae0709642ea09a0b1f299f8a75f7fb5dc358/examples/delegation-link/03-valid-root-only.json).
It makes temporary packages and returns exit code 1 when any result differs
from the expected outcome. Setup or verifier errors also exit unsuccessfully.

## Observed results

| Case | HC package integrity | Separate fixture signature check |
| --- | --- | --- |
| Original record, pinned test key | `VERIFIED` | `MATCHES_FIXTURE_KEY` |
| Edited record, original manifest hash | `INVALID` | `REJECTED` |
| Edited record, updated manifest hash | `VERIFIED` | `REJECTED` |
| Signature absent, matching manifest hash | `VERIFIED` | `NOT_PRESENT` |
| Original record, no external fixture key | `VERIFIED` | `NOT_CHECKED_NO_FIXTURE_KEY` |

All five cases matched on CPython 3.14.10. The edited and rehashed case
shows why a manifest digest by itself cannot authenticate who supplied the
bytes. The signature check uses the configured fixture key; the embedded
key does not establish its own trust.

This example checks one public test signature. It does not establish
real issuer identity or authority, authenticated time, revocation, policy,
runtime attestation, or TRACE conformance. HC's package result continues
to report `authentication=NOT_PERFORMED`, `time=NOT_AUTHENTICATED`,
and `truth_guarantee=false`. See the
[TRACE verification protocol](https://trace.agentrust-io.com/docs/verification/)
for the additional checks a full TRACE verifier must perform.
