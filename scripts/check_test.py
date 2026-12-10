"""Tests for scripts/check: real commits through the installed hooks, in a throwaway clone of this commit.

    python3 -m pytest scripts/check_test.py
"""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FAKE_KEY = "AKIA" + "Z4OQPLM3XNVXY7HA"
SUPPRESS_PRINT = "# no" + "qa: T201"
STOP_SUITES = '#!/usr/bin/env bash\necho "link.sh tests are stopped in this test clone" >&2\nexit 1\n'
SUITES_REACHED = "link.sh tests failed"


def run(cwd: Path, *args: str, owner: bool = False, data: str | None = None) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "LINTEL_OWNER"}
    env["UV_OFFLINE"] = "1"
    if owner:
        env["LINTEL_OWNER"] = "1"
    return subprocess.run(list(args), cwd=cwd, env=env, input=data, capture_output=True, text=True, check=False)


def git(cwd: Path, *args: str, owner: bool = False) -> subprocess.CompletedProcess[str]:
    return run(cwd, "git", *args, owner=owner)


def link_lintel(tree: Path) -> None:
    """The gate's own way of providing lintel: the checkout's .lint-config, linked in."""
    link = tree / ".lint-config"
    if not link.is_symlink():
        link.rmdir()
        link.symlink_to((ROOT / ".lint-config").resolve())
        git(tree, "update-index", "--skip-worktree", ".lint-config")


def head(cwd: Path) -> str:
    return git(cwd, "rev-parse", "HEAD").stdout.strip()


