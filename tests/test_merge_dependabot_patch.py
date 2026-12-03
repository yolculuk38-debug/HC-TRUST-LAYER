from copy import deepcopy

import pytest

from scripts.merge_dependabot_patch import (
    REPOSITORY,
    REPO_API,
    REQUIRED_CHECKS,
    patch_pin,
    required_checks_pass,
    run,
)

BASE, HEAD = "a" * 40, "b" * 40
OLD_LOCK = "pydantic==2.14.3 \\\n    --hash=sha256:" + "0" * 64 + "\n"
NEW_LOCK = (
    "pydantic==2.14.4 \\\n    --hash=sha256:" + "1" * 64
    + " \\\n    --hash=sha256:" + "2" * 64 + "\n"
)


@pytest.mark.parametrize(
    "new",
    [
        "fastapi==0.167.0\n",
        "fastapi==0.166.0rc1\n",
        "fastapi==0.166.1\nhttpx==1.0.0\n",
        "fastapi==0.166.1 --index-url https://example.invalid/\n",
        "fastapi==0.166.1",
        "pydantic==0.166.1\n",
    ],
)
def test_diff_cannot_change_more_than_a_patch_number(new):
    assert patch_pin("fastapi==0.166.0\n", new) is None


def test_pyproject_environment_marker_is_preserved():
    previous = '  "pytest==9.2.0; python_version >= \'3.10\'",\n'
    assert patch_pin(previous, previous.replace("9.2.0", "9.2.1")) == ("pytest", "9.2.0", "9.2.1")
    assert patch_pin(previous, previous.replace("3.10", "3.11").replace("9.2.0", "9.2.1")) is None


class FakeGitHub:
    def __init__(self):
        self.pr = {
            "number": 123, "state": "open", "draft": False,
            "user": {"login": "dependabot[bot]", "type": "Bot"},
            "base": {"ref": "main", "sha": BASE, "repo": {"full_name": REPOSITORY}},
            "head": {"ref": "dependabot/pip/pydantic", "sha": HEAD, "repo": {"full_name": REPOSITORY}},
            "labels": [], "mergeable_state": "clean", "changed_files": 2,
        }
        self.files = [{"filename": p, "status": "modified"} for p in ("requirements.txt", "pyproject.toml")]
        self.merge_base = BASE
        self.checks = [
            {"name": name, "head_sha": HEAD, "app": {"slug": app}, "conclusion": "success"}
            for name, app in REQUIRED_CHECKS.items()
        ]
        self.ready = True
        self.writes = []
        self.requests_for_pr = 0
        self.move_head = False
        self.new_lock = NEW_LOCK

    def call(self, path, *, method="GET", data=None):
        if method != "GET":
            self.writes.append((path, method, data))
            return {"merged": True, "sha": "c" * 40}
        if "/pulls?" in path:
            return [deepcopy(self.pr)]
        if path.endswith("/pulls/123"):
            result = deepcopy(self.pr)
            self.requests_for_pr += 1
            if self.move_head and self.requests_for_pr > 1:
                result["head"]["sha"] = "d" * 40
            return result
        if "/compare/" in path:
            return {"merge_base_commit": {"sha": self.merge_base}}
        if "/files?" in path:
            return self.files
        if "/check-runs?" in path:
            return {"total_count": len(self.checks), "check_runs": self.checks}
        raise AssertionError(path)

    def contents(self, path, sha):
        pin = "pydantic==2.14.3" if sha == BASE else "pydantic==2.14.4"
        if path == "pyproject.toml":
            return f'  "{pin}",\n'
        return OLD_LOCK if sha == BASE else self.new_lock

    def main(self):
        return BASE

    def resolved(self, number):
        assert number == 123
        return self.ready


@pytest.mark.parametrize("blocked", ["neutral", "spoofed-check", "manual-review", "fork", "base", "thread", "workflow-edit", "dry-run"])
def test_held_pr_never_reaches_merge(blocked):
    api = FakeGitHub()
    if blocked == "neutral":
        api.checks[-1]["conclusion"] = "neutral"
    elif blocked == "spoofed-check":
        api.checks[-1]["app"]["slug"] = "github-actions"
    elif blocked == "manual-review":
        api.pr["labels"] = [{"name": "manual-review"}]
    elif blocked == "fork":
        api.pr["head"]["repo"]["full_name"] = "outside/project"
    elif blocked == "base":
        api.merge_base = "c" * 40
    elif blocked == "thread":
        api.ready = False
    elif blocked == "workflow-edit":
        api.files[0]["filename"] = ".github/workflows/ci.yml"
    run(api, dry_run=blocked == "dry-run")
    assert not api.writes


def test_eligible_patch_uses_the_checked_head_for_squash():
    api = FakeGitHub()
    run(api, dry_run=False)
    assert api.writes == [
        (f"{REPO_API}/pulls/123/merge", "PUT", {"sha": HEAD, "merge_method": "squash"})
    ]


@pytest.mark.parametrize(
    "lock",
    [
        NEW_LOCK.replace("2.14.4", "2.14.5"),
        NEW_LOCK.replace("1" * 64, "0" * 64),
        "pydantic==2.14.4\n",
        NEW_LOCK.replace("--hash=sha256:", "--hash=md5:"),
        NEW_LOCK + "--extra-index-url https://example.invalid\n",
        NEW_LOCK + "pydantic-core==2.50.6 --hash=sha256:" + "3" * 64 + "\n",
    ],
)
def test_unexpected_lock_changes_hold_the_pr(lock):
    api = FakeGitHub()
    api.new_lock = lock
    run(api, dry_run=False)
    assert not api.writes


def test_head_moving_before_merge_is_rejected():
    api = FakeGitHub()
    api.move_head = True
    with pytest.raises(RuntimeError, match="moved"):
        run(api, dry_run=False)
    assert not api.writes


def test_truncated_checks_do_not_count_as_complete():
    rows = FakeGitHub().checks
    assert not required_checks_pass({"total_count": len(rows) + 1, "check_runs": rows}, HEAD)
