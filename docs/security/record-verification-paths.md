# Record verification paths

This A3/A4 source inventory starts at baseline
[`0a038b3`](https://github.com/yolculuk38-debug/HC-TRUST-LAYER/commit/0a038b30679c0782577e99875c93517059f3d841).
It covers the supported local verification commands, the reference runtime,
and the public-facing or compatibility outputs listed below. The inventory
records what each path checks and which claims a reviewer can use. It does
not certify deployments or enumerate third-party consumers.

## Record and QR checks

| Entry point | Selection and checks | Observable result |
| --- | --- | --- |
| [CI Validation](../../.github/workflows/validate.yml) and [`hc-trust validate-records`](../../src/hc_trust/cli.py) | `find_record_files` uses `classify_record_file`; `validate_record` strictly parses JSON and applies the shared record schema and format checks. | Exit 0 requires a nonempty selected set and every record passing schema. It makes no digest claim. |
| [`hc-trust verify`](../../src/hc_trust/cli.py) and [`src/verify_hashes.py`](../../src/verify_hashes.py) | Same canonical selection; `verify_record_hash` delegates to the shared content hash policy and compares the declared digest. | Per-record hash outcome and exit code. It does not validate schema or publisher identity. |
| [Legacy single-file validator](../../src/validator.py) | Canonical classification where repository context exists; standalone JSON is allowed without that context. The schema check reuses the shared implementation. | An explicit artifact skip may exit 0 without validating a record. |
| [Local Public Validator](../../src/hc_runtime/public_validator_lookup.py) | `inspect_public_validator_record` requires one allowed match, then runs `check_record_payload_schema` and `verify_record_payload_hash` on the loaded snapshot. | `found` is a lookup result. Consumers must read the separate schema and hash results. An unavailable schema is `not_checked`. |
| [Local QR bridge and combined CLI](qr-combined-local-public-validator.md) | [Parser](../../src/hc_runtime/qr_payload_parser.py) checks the QR payload; [bridge](../../src/hc_runtime/qr_record_bridge.py) compares its digest claim against the same locally checked record snapshot. | The bridge reports hash equality. The combined result and CLI success additionally require schema conformance on that snapshot. |
| [Runtime POST `/verify/{record_id}` and GET `/qr/{record_id}`](../../src/hc_runtime/routes/verify.py) | `_run_qr_flow` uses [`CanonicalRecordLoader`](../../src/hc_runtime/canonical_record_loader.py) and [`ValidatorPipeline`](../../src/hc_runtime/runtime.py) with the shared schema validator and content hash algorithm. The loader caches records; the request binds its QR input to the record. | The route checks a single snapshot. It returns `continuity_status: not_checked`, leaves the compatibility warning flag false and records no continuity checkpoint. `canonical_checks` separates failures, unavailable checks, and results withheld by input binding or risk policy. |
| [Runtime GET `/verify/{record_id}`](../../src/hc_runtime/routes/verify.py) | GET on the verification resource is unsupported (405). The history endpoint reads prior diagnostic events. | An unsupported GET records no continuity event. |

The CLI, local lookup, and cached runtime share canonicalization and digest
rules. The lookup wrappers have separate selection and cache lifecycles;
matching a shared digest algorithm does not prove that they read the same
record or use the same schema path.

## Other evidence and output surfaces

| Surface | Boundary |
| --- | --- |
| [Local evidence package command and SDK](../verification-package-cli-quickstart.md) | [`verify_verification_package`](../../src/hc_trust/verification_package.py) checks the manifest and file bytes. Only signed V2 packages checked against an independently supplied key can return `VERIFIED`. This is not the record content hash check. Its result dimensions keep local integrity separate from authentication, identity and trust, time, and policy. |
| [Static Public Validator demo](../demo/public-validator-static-viewer.html) | Renders bundled fixtures. It does not run the reference runtime or look up canonical records. |
| [Older offline proofs](../../src/offline_verifier.py) and [response formatter](../../src/verification_api.py) | [`validate_public_proof`](../../src/public_validator.py) examines structure and declarations. The compatibility response formatter does not verify caller-supplied signals. |
| [Legacy SDK formatter](../../src/sdk_response.py), [API prototype](../../src/public_validator_api.py), and [browser prototype](../../src/browser_validator.py) | Format supplied results or flags. No call into the supported runtime or package verifier was found in the checked-in production source. These helpers are not evidence of trust; an external integration is outside this inventory. |

## Remaining verification work

- Review other legacy presentation surfaces before exposing them. A formatter
  must not treat an input claim as an independently verified result.
- The [audit acceptance ledger](../project-control/audit-execution-queue.md)
  records separate requirements for authenticated signatures and timestamps,
  operational persistence and security, real pilot evidence, and independent
  review. Local record integrity does not satisfy those requirements.