@pytest.fixture(scope="module")
def clone(tmp_path_factory: pytest.TempPathFactory) -> Path:
    lintel = (ROOT / ".lint-config").resolve()
    if not (lintel / "python").is_dir():
        pytest.fail("lintel is missing. Run: git submodule update --init")
    repo = tmp_path_factory.mktemp("check") / "repo"
    assert git(ROOT, "clone", "-q", "--no-hardlinks", str(ROOT), str(repo)).returncode == 0
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "user.name", "test")
    link_lintel(repo)
    common = Path(git(ROOT, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip())
    if (common / "lintel-tools").is_dir():
        (repo / ".git" / "lintel-tools").symlink_to(common / "lintel-tools")
    installed = run(repo, "./scripts/check", "--install")
    assert installed.returncode == 0, installed.stdout + installed.stderr
    git(repo, "checkout", "-q", "-B", "start")
    # Every push from this clone that gets past the checks stops at the first suite, so the push tier's pytest never
    # runs this file again inside its own test.
    (repo / "scripts" / "link.test.sh").write_text(STOP_SUITES)
    done = git(repo, "commit", "-qm", "stop the push tier at its first suite", "--", "scripts/link.test.sh")
    assert done.returncode == 0, done.stdout + done.stderr
    return repo


@pytest.fixture
def repo(clone: Path) -> Path:
    git(clone, "reset", "-q", "--hard")
    git(clone, "clean", "-qfd")
    git(clone, "checkout", "-q", "-f", "start")
    link_lintel(clone)
    return clone


def append(path: Path, text: str) -> None:
    with path.open("a") as f:
        f.write(text)


def refused(done: subprocess.CompletedProcess[str], message: str) -> bool:
    return done.returncode != 0 and message in done.stdout + done.stderr


def test_commit_a_with_a_secret_is_refused(repo: Path) -> None:
    before = head(repo)
    append(repo / "README.md", f'\naws_key = "{FAKE_KEY}"\n')
    assert refused(git(repo, "commit", "-qam", "key"), "gitleaks found a secret")
    assert head(repo) == before


def test_a_path_commit_with_a_secret_is_refused(repo: Path) -> None:
    append(repo / "README.md", f'\naws_key = "{FAKE_KEY}"\n')
    assert refused(git(repo, "commit", "-qm", "key", "--", "README.md"), "gitleaks found a secret")


def test_unstaged_work_is_neither_checked_nor_touched(repo: Path) -> None:
    append(repo / "README.md", "\nMore words.\n")
    git(repo, "add", "README.md")
    append(repo / "scripts" / "project-settings.py", 'print("unstaged")\n')
    unstaged = (repo / "scripts" / "project-settings.py").read_bytes()
    done = git(repo, "commit", "-qm", "doc")
    assert done.returncode == 0, done.stdout + done.stderr
    assert (repo / "scripts" / "project-settings.py").read_bytes() == unstaged


def test_a_commit_in_a_linked_worktree_is_gated_there(repo: Path, tmp_path: Path) -> None:
    main_head = head(repo)
    wt = tmp_path / "wt"
    git(repo, "worktree", "add", "-q", "-b", "side", str(wt))
    link_lintel(wt)
    append(wt / "README.md", f'\naws_key = "{FAKE_KEY}"\n')
    assert refused(git(wt, "commit", "-qam", "key"), "gitleaks found a secret")
    git(wt, "checkout", "-q", "README.md")
    append(wt / "README.md", "\nMore words.\n")
    done = git(wt, "commit", "-qam", "doc")
    assert done.returncode == 0, done.stdout + done.stderr
    assert git(wt, "log", "-1", "--format=%s").stdout.strip() == "doc"
    assert head(repo) == main_head
    git(repo, "worktree", "remove", "--force", str(wt))
    git(repo, "branch", "-q", "-D", "side")


def test_a_linked_worktree_without_lintel_uses_the_main_worktree_s_copy(repo: Path, tmp_path: Path) -> None:
    wt = tmp_path / "wt"
    git(repo, "worktree", "add", "-q", "-b", "no-lintel", str(wt))
    append(wt / "README.md", "\nMore words.\n")
    done = git(wt, "commit", "-qam", "doc")
    assert done.returncode == 0, done.stdout + done.stderr
    git(wt, "update-index", "--cacheinfo", "160000," + "1" * 40 + ",.lint-config")
    append(wt / "README.md", "\nEven more words.\n")
    git(wt, "add", "README.md")
    assert refused(git(wt, "commit", "-qm", "doc"), "git submodule update --init .lint-config")
    git(repo, "worktree", "remove", "--force", str(wt))
    git(repo, "branch", "-q", "-D", "no-lintel")


def test_a_linked_worktree_on_a_branch_without_the_gate_is_not_gated(repo: Path, tmp_path: Path) -> None:
    """The hooks are shared by every worktree; one whose HEAD has no scripts/check commits as if there were none."""
    added = git(repo, "log", "--diff-filter=A", "--format=%H", "-1", "--", "scripts/check").stdout.strip()
    wt = tmp_path / "wt"
    git(repo, "worktree", "add", "-q", "-b", "before-the-gate", str(wt), added + "^")
    append(wt / "README.md", f'\naws_key = "{FAKE_KEY}"\n')
    done = git(wt, "commit", "-qam", "key")
    assert done.returncode == 0, done.stdout + done.stderr
    git(repo, "worktree", "remove", "--force", str(wt))
    git(repo, "branch", "-q", "-D", "before-the-gate")


def test_a_change_to_the_gate_needs_the_owner(repo: Path) -> None:
    append(repo / "scripts" / "gate" / "baseline.py", "\n")
    git(repo, "add", "scripts/gate/baseline.py")
    assert refused(git(repo, "commit", "-qm", "gate"), "scripts/gate changed")
    done = git(repo, "commit", "-qm", "gate", owner=True)
    assert done.returncode == 0, done.stdout + done.stderr


def test_a_missing_gate_blocks_the_hook(repo: Path) -> None:
    (repo / "scripts" / "check").unlink()
    append(repo / "README.md", "\nMore words.\n")
    git(repo, "add", "README.md")
    assert refused(git(repo, "commit", "-qm", "doc"), "scripts/check is missing")


def commit_on(repo: Path, branch: str, start: str, files: dict[str, str], owner: bool = False) -> None:
    git(repo, "checkout", "-q", "-B", branch, start)
    link_lintel(repo)
    for name, text in files.items():
        (repo / name).write_text(text)
        git(repo, "add", name)
    done = git(repo, "commit", "-qm", branch, owner=owner)
    assert done.returncode == 0, done.stdout + done.stderr


def test_merging_main_in_judges_only_what_the_merge_changes(repo: Path) -> None:
    start = head(repo)
    gate_code = (repo / "scripts" / "gate" / "baseline.py").read_text() + "\n"
    reviewed = {"scripts/gate/baseline.py": gate_code,
                "scripts/merge_probe.py": 'print("x")  ' + SUPPRESS_PRINT + ' reason=demo; until=2099-01-01\n'}
    commit_on(repo, "trunk", start, reviewed, owner=True)
    commit_on(repo, "feature", start, {"scripts/merge_probe.py": "VALUE = 1\n"})
    commit_on(repo, "clean", start, {"README.md": (repo / "README.md").read_text() + "\nMore words.\n"})
    assert git(repo, "merge", "-q", "--no-ff", "--no-commit", "trunk").returncode == 0
    merged = git(repo, "commit", "-q", "--no-edit")
    assert merged.returncode == 0, merged.stdout + merged.stderr
    assert len(git(repo, "rev-list", "--parents", "-n1", "HEAD").stdout.split()) == 3
    git(repo, "checkout", "-q", "-f", "feature")
    link_lintel(repo)
    assert git(repo, "merge", "-q", "--no-edit", "trunk").returncode != 0
    (repo / "scripts" / "merge_probe.py").write_text('VALUE = 1\nprint("x")  ' + SUPPRESS_PRINT + "\n")
    git(repo, "add", "scripts/merge_probe.py")
    assert refused(git(repo, "commit", "-q", "--no-edit", owner=True), "lacks `reason=")


def merge_in(repo: Path, branch: str) -> None:
    """Start a merge of branch and stop before committing it, as `git merge --no-commit` does."""
    git(repo, "merge", "-q", "--no-ff", "--no-commit", branch)
    link_lintel(repo)


def test_a_merge_that_takes_back_a_stale_copy_is_judged(repo: Path) -> None:
    start = head(repo)
    gate = "scripts/gate/baseline.py"
    commit_on(repo, "trunk", start, {gate: (repo / gate).read_text() + "\n"}, owner=True)
    commit_on(repo, "stale", start, {"README.md": (repo / "README.md").read_text() + "\nMore words.\n"})
    git(repo, "checkout", "-q", "-B", "feature", "trunk")
    merge_in(repo, "stale")
    git(repo, "checkout", "stale", "--", gate)
    assert refused(git(repo, "commit", "-q", "--no-edit"), "scripts/gate changed")


def before_the_claude_settings(repo: Path) -> str:
    """The last commit before .claude/settings.json existed: older history a merge can take a copy back from."""
    added = git(repo, "log", "--diff-filter=A", "--format=%H", "-1", "--", ".claude/settings.json").stdout.strip()
    return added + "^"


def test_a_forged_merge_with_an_ancestor_is_judged(repo: Path) -> None:
    git(repo, "rm", "-q", "--cached", ".claude/settings.json")
    ancestor = before_the_claude_settings(repo)
    merge_head = Path(git(repo, "rev-parse", "--git-path", "MERGE_HEAD").stdout.strip())
    (repo / merge_head).write_text(git(repo, "rev-parse", ancestor).stdout)
    done = git(repo, "commit", "-qm", "forged")
    assert done.returncode != 0, done.stdout + done.stderr
    assert ".claude/settings.json" in done.stdout + done.stderr


def test_merging_main_into_a_file_both_sides_edited_needs_no_owner(repo: Path) -> None:
    start = head(repo)
    lines = [f"VALUE_{i} = {i}\n" for i in range(30)]
    commit_on(repo, "both-base", start, {"scripts/merge_both.py": "".join(lines)})
    commit_on(repo, "trunk", "both-base", {"scripts/merge_both.py": "".join(lines) + 'print("x")  ' + SUPPRESS_PRINT
              + " reason=demo; until=2099-01-01\n"}, owner=True)
    commit_on(repo, "feature", "both-base", {"scripts/merge_both.py": "VALUE_ZERO = 0\n" + "".join(lines[1:])})
    merge_in(repo, "trunk")
    done = git(repo, "commit", "-q", "--no-edit")
    assert done.returncode == 0, done.stdout + done.stderr


def test_a_conflict_resolution_in_a_non_ascii_file_is_judged(repo: Path) -> None:
    start = head(repo)
    name = "scripts/naïve.py"
    commit_on(repo, "trunk", start, {name: "VALUE = 2\n"})
    commit_on(repo, "feature", start, {name: "VALUE = 1\n"})
    git(repo, "merge", "-q", "--no-edit", "trunk")
    link_lintel(repo)
    (repo / name).write_text('VALUE = 1\nprint("x")  ' + SUPPRESS_PRINT + "\n")
    git(repo, "add", name)
    assert refused(git(repo, "commit", "-q", "--no-edit", owner=True), "lacks `reason=")


def test_the_push_tier_judges_a_merge_with_older_history(repo: Path) -> None:
    ancestor = before_the_claude_settings(repo)
    git(repo, "rm", "-q", "--cached", ".claude/settings.json")
    tree = git(repo, "write-tree").stdout.strip()
    git(repo, "reset", "-q")
    tip = git(repo, "commit-tree", tree, "-p", "HEAD", "-p", ancestor, "-m", "forged").stdout.strip()
    base = run(repo, "python3", "-I", "scripts/gate/judged.py", "HEAD", tip, f"{tip} {head(repo)} "
               + git(repo, "rev-parse", ancestor).stdout.strip())
    assert base.returncode == 0, base.stderr
    judged = git(repo, "diff", "--name-only", base.stdout.strip(), tip).stdout.split()
    assert judged == [".claude/settings.json"]


def lintel_copy(tmp_path: Path) -> Path:
    """A clone of the pinned lintel, so a test can dirty it without touching this checkout's."""
    copy = tmp_path / "lintel"
    git(ROOT, "clone", "-q", "--no-hardlinks", str((ROOT / ".lint-config").resolve()), str(copy))
    git(copy, "checkout", "-q", "--detach", git(ROOT, "rev-parse", "HEAD:.lint-config").stdout.strip())
    return copy


@pytest.fixture
def main_lintel(repo: Path, tmp_path: Path) -> Iterator[Path]:
    """Point the main worktree's .lint-config at a clone of the pinned lintel, and back afterwards."""
    copy = lintel_copy(tmp_path)
    link = repo / ".lint-config"
    link.unlink()
    link.symlink_to(copy)
    yield copy
    link.unlink()
    link.symlink_to((ROOT / ".lint-config").resolve())


def test_a_linked_worktree_refuses_a_dirty_main_lintel(repo: Path, tmp_path: Path, main_lintel: Path) -> None:
    lintel = main_lintel
    wt = tmp_path / "wt"
    git(repo, "worktree", "add", "-q", "-b", "dirty-lintel", str(wt))
    append(lintel / "python" / "baseline_guard.py", "\n# edited\n")
    append(wt / "README.md", "\nMore words.\n")
    assert refused(git(wt, "commit", "-qam", "doc"), "git submodule update --init .lint-config")
    git(repo, "worktree", "remove", "--force", str(wt))
    git(repo, "branch", "-q", "-D", "dirty-lintel")


def test_a_linked_worktree_refuses_a_main_lintel_that_is_not_a_repository(
        repo: Path, tmp_path: Path, main_lintel: Path) -> None:
    plain = repo / "plain-lintel"
    shutil.copytree(main_lintel, plain, ignore=shutil.ignore_patterns(".git"))
    link = repo / ".lint-config"
    link.unlink()
    link.symlink_to(plain)
    wt = tmp_path / "wt"
    git(repo, "worktree", "add", "-q", "-b", "plain-lintel", str(wt))
    git(wt, "update-index", "--cacheinfo", "160000," + head(repo) + ",.lint-config")
    append(wt / "README.md", "\nMore words.\n")
    git(wt, "add", "README.md")
    assert refused(git(wt, "commit", "-qm", "doc", owner=True), "git submodule update --init .lint-config")
    git(repo, "worktree", "remove", "--force", str(wt))
    git(repo, "branch", "-q", "-D", "plain-lintel")
    shutil.rmtree(plain)


def judged_names(repo: Path, ref: str, tip: str, specs: list[str]) -> set[str]:
    """Every path judged.py judges TIP on: what differs from any commit it prints."""
    done = run(repo, "python3", "-I", "scripts/gate/judged.py", ref, tip, *specs)
    assert done.returncode == 0, done.stderr
    assert done.stdout.split(), "judged.py printed no commit"
    return {name for base in done.stdout.split() for name in git(repo, "diff", "--name-only", base, tip).stdout.split()}


def pushed_specs(repo: Path, tip: str) -> list[str]:
    """The pre-push hook's own list: each commit no remote has yet, with its parents."""
    return git(repo, "rev-list", "--parents", tip, "--not", "--remotes").stdout.splitlines()


GATE = "scripts/gate/baseline.py"
SETTINGS = ".claude/settings.json"


def tightened(repo: Path, path: str) -> str:
    """path with an owner's change on it: a new deny rule for the settings, a trailing line for gate code."""
    text = (repo / path).read_text()
    if path == SETTINGS:
        return text.replace('"Edit(.git/config)"', '"Edit(.git/config)",\n      "Edit(.env)"')
    return text + "\n"


def stale_branch_keeps_its_copy(repo: Path, path: str) -> None:
    """trunk changes path with the owner; feature, cut before that, merges trunk and keeps its own copy of path."""
    start = head(repo)
    commit_on(repo, "trunk", start, {path: tightened(repo, path)}, owner=True)
    commit_on(repo, "feature", start, {"README.md": (repo / "README.md").read_text() + "\nMore words.\n"})
    merge_in(repo, "trunk")
    git(repo, "checkout", "feature", "--", path)


@pytest.mark.parametrize(("path", "message"), [(GATE, "scripts/gate changed"), (SETTINGS, "needs the owner")])
def test_a_stale_branch_that_keeps_its_copy_over_main_s_change_is_judged(repo: Path, path: str, message: str) -> None:
    stale_branch_keeps_its_copy(repo, path)
    assert refused(git(repo, "commit", "-q", "--no-edit"), message)


def test_a_resolution_that_keeps_what_main_removed_is_judged_against_main_s_copy(repo: Path) -> None:
    start = head(repo)
    name = "scripts/merge_kept.py"
    suppressed = 'print("x")  ' + SUPPRESS_PRINT + " reason=demo; until=2099-01-01\n"
    commit_on(repo, "kept-base", start, {name: "VALUE = 0\n" + suppressed}, owner=True)
    commit_on(repo, "trunk", "kept-base", {name: "VALUE = 2\n"})
    commit_on(repo, "feature", "kept-base", {name: "VALUE = 1\n" + suppressed})
    assert git(repo, "merge", "-q", "--no-edit", "trunk").returncode != 0
    link_lintel(repo)
    (repo / name).write_text("VALUE = 3\n" + suppressed)
    git(repo, "add", name)
    assert refused(git(repo, "commit", "-q", "--no-edit"), "needs the owner")


@pytest.fixture
def remote(repo: Path, tmp_path: Path) -> Iterator[Path]:
    """A bare remote named gate, so a test can push to it through the installed pre-push hook."""
    bare = tmp_path / "remote.git"
    git(repo, "init", "-q", "--bare", str(bare))
    git(repo, "remote", "add", "gate", str(bare))
    yield bare
    git(repo, "remote", "remove", "gate")


def publish(repo: Path, remote: Path, ref: str) -> None:
    """Put ref on the remote's main without a push from repo, so no hook runs, and fetch it back."""
    git(remote, "fetch", "-q", str(repo), f"{ref}:refs/heads/main")
    git(repo, "fetch", "-q", "gate")


def forged_merge(repo: Path, *parents: str) -> str:
    """The merge the index holds, committed with these parents without the commit hook, as a push can carry it."""
    tree = git(repo, "write-tree").stdout.strip()
    git(repo, "reset", "-q")
    return git(repo, "commit-tree", tree, *(arg for p in parents for arg in ("-p", p)), "-m", "forged").stdout.strip()


def test_the_push_tier_judges_a_stale_copy_kept_over_main_s_change(repo: Path, remote: Path) -> None:
    stale_branch_keeps_its_copy(repo, GATE)
    tip = forged_merge(repo, "feature", "trunk")
    publish(repo, remote, "trunk")
    assert GATE in judged_names(repo, git(repo, "rev-parse", "feature^").stdout.strip(), tip, pushed_specs(repo, tip))


def feed(repo: Path, data: str, *args: str) -> str:
    """git with data on stdin; its output, stripped."""
    done = run(repo, "git", *args, data=data)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def test_a_merge_that_puts_a_directory_where_main_changed_a_file_is_judged(repo: Path) -> None:
    start = head(repo)
    path = "scripts/gate/baseline_test.py"
    commit_on(repo, "trunk", start, {path: (repo / path).read_text() + "\n"}, owner=True)
    trunk = head(repo)
    git(repo, "checkout", "-q", "-f", start)
    link_lintel(repo)
    git(repo, "rm", "-q", path)
    (repo / path).mkdir()
    (repo / path / "notes.md").write_text("A directory in the gate file's place.\n")
    git(repo, "add", path)
    feature = forged_merge(repo, start)
    tree = git(repo, "rev-parse", f"{feature}^{{tree}}").stdout.strip()
    tip = git(repo, "commit-tree", tree, "-p", feature, "-p", trunk, "-m", "forged").stdout.strip()
    assert path in judged_names(repo, feature, tip, [f"{tip} {feature} {trunk}"])


def orphan_merge(repo: Path, path: str) -> str:
    """An unrelated root commit holding one file, merged with this branch, deleting path."""
    notes = feed(repo, "Notes kept apart from the code.\n", "hash-object", "-w", "--stdin")
    root_tree = feed(repo, f"100644 blob {notes}\tNOTES.md\n", "mktree")
    root = git(repo, "commit-tree", root_tree, "-m", "notes").stdout.strip()
    git(repo, "rm", "-q", "--cached", path)
    git(repo, "update-index", "--add", "--cacheinfo", f"100644,{notes},NOTES.md")
    return forged_merge(repo, root, "HEAD")


ORPHAN_DELETES = [("scripts/gate/baseline_test.py", "scripts/gate changed"), (SETTINGS, "needs the owner"),
                  (".lintel-baseline.json", "was deleted")]


@pytest.mark.parametrize("path", [path for path, _ in ORPHAN_DELETES])
def test_the_push_tier_judges_a_deletion_in_a_merge_with_an_unrelated_root(
        repo: Path, remote: Path, path: str) -> None:
    publish(repo, remote, "HEAD")
    tip = orphan_merge(repo, path)
    assert path in judged_names(repo, "4b825dc642cb6eb9a060e54bf8d69288fbee4904", tip, pushed_specs(repo, tip))


def push(repo: Path, commit: str) -> subprocess.CompletedProcess[str]:
    """Push commit as a new branch through the pre-push hook. The clone's link.test.sh fails, so a push every check
    before the suites accepts stops there (SUITES_REACHED)."""
    return git(repo, "push", "gate", f"{commit}:refs/heads/feature")


def test_the_pre_push_hook_refuses_a_stale_copy_kept_over_main_s_change(repo: Path, remote: Path) -> None:
    stale_branch_keeps_its_copy(repo, GATE)
    tip = forged_merge(repo, "feature", "trunk")
    publish(repo, remote, "trunk")
    assert refused(push(repo, tip), "scripts/gate changed")


@pytest.mark.parametrize(("path", "message"), ORPHAN_DELETES)
def test_the_pre_push_hook_refuses_a_deletion_in_a_merge_with_an_unrelated_root(
        repo: Path, remote: Path, path: str, message: str) -> None:
    publish(repo, remote, "HEAD")
    assert refused(push(repo, orphan_merge(repo, path)), message)


def test_the_pre_push_hook_passes_a_clean_merge_of_main_to_the_suites(repo: Path, remote: Path) -> None:
    start = head(repo)
    commit_on(repo, "trunk", start, {GATE: tightened(repo, GATE)}, owner=True)
    commit_on(repo, "feature", start, {"README.md": (repo / "README.md").read_text() + "\nMore words.\n"})
    merge_in(repo, "trunk")
    merged = git(repo, "commit", "-q", "--no-edit")
    assert merged.returncode == 0, merged.stdout + merged.stderr
    publish(repo, remote, "trunk")
    done = push(repo, "HEAD")
    assert refused(done, SUITES_REACHED), done.stdout + done.stderr
    assert "merges in the push" in done.stdout + done.stderr


def dated(repo: Path, of: str, parents: list[str], when: int) -> str:
    """A commit with of's tree and these parents, committed at unix time when (a skewed clock, as git allows)."""
    tree = git(repo, "rev-parse", f"{of}^{{tree}}").stdout.strip()
    stamp = f"test <test@example.com> {when} +0000"
    text = f"tree {tree}\n" + "".join(f"parent {p}\n" for p in parents) + f"author {stamp}\ncommitter {stamp}\n\n{of}\n"
    return feed(repo, text, "hash-object", "-t", "commit", "-w", "--stdin")


def test_the_pre_push_hook_judges_from_the_oldest_pushed_commit_whatever_the_dates(repo: Path, remote: Path) -> None:
    """A gate edit with a later date than a child of it must not become the base the push is judged from."""
    start = head(repo)
    publish(repo, remote, start)
    commit_on(repo, "p", start, {GATE: tightened(repo, GATE)}, owner=True)
    commit_on(repo, "q", "p", {"README.md": (repo / "README.md").read_text() + "\nMore words.\n"})
    commit_on(repo, "s", "p", {"NOTICE.md": (repo / "NOTICE.md").read_text() + "\nMore words.\n"})
    git(repo, "checkout", "-q", "-B", "m", "q")
    assert git(repo, "merge", "-q", "--no-edit", "s").returncode == 0
    gate_edit = dated(repo, "p", [start], 1_900_000_000)
    after = dated(repo, "q", [gate_edit], 1_900_000_100)
    long_ago = dated(repo, "s", [gate_edit], 946_684_800)
    tip = dated(repo, "m", [after, long_ago], 1_900_000_200)
    done = push(repo, tip)
    assert f"pushed commits {gate_edit[:7]}.." in done.stdout + done.stderr, done.stdout + done.stderr
    assert refused(done, "scripts/gate changed"), done.stdout + done.stderr


def test_the_pre_push_hook_refuses_a_stale_copy_restored_after_a_clean_merge_of_main(repo: Path, remote: Path) -> None:
    """The stale branch merges main cleanly, then a plain commit puts its old gate file back over main's change."""
    start = head(repo)
    commit_on(repo, "trunk", start, {GATE: tightened(repo, GATE)}, owner=True)
    commit_on(repo, "feature", start, {"README.md": (repo / "README.md").read_text() + "\nMore words.\n"})
    merge_in(repo, "trunk")
    merged = git(repo, "commit", "-q", "--no-edit")
    assert merged.returncode == 0, merged.stdout + merged.stderr
    git(repo, "checkout", start, "--", GATE)
    tip = forged_merge(repo, "HEAD")
    publish(repo, remote, "trunk")
    done = push(repo, tip)
    assert refused(done, "scripts/gate changed"), done.stdout + done.stderr


@pytest.mark.parametrize("renamer", ["trunk", "feature"])
def test_merging_main_where_one_side_renamed_a_gate_file_the_other_edited_needs_no_owner(
        repo: Path, renamer: str) -> None:
    start = head(repo)
    old, new = "scripts/gate/rename_probe.py", "scripts/gate/renamed_probe.py"
    lines = [f"VALUE_{i} = {i}\n" for i in range(30)]
    commit_on(repo, "rename-base", start, {old: "".join(lines)}, owner=True)
    edited = {old: "VALUE_ZERO = 0\n" + "".join(lines[1:])}
    git(repo, "checkout", "-q", "-B", renamer, "rename-base")
    git(repo, "mv", old, new)
    assert git(repo, "commit", "-qm", "rename", owner=True).returncode == 0
    commit_on(repo, "feature" if renamer == "trunk" else "trunk", "rename-base", edited, owner=True)
    git(repo, "checkout", "-q", "-f", "feature")
    merge_in(repo, "trunk")
    assert (repo / new).read_text().startswith("VALUE_ZERO = 0\n") and not (repo / old).exists()
    done = git(repo, "commit", "-q", "--no-edit")
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.parametrize(("name", "text", "message"), [
    ("scripts/ruff_probe.py", 'print("x")\n', "Ruff found the problems above"),
    ("scripts/shell_probe.sh", "#!/usr/bin/env bash\nunused=1\n", "above the baseline"),
    ("docs/probe.md", "See [the missing page](missing-page.md).\n", "Fix the doc named above"),
])
def test_a_commit_with_a_new_finding_is_refused(repo: Path, name: str, text: str, message: str) -> None:
    (repo / name).write_text(text)
    git(repo, "add", name)
    assert refused(git(repo, "commit", "-qm", "probe"), message)


def test_a_broken_agent_guard_is_refused(repo: Path) -> None:
    guard = repo / ".claude" / "hooks" / "guard_bash.py"
    guard.write_text(guard.read_text().replace('"no-verify": "--no-verify skips', '"no-verify-off": "--no-verify skips'))
    git(repo, "add", ".claude/hooks/guard_bash.py")
    assert refused(git(repo, "commit", "-qm", "guard", owner=True), "agent guard's tests failed")


def test_a_main_worktree_with_an_edited_lintel_is_refused(repo: Path, main_lintel: Path) -> None:
    append(main_lintel / "python" / "baseline_guard.py", "\n# edited\n")
    append(repo / "README.md", "\nMore words.\n")
    assert refused(git(repo, "commit", "-qam", "doc"), "git submodule update --init .lint-config")


def test_the_pre_push_hook_refuses_a_secret_in_a_pushed_commit(repo: Path, remote: Path) -> None:
    publish(repo, remote, "HEAD")
    append(repo / "README.md", f'\naws_key = "{FAKE_KEY}"\n')
    git(repo, "add", "README.md")
    assert refused(push(repo, forged_merge(repo, "HEAD")), "gitleaks found a secret in a pushed commit")


def test_a_push_of_a_gated_branch_from_an_ungated_checkout_is_refused(
        repo: Path, remote: Path, tmp_path: Path) -> None:
    added = git(repo, "log", "--diff-filter=A", "--format=%H", "-1", "--", "scripts/check").stdout.strip()
    wt = tmp_path / "wt"
    git(repo, "worktree", "add", "-q", "--detach", str(wt), added + "^")
    assert refused(git(wt, "push", "gate", "start:refs/heads/gated"), "Push it from a worktree on a branch")
    append(wt / "README.md", "\nMore words.\n")
    assert git(wt, "commit", "-qam", "doc").returncode == 0
    done = git(wt, "push", "gate", "HEAD:refs/heads/ungated")
    assert done.returncode == 0, done.stdout + done.stderr
    git(repo, "worktree", "remove", "--force", str(wt))


def edited(path: Path) -> str:
    """path with a small edit that keeps it valid: its JSON fragment's comment, or a trailing comment."""
    text = path.read_text()
    if path.suffix == ".json":
        return text.replace('"_comment": "', '"_comment": "Edited. ', 1)
    return text + "\n# edited\n"


LINKED = [  # what a project that links a skill, or applies its settings, runs
    "skills/dispatch-sandbox-agents/hooks/sandbox_ce_gate.py",
    "skills/dispatch-sandbox-agents/hooks/ce_lifecycle_guard.py",
    "skills/shinka/hooks/guard.py",
    "skills/dispatch-sandbox-agents/project-settings.json",
    "skills/milestone-supervisor/project-settings.json",
    "skills/milestone-supervisor/run-milestones.sh",
]


@pytest.mark.parametrize("path", LINKED)
def test_a_change_to_what_linked_projects_run_needs_the_owner(repo: Path, path: str) -> None:
    (repo / path).write_text(edited(repo / path))
    git(repo, "add", path)
    assert refused(git(repo, "commit", "-qm", "linked"), f"what a project that links a skill runs: {path}")
    done = git(repo, "commit", "-qm", "linked", owner=True)
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"LINTEL_OWNER=1 allowed: {path}" in done.stdout + done.stderr


def test_a_new_hook_file_needs_the_owner(repo: Path) -> None:
    path = "skills/shinka/hooks/extra.py"
    (repo / path).write_text('"""A new hook."""\n')
    git(repo, "add", path)
    assert refused(git(repo, "commit", "-qm", "hook"), path)


def test_a_skill_md_hooks_block_needs_the_owner_and_its_prose_does_not(repo: Path) -> None:
    path = repo / "skills" / "shinka" / "SKILL.md"
    text = path.read_text()
    path.write_text(text.replace("hooks/guard.py", "hooks/other.py", 1))
    git(repo, "add", "skills/shinka/SKILL.md")
    assert refused(git(repo, "commit", "-qm", "hooks"), "skills/shinka/SKILL.md")
    path.write_text(text + "\nMore words.\n")
    git(repo, "add", "skills/shinka/SKILL.md")
    done = git(repo, "commit", "-qm", "prose")
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.parametrize("path", ["skills/milestone-supervisor/SETUP.md", "skills/shinka/run.md"])
def test_an_ordinary_skill_edit_needs_no_owner(repo: Path, path: str) -> None:
    append(repo / path, "\nMore words.\n")
    done = git(repo, "commit", "-qam", "doc")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "LINTEL_OWNER=1 allowed" not in done.stdout + done.stderr


def test_the_pre_push_hook_refuses_a_hook_change_without_the_owner(repo: Path, remote: Path) -> None:
    publish(repo, remote, "HEAD")
    path = "skills/shinka/hooks/guard.py"
    commit_on(repo, "feature", head(repo), {path: edited(repo / path)}, owner=True)
    assert refused(push(repo, "HEAD"), f"what a project that links a skill runs: {path}")


def test_a_hook_file_whose_name_git_quotes_needs_the_owner(repo: Path) -> None:
    path = "skills/shinka/hooks/guärd.py"
    (repo / path).write_text('"""A hook git prints quoted."""\n')
    git(repo, "add", path)
    assert refused(git(repo, "commit", "-qm", "hook"), "what a project that links a skill runs: skills/shinka/hooks/gu")


def test_a_file_a_skill_md_hooks_block_names_needs_the_owner(repo: Path) -> None:
    skill = repo / "skills" / "shinka"
    (skill / "check.py").write_text('"""Run by the hooks block."""\n')
    (skill / "SKILL.md").write_text((skill / "SKILL.md").read_text().replace(
        "hooks/guard.py", "check.py", 1))
    git(repo, "add", "skills/shinka")
    done = git(repo, "commit", "-qm", "hooks", owner=True)
    assert done.returncode == 0, done.stdout + done.stderr
    append(skill / "check.py", "# edited\n")
    assert refused(git(repo, "commit", "-qam", "edit"), "skills/shinka/check.py")


def manifest_with(repo: Path, change: str) -> None:
    path = repo / "manifest.json"
    text = path.read_text()
    if change == "move":
        text = text.replace('"path": "skills/shinka"', '"path": "scripts"', 1)
    elif change == "source":
        text = text.replace('"name": "sssf"', '"name": "sssf2"', 1)
    elif change == "drop source":
        text = text[:text.index('"sources": [')] + '"sources": []\n}\n'
    elif change == "split":
        text = text.replace('"summary": "', '"summary": "x\\nshinka\\tskill\\tscripts\\t', 1)
    elif change == "new outside":
        text = text.replace('"skills": [', '"skills": [\n    {"name": "fresh", "path": "scripts"},', 1)
    elif change == "nested name":
        text = text.replace('"skills": [', '"skills": [\n    {"name": "shinka/inner", "path": "skills/shinka/inner"},', 1)
    else:
        text = text.replace('"skills": [', '"skills": [\n    {"name": "fresh", "path": "skills/fresh"},', 1)
    assert text != path.read_text(), change
    path.write_text(text)


@pytest.mark.parametrize("change", ["move", "source", "drop source", "split", "new outside", "nested name"])
def test_a_manifest_change_to_where_a_skill_links_needs_the_owner(repo: Path, change: str) -> None:
    manifest_with(repo, change)
    assert refused(git(repo, "commit", "-qam", "manifest"), "manifest.json")
    done = git(repo, "commit", "-qam", "manifest", owner=True)
    assert done.returncode == 0, done.stdout + done.stderr
    git(repo, "reset", "-q", "--hard", "HEAD~1")  # later tests start from the manifest this test found


def test_a_new_skill_in_its_own_folder_needs_no_owner(repo: Path) -> None:
    manifest_with(repo, "new")
    (repo / "skills" / "fresh").mkdir()
    (repo / "skills" / "fresh" / "SKILL.md").write_text("---\nname: fresh\ndescription: A fresh skill.\n---\n\n# Fresh\n")
    git(repo, "add", "skills/fresh")
    done = git(repo, "commit", "-qam", "manifest")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "LINTEL_OWNER=1 allowed" not in done.stdout + done.stderr


SKILL_MD_CHANGES = {  # each changes what Claude Code does when a linked project loads the skill
    "allowed-tools": ("skills/search-router/SKILL.md", lambda t: t.replace("---\n", "---\nallowed-tools: Bash\n", 1)),
    "injected command": ("skills/search-router/SKILL.md", lambda t: t + "\nContext: !`git log -1`\n"),
    "fenced injection": ("skills/search-router/SKILL.md", lambda t: t + "\n```!\ngit log -1\n```\n"),
    "block description": ("skills/search-router/SKILL.md", lambda t: t.replace(
        "description: Choose how", "description: |\n  Choose how", 1)),
    "duplicate name": ("skills/search-router/SKILL.md", lambda t: t.replace(
        "name: search-router\n", "name: search-router\nname: other\n", 1)),
}


@pytest.mark.parametrize("change", sorted(SKILL_MD_CHANGES))
def test_a_skill_md_change_claude_code_acts_on_needs_the_owner(repo: Path, change: str) -> None:
    path, edit = SKILL_MD_CHANGES[change]
    (repo / path).write_text(edit((repo / path).read_text()))
    assert refused(git(repo, "commit", "-qam", change), f"what a project that links a skill runs: {path}")


def test_a_skill_md_description_needs_no_owner(repo: Path) -> None:
    path = repo / "skills" / "search-router" / "SKILL.md"
    path.write_text(path.read_text().replace("description: Choose how", "description: Decide how", 1))
    done = git(repo, "commit", "-qam", "description")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "LINTEL_OWNER=1 allowed" not in done.stdout + done.stderr


@pytest.mark.parametrize("target", ["skills/search-router", "skills/search-router/SKILL.md"])
def test_a_symlink_under_skills_needs_the_owner(repo: Path, target: str) -> None:
    git(repo, "rm", "-rq", target)
    shutil.rmtree(repo / target, ignore_errors=True)
    (repo / target).symlink_to("shinka" if target == "skills/search-router" else "../shinka/SKILL.md")
    git(repo, "add", target)
    assert refused(git(repo, "commit", "-qm", "symlink"), f"what a project that links a skill runs: {target}")


def test_an_unreadable_manifest_blocks_the_commit(repo: Path) -> None:
    append(repo / "manifest.json", "{")
    assert refused(git(repo, "commit", "-qam", "manifest"), "Could not work out what this change does")


def test_a_hooks_change_after_a_column_0_comment_needs_the_owner(repo: Path) -> None:
    path = repo / "skills" / "shinka" / "SKILL.md"
    path.write_text(path.read_text().replace("hooks:\n  PreToolUse:", "hooks:\n# a note\n  PreToolUse:", 1))
    done = git(repo, "commit", "-qam", "comment", owner=True)
    assert done.returncode == 0, done.stdout + done.stderr
    text = path.read_text()
    path.write_text(text.replace('matcher: "Edit|Write|MultiEdit|NotebookEdit|Bash"', 'matcher: "Edit"', 1))
    assert path.read_text() != text
    assert refused(git(repo, "commit", "-qam", "hooks"), "what a project that links a skill runs: skills/shinka/SKILL.md")


def approve_then_edit(repo: Path, setup: dict[str, str], path: str, old: str, new: str) -> subprocess.CompletedProcess[str]:
    """Commit setup with the owner, then try to commit an edit of path without the owner. Puts the branch back
    afterwards, so the next test does not start from this one's approved setup."""
    start = head(repo)
    for name, text in setup.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text)
        git(repo, "add", name)
    done = git(repo, "commit", "-qm", "setup", owner=True)
    assert done.returncode == 0, done.stdout + done.stderr
    text = (repo / path).read_text()
    assert old in text, old
    (repo / path).write_text(text.replace(old, new, 1))
    git(repo, "add", path)
    done = git(repo, "commit", "-qm", "edit")
    git(repo, "reset", "-q", "--hard", start)
    return done


