# Workflow Security Review

## Purpose

This documentation-only review summarizes current GitHub Actions workflow security categories for HC-TRUST-LAYER. It uses the repository security audit checklist as source material and supports human-supervised validation for workflow changes.

The current audit posture flags GitHub Actions permissions for periodic re-validation, marks workflow triggers as aligned to expected events and paths, and treats generated artifact handling, PR routing, advisory comments, and any merge-related workflow as review-sensitive areas.

## 1. Workflows with write permissions

Workflows with write permissions can change repository state, PR state, labels, comments, or generated artifacts. They require closer review than read-only CI.

Current workflows with explicit write scopes:

- `auto-hash.yml`: only the hash job has `contents: write`; checkout does not persist credentials, and the push uses its step token.
- `pr-risk-labeler.yml`: the label job uses `pull-requests: write` for PR labels. It uses the existing `manual-review` label and removes stale `auto-merge` labels. It does not create or edit repository label definitions.
- `dependabot-patch-merge.yml`: uses `contents: write` for the limited [dependency update policy](security/dependency-update-policy.md). It runs trusted `main` code and reads PR evidence without running PR code. Its dry-run job has read-only scopes.
- `hc-repo-inventory.yml`: the PR inventory is read-only. Only the separate push or manual job on `main` can write attestations for inventory artifacts from that run.
- `hc-review-window-marker.yml`: only the manual marker job has `issues: write` for its issue comment.

Action and reusable workflow references in repository workflows are pinned to full commits. Keep the upstream release tag in a comment for the existing version guard. When updating a pin, verify the target commit in the upstream action repository.

## 2. Workflows using pull_request_target

`pull_request_target` workflows run with base-repository context and must be reviewed carefully, especially when they can write comments, labels, PR metadata, or merge settings.

No current workflow uses `pull_request_target`. The former HC Control Bot comment job duplicated the path scan and required permission to write PR comments. The read-only `hc-control-bot-report.yml` workflow still supplies the path report and artifacts.

## 3. Workflows that can affect labels, comments, merge posture, or artifacts

The following workflow categories affect review routing, advisory visibility, merge expectations, or generated artifacts:

- Label and PR routing: `pr-risk-labeler.yml`.
- Advisory PR path reports: `hc-control-bot-report.yml`.
- Merge posture reporting: `docs-auto-merge.yml`, `enable-auto-merge.yml`, `safe-auto-merge.yml`, `policy-evaluation.yml`, `governance-preflight.yml`.
- Generated hash commits: `auto-hash.yml`.
- Uploaded artifacts: `validate.yml`, `terminology-autofix-suggest.yml`.

These areas are review-sensitive because they can affect the audit trail, reviewer expectations, generated artifact handling, or contributor interpretation of merge readiness.

## 4. Read-only / report-only workflow examples

Read-only workflows use explicit `contents: read` and, where needed, `pull-requests: read`. They run checks, validation, or advisory reporting without writing repository or PR state.

Current read-only/report-only workflow examples include:

- `archive.yml`
- `automation-gate.yml`
- `canonical-artifacts.yml`
- `docs-auto-merge.yml`
- `docs-drift.yml`
- `enable-auto-merge.yml`
- `governance-preflight.yml`
- `hc-control-bot-report.yml`
- `policy-evaluation.yml`
- `pr-scope-guard.yml`
- `safe-auto-merge.yml`
- `terminology-autofix-suggest.yml`
- `terminology.yml`
- `validate.yml`
- `verification-package-schema.yml`
- `verify-archive.yml`

Read-only status does not remove the need to review changed workflow logic, especially when the workflow handles canonical record boundaries, generated artifacts, or trust-kernel-adjacent checks.

## 5. Auto-merge boundary

The [Dependabot patch policy](security/dependency-update-policy.md) defines the limited automated merge exception for eligible dependency updates.

- `docs-auto-merge.yml` is report-only and read-only.
- `enable-auto-merge.yml` is report-only and read-only.
- `safe-auto-merge.yml` is report-only and read-only.
- Other changes follow the human review and merge requirements.

## 6. Manual review expectations for `.github/workflows` changes

Any `.github/workflows` change should receive human-supervised review before merge. Reviewers should check:

- whether permissions remain least-privilege and explicitly scoped;
- whether `pull_request_target` usage is necessary and bounded;
- whether workflow changes affect labels, PR metadata, comments, merge posture, artifacts, or generated files;
- whether untrusted pull request content could run with elevated permissions;
- whether terminology, docs drift, canonical artifact, and relevant test checks still run as expected;
- whether audit trail continuity and reviewer visibility are preserved.

## 7. Recommended rule: workflow changes require human-supervised review

Recommended rule: any change under `.github/workflows` requires human-supervised review and is not eligible for unsupervised auto-merge.

This rule aligns with HC-TRUST-LAYER governance boundaries, the repository security audit checklist, and the expectation that automation affecting review routing, artifacts, comments, or merge behavior remains bounded and reviewable.

## Source material

- `docs/repo-security-audit.md`
- Current workflow definitions under `.github/workflows/`
