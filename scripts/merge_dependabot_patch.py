"""Merge narrowly scoped Dependabot patches using GitHub evidence only."""

from __future__ import annotations

import base64
import json
import os
import re
import sys
from urllib.request import Request, urlopen

REPOSITORY = "yolculuk38-debug/HC-TRUST-LAYER"
REPO_API = f"/repos/{REPOSITORY}"
DEPENDENCIES = frozenset({"anyio", "fastapi", "httpx", "pydantic", "pytest"})
FILES = frozenset({"pyproject.toml", "requirements.txt"})
BLOCKING_LABELS = frozenset({"manual-review", "do-not-merge", "hold"})
REQUIRED_CHECKS = dict.fromkeys(
    ("governance-preflight", "Advisory PR scope boundary guard", "gate",
     "validate-verification-package-example", "docs-drift", "validate",
     "runtime-api-tests", "installed-wheel"),
    "github-actions",
) | {"CodeQL": "github-advanced-security"}
SHA = re.compile(r"[0-9a-f]{40}")
PIN = re.compile(
    r'(?P<prefix>[ \t]*"?(?P<name>[a-z0-9-]+)==)'
    r'(?P<version>[0-9]+\.[0-9]+\.[0-9]+)'
    r'(?P<suffix>(?:; [^"\r\n]+)?(?:",)?[ \t]*)(?P<newline>\r?\n)?'
)
HASH = r"--hash=sha256:[0-9a-f]{64}"
HASH_SEPARATOR = r"(?:[ \t]+|[ \t]*\\\n[ \t]+)"
REVIEW_STATE = """
query($owner: String!, $repo: String!, $number: Int!) {
  repository(owner: $owner, name: $repo) {
    pullRequest(number: $number) {
      reviewDecision
      reviewThreads(first: 100) {
        pageInfo { hasNextPage }
        nodes { isResolved }
      }
    }
  }
}
"""


def patch_pin(before: str, after: str) -> tuple[str, str, str] | None:
    """Accept one changed line with an increasing patch number and no other edits."""
    old_lines = before.splitlines(keepends=True)
    new_lines = after.splitlines(keepends=True)
    if len(old_lines) != len(new_lines):
        return None
    changed = [(a, b) for a, b in zip(old_lines, new_lines) if a != b]
    if len(changed) != 1:
        return None
    old, new = (PIN.fullmatch(line) for line in changed[0])
    if not old or not new:
        return None
    if any(old[key] != new[key] for key in ("prefix", "suffix", "newline")):
        return None
    if old["name"] not in DEPENDENCIES:
        return None
    a, b = (tuple(map(int, match["version"].split("."))) for match in (old, new))
    if a[:2] != b[:2] or a[2] >= b[2]:
        return None
    return old["name"], old["version"], new["version"]


def locked_patch_matches(before: str, after: str, pin: tuple[str, str, str]) -> bool:
    """Allow only the matching version and fresh SHA-256 hashes in one lock entry."""
    name, old, new = pin

    def find_entry(lock: str, version: str) -> re.Match[str] | None:
        entries = list(re.finditer(
            rf"^{re.escape(name)}=={re.escape(version)}(?:{HASH_SEPARATOR}{HASH})+$",
            lock, re.MULTILINE,
        ))
        return entries[0] if len(entries) == 1 else None

    previous = find_entry(before, old)
    updated = find_entry(after, new)
    return (
        previous is not None and updated is not None
        and before[:previous.start()] == after[:updated.start()]
        and before[previous.end():] == after[updated.end():]
        and not set(re.findall(HASH, previous[0])).intersection(re.findall(HASH, updated[0]))
    )


def required_checks_pass(data: dict, head: str) -> bool:
    rows = data["check_runs"]
    if data["total_count"] != len(rows):
        return False
    for name, app in REQUIRED_CHECKS.items():
        matches = [row for row in rows if row["name"] == name and row["app"]["slug"] == app]
        if not matches or any(
            row["head_sha"] != head or row["conclusion"] != "success" for row in matches
        ):
            return False
    return True


