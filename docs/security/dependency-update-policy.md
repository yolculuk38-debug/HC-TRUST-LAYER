# Dependency Update Policy

Dependabot proposes Python and GitHub Actions dependency updates on the schedule
in [the repository configuration](../../.github/dependabot.yml). It does not
approve pull requests or change verification authority.

## Automatic squash merge

The [Dependabot patch merge workflow](../../.github/workflows/dependabot-patch-merge.yml)
runs on the default branch. It can merge one PR per scheduled run without a
Copilot subscription. It uses GitHub's repository token and the normal protected
branch merge API.

The PR must be open, come from Dependabot in this repository, target current
`main`, and change only one patch pin for `anyio`, `fastapi`, `httpx`,
`pydantic` or `pytest` in `pyproject.toml` and the same package entry in
`requirements.txt`. The lock entry must carry new SHA-256 hashes. If an update
needs to change a second package, merge it through maintainer review after CI.
The workflow checks the current commit's validation, installed wheel, repository
gates and CodeQL results. It also checks for unresolved review threads and
blocking reviews. The merge request pins the reviewed head SHA. The workflow
does not execute code from the PR, add approvals, or change rulesets.

A `manual-review`, `do-not-merge` or `hold` label stops the automation.
Missing or non-successful checks, stale branches, larger bumps, unlisted
dependencies, changes to GitHub Actions, and changes to the declarations other
than the identical patch pin require maintainer attention. If an initial
Dependabot run lacks CodeQL results, let GitHub finish the analyses or refresh
the PR with a maintainer; never interpret a neutral result as a pass.

Use the workflow's **Run workflow** option with **dry_run** enabled to inspect
why an open PR is held without merging it. This run receives no repository
write permissions. The workflow log records merge
results; GitHub's PR timeline is the persistent merge record. Disable this
workflow in GitHub Actions to pause automatic merges.

GitHub may suppress push-triggered workflows following merges performed with
its built-in Actions token. This policy therefore requires the complete PR
checks before merging. A scheduled or manual follow-up scan is separate evidence
and must not be inferred from the merge.

## Python CI hash lock

Python CI installs only wheels with pinned versions and SHA-256 digests from
`requirements.txt`. The file covers project, test and build dependencies.
Local project installs and wheel builds reuse those packages with the package
index disabled. This verifies downloaded archives against the reviewed lock
file; it does not establish that upstream code is safe.

For a manual dependency update that needs a new resolution, run this from the
repository root with Python 3.14 and [uv](https://docs.astral.sh/uv/):

```bash
python -c 'import tomllib; print(*tomllib.load(open("pyproject.toml", "rb"))["build-system"]["requires"], sep="\n")' |
  uv pip compile --python-version 3.14 --universal --extra test --no-strip-extras \
    --no-annotate --no-header --generate-hashes --only-binary :all: \
    --output-file requirements.txt pyproject.toml -
```

Review the resulting versions and digests, especially changes to indirect
dependencies. Keep the file as ordinary pip requirements so Dependabot can
refresh an individual package pin and its hashes alongside the project manifest.

## Manual review

Check both pin declarations, upstream release notes, CI and the actual changed
files. Review changes to workflow code, verification, signing, schema or
governance independently. Preserve required checks, review threads and the
maintainer's authority over all other changes.