SKILL = "skills/search-router/SKILL.md"


def test_an_edit_inside_an_approved_command_block_needs_the_owner(repo: Path) -> None:
    md = (repo / SKILL).read_text() + "\n```!\ngit log -1\n```\n"
    done = approve_then_edit(repo, {SKILL: md}, SKILL, "git log -1", "git log -2")
    assert refused(done, f"what a project that links a skill runs: {SKILL}")


def test_a_file_named_through_claude_skill_dir_needs_the_owner(repo: Path) -> None:
    md = (repo / SKILL).read_text().replace("---\n", '---\nhooks:\n  Stop:\n    - hooks:\n        - type: command\n'
                                             '          command: python3 "${CLAUDE_SKILL_DIR}/tool.py"\n', 1)
    tool = "skills/search-router/tool.py"
    done = approve_then_edit(repo, {SKILL: md, tool: '"""Run by a hook."""\n'}, tool, "Run by", "Run, now, by")
    assert refused(done, f"what a project that links a skill runs: {tool}")


def test_a_frontmatter_after_a_blank_line_is_still_gated(repo: Path) -> None:
    md = "\n" + (repo / SKILL).read_text().replace("---\n", "---\nallowed-tools: Bash\n", 1)
    done = approve_then_edit(repo, {SKILL: md}, SKILL, "allowed-tools: Bash", "allowed-tools: Read")
    assert refused(done, f"what a project that links a skill runs: {SKILL}")


