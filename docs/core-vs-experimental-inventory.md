# Core vs. Experimental `src/` Inventory

> **Documentation Status**
> - **status:** PARTIAL
> - **scope:** Read-only structural inventory of all 249 Python files under `src/` at commit `c50a892`.
> - **canonical relevance:** Advisory orientation map only; does not change runtime behavior, schemas, or trust boundaries.
> - **runtime relevance:** Informational for contributors and reviewers navigating active packages versus early concept modules.

This document distinguishes the installable HC-TRUST-LAYER core (`src/hc_trust/`) and protected advisory runtime (`src/hc_runtime/`) from standalone top-level prototype and stub modules in `src/`.

All counts below were derived directly via static AST inspection on `src/**/*.py`. Direct test-reference checks look for each module stem inside `tests/**/*.py`; indirect coverage through callers (for example, `hc_trust/package_zip.py` via `hc_trust/offline_package.py`) is not flagged as missing coverage.

## Summary Breakdown

| Category | Files | Total Lines | Role |
|---|---:|---:|---|
| Core package (`src/hc_trust/`) | 33 | 4,257 | Primary installable library and `hc-trust` CLI (`pyproject.toml`). |
| Runtime package (`src/hc_runtime/`) | 24 | 2,564 | Protected advisory runtime, QR parsing/spoof checks, and local lookup (`PROTECTED_PREFIXES`). |
| API subpackage (`src/api/`) | 7 | 326 | Verification route/model definitions and federation registry helper. |
| Security subpackage (`src/security/`) | 1 | 42 | `replay_guard.py` helper module. |
| CLI compat wrappers (`src/*.py`) | 3 | 21 | Thin backward-compatibility entrypoints calling `hc_trust.cli:main`. |
| Top-level substantial (`>150` lines) | 6 | 1,083 | Larger standalone modules (`append_log.py`, `public_validator.py`, etc.). |
| Top-level medium (`61–150` lines) | 77 | 6,851 | Feature prototypes, domain helpers, and standalone utilities. |
| Top-level small (`26–60` lines) | 50 | 2,058 | Compact helper modules. |
| Top-level tiny / stub (`<=25` lines, non-wrapper) | 48 | 742 | Lightweight data-shaping stubs; **0 imported inside `src/` or `scripts/`**. |
| **Total (`src/**/*.py`)** | **249** | **17,944** | — |

## Tier 1: Primary Core Package (`src/hc_trust/`)

This is the center of gravity for offline package verification, canonicalization, hashing, and the `hc-trust` CLI.

Largest modules:

- `src/hc_trust/verification_package.py` (792 lines, 27 functions, 3 classes)
- `src/hc_trust/egress_guard.py` (542 lines, 17 functions, 1 class)
- `src/hc_trust/offline_package.py` (441 lines, 16 functions) — offline V2 Ed25519 + SHA-256 + BLAKE3 producer/verifier with external trust anchor
- `src/hc_trust/cli.py` (364 lines, 15 functions) — `keygen`, `create-package`, `verify-package`, `verify`, `hash`, `qr`, `validate-records`, `qr-public-validator`, `egress-evaluate`
- `src/hc_trust/verification.py` (304 lines, 13 functions, 1 class)
- `src/hc_trust/package_io.py` (191 lines, 11 functions, 2 classes)
- `src/hc_trust/canonicalization.py` (152 lines, 8 functions, 1 class)
- `src/hc_trust/package_zip.py` (142 lines, 3 functions)

Remaining modules in `src/hc_trust/` (25 files, 20–92 lines each): `hashing.py`, `record_selection.py`, `trust_graph.py`, `audit_trail.py`, `verifier_api.py`, `consensus_engine.py`, `witness_integrity.py`, `provenance_timeline.py`, `threat_model.py`, `api_schema.py`, `tamper_detection.py`, `trust_engine.py`, `policy_engine.py`, `deterministic_export.py`, `evidence_weight.py`, `signed_payload.py`, `score_normalizer.py`, `qr_tools.py`, `witness_summary.py`, `risk_flags.py`, `result_formatter.py`, `verify_payload.py`, `verify_gateway.py`, plus `__init__.py` and `__main__.py`.

## Tier 2: Advisory Runtime & Subpackages

- **`src/hc_runtime/` (24 files, 2,564 lines)** — listed under `PROTECTED_PREFIXES` in `scripts/check_pr_governance.py`. Key files: `routes/verify.py` (301L), `public_validator_lookup.py` (293L), `qr_spoof_protection.py` (264L), `runtime.py` (249L), `qr_payload_parser.py` (247L), `qr_record_bridge.py` (229L), `contracts/abuse_signals.py` (175L), `contracts/responses.py` (167L).
- **`src/api/` (7 files, 326 lines)** — `routes/verification_routes.py` (125L), `models/verification_models.py` (99L), `services/federation_registry.py` (32L), `models/receipt.py` (21L), plus package `__init__.py` files.
- **`src/security/` (1 file, 42 lines)** — `replay_guard.py`.

