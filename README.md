# HC-TRUST-LAYER

> **Documentation Status**
> - **status:** PARTIAL
> - **scope:** Repository entrypoint, verification map navigation, and trust kernel orientation.
> - **canonical relevance:** Advisory index into canonical record and schema boundaries; not a canonical record surface.
> - **runtime relevance:** High for operator/reviewer navigation; does not define runtime enforcement logic.

[![Apache-2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
![MVP Status](https://img.shields.io/badge/Status-MVP%20(Early--Stage)-orange)
![Trust Infrastructure](https://img.shields.io/badge/Category-Trust%20Infrastructure-4c1)
![Verification Workflow](https://img.shields.io/badge/Focus-Verification%20Workflow-6f42c1)
[![HC-TRUST-LAYER Validation](../../actions/workflows/validate.yml/badge.svg)](../../actions/workflows/validate.yml)

> HC:// trust infrastructure for verification workflow transparency, provenance visibility, and human-supervised validation.

The concrete local workflow today checks whether files listed in an HC verification package still match the SHA-256 digests in its manifest. From a Python 3.14+ checkout, install and run `hc-trust verify-package examples/verification-package/valid --summary`. A `VERIFIED` result describes those local package-integrity checks in that run; it does not authenticate who created the manifest or establish signer identity, witness authority, external time, legal truth, or production readiness. Human review remains responsible for any consequential use.

HC-TRUST-LAYER is early-stage, advisory, human-supervised verification infrastructure. It also contains separate record, QR, witness, audit, runtime, and public-demo surfaces at different implementation stages. CI checks and bot reports are evidence or advisory support, not trust authority; human maintainers/reviewers make the final decision.

## What Works Today

The package-integrity command above is the current local verification workflow. The Public Validator demo is a separate static, bundled-fixture experience; it does not call that verifier. For repository orientation, use [START_HERE onboarding](docs/START_HERE.md). Current working surfaces include:

- Mini Public Validator Demo: `advisory_only: true`, `public_safe: true`, `truth_guarantee: false`, and human final authority preserved.
- START_HERE onboarding for first-click orientation.
- Local verification-package integrity CLI (`hc-trust verify-package`).
- Advisory runtime baseline.
- Evidence-only HC Optical Egress Guard evaluator with a documented event-triggered pre/post-capture and independent-enforcement roadmap; physical sensors and hardware enforcement are not connected.
- Telemetry contract review completed.
- Replay / continuity coverage completed.
- Runtime stabilization review completed.
- Operating layer review completed.
- Navigation/current-state refresh completed.

### Still Not Claimed

- No production readiness.
- No objective-truth finality.
- No security certification.
- No autonomous AI finality.
- No live federation guarantee.
- No institutional/legal finality.

## Quick Navigation

- [Scan the Public Validator Demo QR](docs/demo/public-validator-demo-qr-entry.md)
- [Open the live Public Validator result card](https://yolculuk38-debug.github.io/HC-TRUST-LAYER/demo/public-validator-static-viewer.html?record_id=HC-DEMO-PV-FIXTURE-FOOD-0001#result-heading)
- [Try the Public Validator Demo](#try-the-public-validator-demo)
- [Local Public Validator lookup quickstart](docs/demo/public-validator-local-lookup-quickstart.md)
- [Combined local QR/Public Validator CLI](docs/security/qr-combined-local-public-validator.md#cli-entry-point)
- [HC Optical Egress Guard evidence-only MVP](docs/architecture/hc-egress-guard-mvp.md)
- [MVP Snapshot](#mvp-snapshot)
- [Start Here navigation guide](docs/START_HERE.md)
- [Current project state](docs/project-control/project-state.md)
- [GitHub issues](https://github.com/yolculuk38-debug/HC-TRUST-LAYER/issues) and [pull requests](https://github.com/yolculuk38-debug/HC-TRUST-LAYER/pulls)
- [Contributor Start Here](docs/contributor-start-here.md)
- [Community Governance Summary](docs/community-governance.md)
- [Issue Workflow Guide](docs/issue-workflow.md)
- [Maintainer Triage Guide](docs/maintainer-triage.md)
- [Demo & Verification Viewer](#demo--verification-viewer)
- [Try local verification preview](#try-local-verification-preview-entry-point)
- [Public trial quickstart](docs/public_trial_quickstart.md)
- [Local advisory runtime runbook](docs/local_runtime_runbook.md)
- [Current Local Package Check](#current-local-package-check)
- [Architecture Overview](#architecture-overview)
- [Repository Structure](#repository-structure)
- [Contributing](#contributing)
- [Supervised automation policy](docs/supervised_automation_policy.md)
- [Security & Responsible Use](#security--responsible-use)
- [IP / Brand / Idea Use Notice](#ip--brand--idea-use-notice)
- [Historical Origin](#historical-origin)
- [Long-Term Direction](#long-term-direction)

## MVP Snapshot

Current phase: local verification-package stabilization, evidence-boundary hardening, and human-supervised review. These are scoped repository tools and examples, not a unified production verification service.

- Implemented package check: the versioned local manifest must include package and record IDs, and every package file must be listed or referenced by supported proof metadata. The verifier checks canonical SHA-256 digests and rejects duplicate keys or paths, unknown fields, unlisted files, symlinks, and special filesystem objects; other payload bytes remain opaque.
- Separate demo: static bundled examples help readers inspect advisory presentation; they are not proof generated by the package CLI.
- Positioning: local evidence integrity support for human review, not signer authentication, external timestamp verification, truth adjudication, certification, or production service.
- Canonical boundaries: schema continuity, provenance continuity, audit trail continuity.
- Next safe direction: docs-only navigation/index refresh or public validator / explorer planning; avoid repeating telemetry, replay, or runtime review unless new evidence appears.

Key docs:

### Implementation Status View

- **Implemented systems:** local package-to-manifest SHA-256 integrity checking; record integrity baseline; bounded public lookup and QR advisory surfaces.
- **Experimental systems (partial):** witness/signature expansion, explorer/index visibility, trust scoring foundations.
- **Conceptual future layers (planned/research):** federation/sync interoperability, ecosystem integrations, long-horizon institutional adapters.

Core architecture/status references:

- Master architecture: [`docs/master-architecture.md`](docs/master-architecture.md)
- Implementation map: [`docs/implementation-map.md`](docs/implementation-map.md)
- Capability status matrix: [`docs/capability-status.md`](docs/capability-status.md)
- Foundation completion and transition: [`docs/FOUNDATION_STATUS.md`](docs/FOUNDATION_STATUS.md)

- MVP CLI viewer: [`docs/mvp-1-cli-viewer.md`](docs/mvp-1-cli-viewer.md)
- Static viewer guide: [`docs/static-viewer.md`](docs/static-viewer.md)
- Verification package examples: [`docs/verification-package-examples.md`](docs/verification-package-examples.md)
- Verification package viewer spec: [`docs/mvp-1-verification-package-viewer.md`](docs/mvp-1-verification-package-viewer.md)

## Demo & Verification Viewer

Use `hc-trust verify-package` to compare package files with the local manifest. Use the static viewer separately to inspect bundled or locally opened JSON and its advisory display. The viewer does not run the package verifier.

A package status applies only to the checks performed on those local files during that invocation. A manifest can describe matching bytes without proving who authored it, whether an issuer or witness is genuine, whether a timestamp came from an external authority, or whether the underlying claim is true. The output supports human review; it is not legal truth, identity finality, forensic certainty, certification authority, or production readiness.

### Try the Public Validator Demo

Use the HC:// Public Validator demo entry points to inspect a public-safe, advisory-only validation flow without claiming production readiness, certification, legal authority, autonomous finality, or truth finality. Demo outputs preserve `public_safe: true` and `truth_guarantee: false` posture and require human-supervised review.

- Scan or open the current QR access aid: [`Public Validator Demo QR entry`](docs/demo/public-validator-demo-qr-entry.md)
- Open the exact live QR fallback target: [`HC-DEMO-PV-FIXTURE-FOOD-0001` result card](https://yolculuk38-debug.github.io/HC-TRUST-LAYER/demo/public-validator-static-viewer.html?record_id=HC-DEMO-PV-FIXTURE-FOOD-0001#result-heading)
- Inspect the static viewer source: [`docs/demo/public-validator-static-viewer.html`](docs/demo/public-validator-static-viewer.html)
- Open a live scenario result: [`banana`](https://yolculuk38-debug.github.io/HC-TRUST-LAYER/demo/public-validator-static-viewer.html?scenario=banana#result-heading), [`building`](https://yolculuk38-debug.github.io/HC-TRUST-LAYER/demo/public-validator-static-viewer.html?scenario=building#result-heading), [`news`](https://yolculuk38-debug.github.io/HC-TRUST-LAYER/demo/public-validator-static-viewer.html?scenario=news#result-heading), or [`qr-spoof`](https://yolculuk38-debug.github.io/HC-TRUST-LAYER/demo/public-validator-static-viewer.html?scenario=qr-spoof#result-heading). These are demo-only navigation links and do not prove QR authenticity or signed payload verification.
- Try the viewer Record ID fixture input with supported demo IDs such as `HC-DEMO-PV-FIXTURE-FOOD-0001`; it only maps bundled fixture IDs to bundled scenarios and does not perform canonical record lookup, backend/API calls, production verification, truth verification, QR authenticity checks, or signed payload verification.
- Unsupported, empty, duplicate, or conflicting `record_id` and `scenario` inputs fail closed: the viewer shows an explicit warning and does not substitute or render another bundled fixture.
- Run the local demo runner: [`scripts/run_public_validator_demo.py`](scripts/run_public_validator_demo.py)
- Read the demo quickstart: [`docs/demo/public-validator-demo-quickstart.md`](docs/demo/public-validator-demo-quickstart.md)
- Run the local `record_id` lookup quickstart: [`docs/demo/public-validator-local-lookup-quickstart.md`](docs/demo/public-validator-local-lookup-quickstart.md). Example: `python scripts/run_public_validator_lookup.py HC-EXAMPLE-2026-0001`. The CLI lookup is local-only, advisory-only, public-safe, not a production API, not truth verification, not QR authenticity proof, not signed payload verification, and not legal/regulatory/safety certification; human review remains required.
- Run the combined local QR/Public Validator check: [`hc-trust qr-public-validator`](docs/security/qr-combined-local-public-validator.md#cli-entry-point). It accepts one QR payload JSON string, checks only allowed local record paths, prints deterministic advisory JSON, and performs no URL fetch or other network lookup.

### Try local verification preview entry point

For the fastest public HC:// demo path on mobile or desktop, start here:

- **Try local verification preview:** [`docs/self-service-verify.html`](docs/self-service-verify.html)
- **No upload**
- **Browser-side SHA-256**
- **Preview only, not registration**

### Try local verification preview

Open the public self-service verification prototype at [`docs/self-service-verify.html`](docs/self-service-verify.html).

- **No upload**
- **Browser-side SHA-256**
- **Preview only, not registration**

This mobile-readable entry point is designed for quick HC:// self-service verification preview before any human-supervised validation handoff.

From a Python 3.14+ checkout, install the package and verify the included sample:

```bash
python -m pip install .
hc-trust verify-package examples/verification-package/valid --summary
```

Exit code `0` means the package's implemented checks returned `VERIFIED`; a
nonzero result means it is invalid or needs review. The status only describes
this local manifest/file-integrity run. Use the static viewer separately for
advisory display examples; it does not run or strengthen the verifier.

Then continue with:

- Static viewer onboarding: [`docs/static-viewer.md`](docs/static-viewer.md)
- MVP-1 public demo quick links: [`docs/demo-index.md`](docs/demo-index.md)
- Public trust guide: [`docs/public/hc-public-trust-guide.md`](docs/public/hc-public-trust-guide.md)
- MVP-1 package viewer specification: [`docs/mvp-1-verification-package-viewer.md`](docs/mvp-1-verification-package-viewer.md)
- Package examples for replay and review: [`docs/verification-package-examples.md`](docs/verification-package-examples.md)

MVP-1 public demo quick links (bundled samples):

- `docs/verification-viewer.html#verified-trace`
- `docs/verification-viewer.html#partial-trace`
- `docs/verification-viewer.html#replay-warning`
- `docs/verification-viewer.html#disputed`
- `docs/verification-viewer.html#unverified`

Shareable hash links map only to bundled demo packages.
Local uploaded package content is not stored in URL state.
For reviewer handoff, prefer mobile-first checks so trust labels and warnings remain readable on phone-sized viewports.
As with all HC:// trust outcomes, consequential interpretation requires human-supervised validation.

## Current Local Package Check

```text
local package directory + manifest
  -> read manifest-listed files within the package boundary
  -> compare each listed file with its declared SHA-256 digest
  -> VERIFIED / INVALID / REVIEW_REQUIRED for these local checks
  -> human review for interpretation or consequential use
```

The local CLI checks package-to-manifest integrity. Other record, QR, runtime, viewer, provenance, witness, and audit surfaces in this repository are separate capabilities and demos. They do not combine into one end-to-end service that authenticates an issuer or establishes a real-world trust result.

## Local Package Result Types

| Result | Meaning for this command | Exit code |
|---|---|---:|
| `VERIFIED` | All required local package checks passed for this invocation. This does not authenticate the manifest author or the package claim. | `0` |
| `INVALID` | Required input is missing or conflicting, a path is outside the package boundary, or the manifest/parsed proof JSON is malformed. | `1` |
| `REVIEW_REQUIRED` | The local package has warnings or no usable file checks for a stronger scoped result. | `1` |

## Architecture Overview

```text
User
  ↓
Verification Viewer
  ↓
Verification Package
  ↓
Provenance Timeline
  ↓
Validator Review Layer
  ↓
Replay & Dispute Analysis
  ↓
Trust Result
```

This architecture emphasizes transparent review flow, auditable boundaries, and reproducible verification outcomes.

## Repository Structure

- `src/` — HC:// verification tooling and CLI surfaces.
- `records/` — verification records used in validation workflows.
- `examples/` — verification package and record examples.
- `docs/` — protocol graph, verification map, trust kernel, and MVP guidance.
- `scripts/` — repository guardrails (terminology, docs drift, canonical artifact checks).

## Contributing

Contributions are welcome for documentation quality, onboarding clarity, viewer usability, and verification workflow improvements. For issue routing, duplicate checks, evidence expectations, and security-sensitive report handling, see the [Issue Workflow Guide](docs/issue-workflow.md). For pull request preparation, validation, protected paths, and review expectations, see the [PR Workflow Guide](docs/pr-workflow.md).

Before opening a PR:

1. Keep terminology aligned with HC:// and HC-TRUST-LAYER.
2. Keep changes scoped, auditable, and reversible.
3. Run repository checks relevant to your change.
4. Avoid production-readiness or certainty claims not validated in-repo.

## Security & Responsible Use

- Treat outputs as verification signals, not definitive truth claims.
- Preserve audit trail continuity when proposing trust-kernel-adjacent updates.
- Escalate non-trivial policy or validator behavior changes for human-supervised validation.
- Review project boundaries and risks in [`docs/limitations-and-risks.md`](docs/limitations-and-risks.md).

## IP / Brand / Idea Use Notice

HC-TRUST-LAYER is released under Apache-2.0 (see [`LICENSE`](LICENSE)).

“HC://” and related project identity elements remain part of the repository’s attribution and provenance context. Reuse should preserve origin references and avoid implying endorsement, production guarantees, or governance finality.

## Historical Origin

This repository is the canonical active home for HC-TRUST-LAYER. Historical/origin references may appear for provenance continuity and canonical record traceability.

## Long-Term Direction

Long-term direction includes stronger verification package interoperability, clearer trust kernel interfaces, and expanded replay/dispute tooling while maintaining human-supervised validation.

Planning references:

- [`HC_CONSTITUTION.md`](HC_CONSTITUTION.md)
- [`docs/core-stabilization-plan.md`](docs/core-stabilization-plan.md)
- [`docs/mvp-priority-roadmap.md`](docs/mvp-priority-roadmap.md)
- [`docs/architecture-consolidation.md`](docs/architecture-consolidation.md)

## Closing Philosophy

HC:// is designed to make verification workflow evidence inspectable, reproducible, and reviewable across time. HC-TRUST-LAYER aims to strengthen trust decisions through transparent process and provenance—not through unverifiable certainty claims.