def test_a_named_file_outside_skills_needs_the_owner(repo: Path) -> None:
    fragment = "skills/milestone-supervisor/project-settings.json"
    text = (repo / fragment).read_text()
    allow = "{{SKILL_DIR}}/run-milestones.sh:*)"
    assert allow in text
    text = text.replace(allow, allow + '", "Bash({{SKILL_DIR}}/../../NOTICE.md)', 1)
    done = approve_then_edit(repo, {fragment: text}, "NOTICE.md", "\n", "\n\n")
    assert refused(done, "what a project that links a skill runs: NOTICE.md")


def test_a_symlink_replaced_by_a_file_needs_the_owner(repo: Path) -> None:
    link = repo / "skills" / "search-router" / "extra.md"
    link.symlink_to("SKILL.md")
    git(repo, "add", "skills/search-router/extra.md")
    done = git(repo, "commit", "-qm", "link", owner=True)
    assert done.returncode == 0, done.stdout + done.stderr
    link.unlink()
    link.write_text("A plain file now.\n")
    assert refused(git(repo, "commit", "-qam", "file"), "skills/search-router/extra.md")


def test_a_gitlink_under_skills_needs_the_owner(repo: Path) -> None:
    git(repo, "update-index", "--add", "--cacheinfo", f"160000,{head(repo)},skills/vendored")
    assert refused(git(repo, "commit", "-qm", "gitlink"), "what a project that links a skill runs: skills/vendored")