## Tier 3: Backward-Compatibility CLI Wrappers

Keep these at the root of `src/` (or deprecate explicitly with release notes) because external docs/scripts may invoke them directly:

- `src/hash.py` (7L) → `hc_trust.cli:main(["hash", ...])`
- `src/qr.py` (7L) → `hc_trust.cli:main(["qr", ...])`
- `src/verify_hashes.py` (7L) → `hc_trust.cli:main(["verify", ...])`

## Name Collisions to Watch

Three module names exist both at top-level `src/` and inside `src/hc_trust/`:

| Module Name | Top-Level Path | Core Package Path | Risk |
|---|---|---|---|
| `policy_engine.py` | `src/policy_engine.py` (64L) | `src/hc_trust/policy_engine.py` (55L) | Ambiguous imports for contributors |
| `trust_engine.py` | `src/trust_engine.py` (23L) | `src/hc_trust/trust_engine.py` (59L) | Divergent APIs under the same basename |
| `trust_graph.py` | `src/trust_graph.py` (117L) | `src/hc_trust/trust_graph.py` (86L) | Potential confusion in reviews and tests |

## Tier 4: Notable Top-Level Standalone Modules (`>150` lines)

- `src/append_log.py` (232L, no direct stem match in `tests/`)
- `src/public_verification_explorer.py` (197L, referenced in `tests/`)
- `src/qr_hardening.py` (173L, referenced in `tests/`)
- `src/federation_sync.py` (171L, referenced in `tests/`)
- `src/consensus_rules.py` (158L, referenced in `tests/`)
- `src/public_validator.py` (152L, referenced in `tests/`)

Note: `src/signed_export_package.py` (125L) was explicitly relabeled as checksum-only in PR #1291 (`9b20286`); keep its scope distinct from the Ed25519-signed V2 workflow in `src/hc_trust/offline_package.py`.

## Tier 5: Tiny / Stub Top-Level Candidates (`<=25` lines)

Static scan found **48** non-wrapper modules in `src/*.py` with 25 lines or fewer. None of them (`0/48`) are imported by any other file in `src/` or `scripts/`.

**5 with direct stem matches in `tests/` (keep until test migration is planned):**

`federation_exchange.py` (22L), `trust_engine.py` (23L), `validator_api.py` (18L), `verification_explorer.py` (24L), `witness_consensus.py` (20L).

**43 with no direct stem match in `tests/` (prime candidates to archive or move under `experimental/`):**

`analysis_report.py`, `audit_analytics.py`, `audit_graph.py`, `automation_orchestrator.py`, `browser_bridge.py`, `capability_manifest.py`, `change_summary.py`, `changelog_helper.py`, `compliance_rules.py`, `decentralized_bridge.py`, `deployment_manifest.py`, `developer_client.py`, `distributed_cache.py`, `entity_trust_passport.py`, `error_codes.py`, `fed_sync.py`, `federation_discovery.py`, `federation_sync_event.py`, `forensics_risk.py`, `governance_policy.py`, `governance_vote.py`, `immutable_snapshot_core.py`, `input_validation.py`, `integration_registry.py`, `label_helper.py`, `media_lineage.py`, `mobile_bridge.py`, `organization_profile.py`, `portable_verification.py`, `protocol_graph.py`, `readiness_check.py`, `recovery_continuity.py`, `region_sync.py`, `reviewer_consensus.py`, `signed_bundle.py`, `system_health.py`, `task_queue.py`, `trust_explorer.py`, `trust_index.py`, `trust_memory.py`, `validator_network.py`, `verification_sdk.py`, `visualization_engine.py`.

*(Verify dynamic imports, docs references, and external consumers before moving or removing any module.)*

## Suggested Phased Cleanup Plan (Low Risk)

1. **Document first (completed by this inventory):** Point contributors in `README.md` directly to `src/hc_trust/` and `src/hc_runtime/` as the active surfaces.
2. **Clarify the 3 duplicate basenames:** Decide canonical ownership for `policy_engine.py`, `trust_engine.py`, and `trust_graph.py` before adding new callers.
3. **Quarantine concept stubs into `experimental/` or `legacy/`:** Start with a reviewed batch of the 43 unimported, untested `<=25`-line stubs—keeping `src/hash.py`, `src/qr.py`, `src/verify_hashes.py`, and all of `src/hc_runtime/` untouched.
4. **Separate repo-inventory hygiene:** Periodically review whether the 611 docs and 28 workflows still serve active workflows or can be indexed/archived in a dedicated docs-control PR.