def eligible_pr(pr: dict, main_sha: str) -> bool:
    return (
        pr["state"] == "open"
        and not pr["draft"]
        and pr["user"]["login"] == "dependabot[bot]"
        and pr["user"]["type"] == "Bot"
        and pr["head"]["repo"]["full_name"] == REPOSITORY
        and pr["base"]["repo"]["full_name"] == REPOSITORY
        and pr["head"]["ref"].startswith("dependabot/pip/")
        and pr["base"]["ref"] == "main"
        and pr["base"]["sha"] == main_sha
        and bool(SHA.fullmatch(pr["head"]["sha"]))
        and pr["mergeable_state"] == "clean"
        and pr["changed_files"] == len(FILES)
        and not BLOCKING_LABELS.intersection(label["name"].lower() for label in pr["labels"])
    )


class GitHub:
    def __init__(self, token: str) -> None:
        self.token = token

    def call(self, path: str, *, method: str = "GET", data: dict | None = None):
        req = Request(
            "https://api.github.com" + path,
            method=method,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            data=json.dumps(data).encode() if data is not None else None,
        )
        with urlopen(req, timeout=20) as response:
            return json.load(response)

    def main(self) -> str:
        return self.call(f"{REPO_API}/git/ref/heads/main")["object"]["sha"]

    def contents(self, name: str, sha: str) -> str:
        file = self.call(f"{REPO_API}/contents/{name}?ref={sha}")
        if file["type"] != "file" or file["encoding"] != "base64":
            raise ValueError("Expected a regular dependency declaration")
        return base64.b64decode("".join(file["content"].split()), validate=True).decode("utf-8")

    def resolved(self, number: int) -> bool:
        owner, repo = REPOSITORY.split("/")
        result = self.call(
            "/graphql", method="POST",
            data={"query": REVIEW_STATE, "variables": {"owner": owner, "repo": repo, "number": number}},
        )
        if result.get("errors"):
            return False
        pr = result["data"]["repository"]["pullRequest"]
        threads = pr["reviewThreads"]
        return (
            pr["reviewDecision"] in (None, "APPROVED")
            and not threads["pageInfo"]["hasNextPage"]
            and all(thread["isResolved"] for thread in threads["nodes"])
        )


def run(api: GitHub, *, dry_run: bool) -> None:
    base = api.main()
    for item in api.call(f"{REPO_API}/pulls?state=open&base=main&sort=created&direction=asc&per_page=100"):
        if item["user"]["login"] != "dependabot[bot]":
            continue
        number = int(item["number"])
        endpoint = f"{REPO_API}/pulls/{number}"
        # An API error aborts instead of falling through to a more permissive route.
        pr = api.call(endpoint)
        if not eligible_pr(pr, base):
            print(f"#{number}: held by PR scope, labels or current base")
            continue
        head = pr["head"]["sha"]
        cmp = api.call(f"{REPO_API}/compare/{base}...{head}")
        files = api.call(f"{endpoint}/files?per_page=100")
        if (
            cmp["merge_base_commit"]["sha"] != base
            or len(files) != len(FILES)
            or {file["filename"] for file in files} != FILES
            or any(file["status"] != "modified" for file in files)
        ):
            print(f"#{number}: held by ancestry or changed paths")
            continue
        pin = patch_pin(api.contents("pyproject.toml", base), api.contents("pyproject.toml", head))
        if pin is None or not locked_patch_matches(
            api.contents("requirements.txt", base), api.contents("requirements.txt", head), pin
        ):
            print(f"#{number}: held by patch policy")
            continue
        checks = api.call(f"{REPO_API}/commits/{head}/check-runs?filter=latest&per_page=100")
        if not required_checks_pass(checks, head) or not api.resolved(number):
            print(f"#{number}: held by checks or review")
            continue
        if dry_run:
            print(f"#{number}: eligible (dry run, no merge)")
            continue
        latest = api.call(endpoint)
        if (
            api.main() != base
            or latest["head"]["sha"] != head
            or not eligible_pr(latest, base)
            or not api.resolved(number)
        ):
            raise RuntimeError("PR or base moved; wait for the next run")
        merge = api.call(endpoint + "/merge", method="PUT", data={"sha": head, "merge_method": "squash"})
        if not merge["merged"]:
            raise RuntimeError(f"GitHub did not merge #{number}")
        print(f"#{number}: merged {merge['sha']}")
        return


if __name__ == "__main__":
    if os.environ.get("GITHUB_REPOSITORY") != REPOSITORY or os.environ.get("GITHUB_REF") != "refs/heads/main":
        sys.exit("Run from the canonical repository's main branch")
    run(GitHub(os.environ["HC_MERGE_TOKEN"]), dry_run=os.environ.get("HC_DRY_RUN") != "false")