def test_a_tree_without_the_helper_blocks_the_commit(repo: Path) -> None:
    git(repo, "rm", "-q", "scripts/gate/linked.py")
    assert refused(git(repo, "commit", "-qm", "helper", owner=True), "has no scripts/gate/linked.py")


MILESTONES = "skills/milestone-supervisor/project-settings.json"
RUN_RULE = "{{SKILL_DIR}}/run-milestones.sh:*)"
SPELLINGS = {  # a fragment rule naming a file, and the file it names
    "link path": ("$CLAUDE_PROJECT_DIR/.claude/skills/milestone-supervisor/grade.py", "skills/milestone-supervisor/grade.py"),
    "double slash": ("{{SKILL_DIR}}//helper.txt", "skills/milestone-supervisor/helper.txt"),
    "sibling folder": ("{{SKILL_DIR}}-extra/tool.txt", "skills/milestone-supervisor-extra/tool.txt"),
    "space": ("{{SKILL_DIR}}/my tool.txt", "skills/milestone-supervisor/my tool.txt"),
}


@pytest.mark.parametrize("spelling", sorted(SPELLINGS))
def test_a_file_a_fragment_names_in_any_spelling_needs_the_owner(repo: Path, spelling: str) -> None:
    rule, path = SPELLINGS[spelling]
    text = (repo / MILESTONES).read_text()
    assert RUN_RULE in text
    setup = {MILESTONES: text.replace(RUN_RULE, RUN_RULE + f'", "Bash({rule})', 1)}
    if not (repo / path).exists():
        setup[path] = "# a tool\n"
    done = approve_then_edit(repo, setup, path, "\n", "\n\n")
    assert refused(done, f"what a project that links a skill runs: {path}")


def test_an_installer_change_needs_the_owner(repo: Path) -> None:
    append(repo / "scripts" / "link.sh", "# edited\n")
    assert refused(git(repo, "commit", "-qam", "link"), "what a project that links a skill runs: scripts/link.sh")


def test_a_skill_inside_a_skill_needs_the_owner(repo: Path) -> None:
    path = "skills/search-router/.claude/skills/inner/SKILL.md"
    (repo / path).parent.mkdir(parents=True)
    (repo / path).write_text("---\nname: inner\ndescription: Inner.\n---\n")
    git(repo, "add", path)
    # lintel's baseline guard refuses any .claude/ path before linked.py, which lists it as well.
    assert refused(git(repo, "commit", "-qm", "inner"), "needs the owner (LINTEL_OWNER=1)")


def test_a_description_of_a_skill_with_hooks_needs_the_owner(repo: Path) -> None:
    path = repo / "skills" / "shinka" / "SKILL.md"
    text = path.read_text()
    path.write_text(text.replace("description: Rules for", "description: Rules, for", 1))
    assert path.read_text() != text
    assert refused(git(repo, "commit", "-qam", "description"), "what a project that links a skill runs: skills/shinka/SKILL.md")
