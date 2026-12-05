"""Tests for project-settings.py. Run: uv run --with pytest pytest -q scripts/project-settings_test.py

Every case works in a throwaway git repository with a hermetic git config, links skills with
the real link.sh, and applies the real fragments shipped under skills/.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
TOOL = HERE / "project-settings.py"
LINK = HERE / "link.sh"
GATE = "dispatch-sandbox-agents"
SUP = "milestone-supervisor"
GATE_FILE = REPO / "skills" / GATE / "hooks" / "sandbox_ce_gate.py"


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    home = tmp_path / "home"
    home.mkdir()
    e = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    e.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CEILING_DIRECTORIES=str(tmp_path),
             GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
             GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    return e


@pytest.fixture
def project(tmp_path: Path, env: dict[str, str]) -> Path:
    p = tmp_path / "proj with space"
    p.mkdir()
    subprocess.run(["git", "init", "-q", str(p)], check=True, env=env)
    subprocess.run(["git", "-C", str(p), "commit", "-q", "--allow-empty", "-m", "init"], check=True, env=env)
    return p


def run(env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["python3", str(TOOL), *args], capture_output=True, text=True, env=env, check=False)


def link(env: dict[str, str], project: Path, *names: str) -> None:
    subprocess.run(["bash", str(LINK), "link", *names, "--project", str(project)],
                   check=True, capture_output=True, env=env)


def settings(project: Path) -> dict:
    return json.loads((project / ".claude/settings.local.json").read_text())


def gate_commands(s: dict) -> list[str]:
    return [h["command"] for m in s.get("hooks", {}).get("PreToolUse", []) if m.get("matcher") == "Bash"
            for h in m.get("hooks", []) if "sandbox_ce_gate.py" in h.get("command", "")]


OWNER = {
    "model": "opus",
    "permissions": {"allow": ["Bash(ls:*)"]},
    "hooks": {
        "PreToolUse": [
            {"matcher": "Bash", "hooks": [{"type": "command", "command": "python3 ~/.claude/hooks/audit.py"}]},
            {"matcher": "Write", "hooks": [{"type": "command", "command": "fmt"}]},
        ],
        "Stop": [{"matcher": "", "hooks": [{"type": "command", "command": "notify-send done"}]}],
    },
}


def test_apply_joins_the_existing_bash_matcher_and_keeps_everything_else(env, project):
    link(env, project, GATE)
    (project / ".claude/settings.local.json").write_text(json.dumps(OWNER, indent=2))
    r = run(env, "apply", GATE, "--project", str(project))
    assert r.returncode == 0, r.stderr
    s = settings(project)
    assert s["model"] == "opus" and s["permissions"]["allow"] == ["Bash(ls:*)"]
    assert [m["matcher"] for m in s["hooks"]["PreToolUse"]] == ["Bash", "Write"]
    bash = s["hooks"]["PreToolUse"][0]["hooks"]
    assert bash[0]["command"] == "python3 ~/.claude/hooks/audit.py"
    (cmd,) = gate_commands(s)
    assert cmd.startswith(f"f={shlex.quote(str(GATE_FILE))};")
    assert s["hooks"]["Stop"] == OWNER["hooks"]["Stop"]


def test_a_second_apply_changes_nothing(env, project):
    link(env, project, GATE, SUP)
    assert run(env, "apply", GATE, SUP, "--project", str(project)).returncode == 0
    before = (project / ".claude/settings.local.json").read_bytes()
    r = run(env, "apply", GATE, SUP, "--project", str(project))
    assert r.returncode == 0 and "no change" in r.stdout
    assert (project / ".claude/settings.local.json").read_bytes() == before


def test_dry_run_prints_the_change_and_writes_nothing(env, project):
    link(env, project, GATE)
    r = run(env, "apply", GATE, "--project", str(project), "--dry-run")
    assert r.returncode == 0, r.stderr
    assert re.search(r"^\+.*sandbox_ce_gate\.py", r.stdout, re.MULTILINE), r.stdout
    assert "dry run: nothing written" in r.stdout
    assert not (project / ".claude/settings.local.json").exists()


def test_apply_refuses_a_skill_that_is_not_linked(env, project):
    r = run(env, "apply", GATE, "--project", str(project))
    assert r.returncode == 1 and "link.sh link" in r.stderr
    assert not (project / ".claude/settings.local.json").exists()


@pytest.mark.parametrize("shape", ["{ not json", '{"hooks": []}', '{"hooks": {"PreToolUse": {}}}',
                                   '{"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": {}}]}}', "[]"])
def test_a_wrong_shaped_file_is_left_byte_identical(env, project, shape):
    link(env, project, GATE)
    target = project / ".claude/settings.local.json"
    target.write_text(shape)
    r = run(env, "apply", GATE, "--project", str(project))
    assert r.returncode == 1 and "leaving the file untouched" in r.stderr
    assert target.read_text() == shape
    assert not list(target.parent.glob(".settings.*"))


def test_the_registered_command_runs_from_a_path_with_spaces(env, project):
    link(env, project, GATE)
    assert run(env, "apply", GATE, "--project", str(project)).returncode == 0
    (cmd,) = gate_commands(settings(project))
    r = subprocess.run(cmd, shell=True, input='{"tool_name":"Bash","tool_input":{"command":"true"}}',
                       capture_output=True, text=True, env=env, check=False)
    assert r.returncode == 0 and r.stdout == "" and r.stderr == "", (cmd, r)


def test_a_missing_gate_refuses_only_agent_sandbox_commands(env, project, tmp_path):
    link(env, project, GATE)
    assert run(env, "apply", GATE, "--project", str(project)).returncode == 0
    (cmd,) = gate_commands(settings(project))
    cmd = cmd.replace(shlex.quote(str(GATE_FILE)), shlex.quote(str(tmp_path / "gone" / "sandbox_ce_gate.py")))

    def hook(command: str) -> subprocess.CompletedProcess[str]:
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
        return subprocess.run(["bash", "-c", cmd], input=payload, capture_output=True, text=True, env=env, check=False)

    r = hook("ls -la")
    assert r.returncode == 0 and r.stderr == "", r
    for c in ("agent-sandbox run . --prompt-file p.md", "git merge " + "agent-sandbox/abc123"):
        r = hook(c)
        assert r.returncode == 2 and "CE gate missing" in r.stderr and "project-settings.py remove" in r.stderr, (c, r)


def test_a_moved_gate_path_is_updated_in_place(env, project):
    link(env, project, GATE)
    target = project / ".claude/settings.local.json"
    stale = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
        {"type": "command", "command": f"python3 /old/place/.claude/skills/{GATE}/hooks/sandbox_ce_gate.py"}]}]}}
    target.write_text(json.dumps(stale))
    assert run(env, "apply", GATE, "--project", str(project)).returncode == 0
    cmds = gate_commands(settings(project))
    assert len(cmds) == 1 and "/old/place/" not in cmds[0]


def test_remove_takes_back_exactly_what_apply_added(env, project):
    link(env, project, GATE, SUP)
    target = project / ".claude/settings.local.json"
    target.write_text(json.dumps(OWNER, indent=2))
    assert run(env, "apply", GATE, SUP, "--project", str(project)).returncode == 0
    r = run(env, "remove", GATE, SUP, "--project", str(project))
    assert r.returncode == 0, r.stderr
    s = settings(project)
    assert gate_commands(s) == []
    assert s["permissions"]["allow"] == ["Bash(ls:*)"]
    assert s["autoMode"]["environment"] == []
    assert s["hooks"]["PreToolUse"] == OWNER["hooks"]["PreToolUse"]
    assert s["hooks"]["Stop"] == OWNER["hooks"]["Stop"]


def test_the_settings_file_is_ignored_and_the_tree_stays_clean(env, project):
    link(env, project, GATE, SUP)
    assert run(env, "apply", GATE, SUP, "--project", str(project)).returncode == 0
    st = subprocess.run(["git", "-C", str(project), "status", "--porcelain"], capture_output=True, text=True,
                        env=env, check=True)
    assert st.stdout == ""


def test_a_tracked_settings_file_is_refused_and_not_written(env, project):
    link(env, project, GATE)
    target = project / ".claude/settings.local.json"
    target.write_text("{}\n")
    subprocess.run(["git", "-C", str(project), "add", "-f", ".claude/settings.local.json"], check=True, env=env)
    exclude_before = (project / ".git/info/exclude").read_bytes()
    r = run(env, "apply", GATE, "--project", str(project))
    assert r.returncode == 1 and "does not ignore" in r.stderr
    assert target.read_text() == "{}\n"
    assert (project / ".git/info/exclude").read_bytes() == exclude_before


def test_apply_refuses_a_link_to_another_copy_of_the_skill(env, project, tmp_path):
    other = tmp_path / "elsewhere" / GATE
    other.mkdir(parents=True)
    (project / ".claude/skills").mkdir(parents=True)
    (project / ".claude/skills" / GATE).symlink_to(other)
    r = run(env, "apply", GATE, "--project", str(project))
    assert r.returncode == 1 and "is not a link to" in r.stderr
    assert not (project / ".claude/settings.local.json").exists()


def test_a_branch_that_replaces_the_link_does_not_change_what_the_hook_runs(env, project):
    link(env, project, GATE)
    assert run(env, "apply", GATE, "--project", str(project)).returncode == 0
    (cmd,) = gate_commands(settings(project))
    assert str(project) not in cmd and str(GATE_FILE) in cmd


def test_remove_keeps_a_rule_the_owner_had_before_apply(env, project):
    link(env, project, SUP)
    target = project / ".claude/settings.local.json"
    target.write_text(json.dumps({"permissions": {"allow": ["Bash(agent-sandbox status:*)", "Bash(ls:*)"]}}))
    r = run(env, "apply", SUP, "--project", str(project))
    assert r.returncode == 0 and "was already there" in r.stdout
    assert run(env, "apply", SUP, "--project", str(project)).returncode == 0
    r = run(env, "remove", SUP, "--project", str(project))
    assert r.returncode == 0 and "kept permissions.allow Bash(agent-sandbox status:*)" in r.stdout
    assert settings(project)["permissions"]["allow"] == ["Bash(agent-sandbox status:*)", "Bash(ls:*)"]
    st = subprocess.run(["git", "-C", str(project), "status", "--porcelain"], capture_output=True, text=True,
                        env=env, check=True)
    assert st.stdout == ""


def test_the_supervisor_rules_point_at_this_checkout_not_the_link(env, project):
    link(env, project, SUP)
    assert run(env, "apply", SUP, "--project", str(project)).returncode == 0
    s = settings(project)
    assert f"Bash({REPO}/skills/{SUP}/run-milestones.sh:*)" in s["permissions"]["allow"]
    (line,) = s["autoMode"]["environment"]
    assert f"{REPO}/skills/{SUP}/run-milestones.sh" in line
    assert "{{" not in json.dumps(s)


def test_no_fragment_grants_an_exec_capable_rule():
    bad = [
        (r"^Bash\(systemd-run", "systemd-run runs any command as a unit"),
        (r"^Bash\(systemctl --user:\*\)$", "bare systemctl --user can start and edit units"),
        (r"^Bash\(agent-sandbox:\*\)$", "bare agent-sandbox includes rm, clean, build and config set"),
        (r"^(Edit|Write)\(.*skills/", "a skill folder is code an allowed rule runs"),
        (r"^(Edit|Write)\(.*\.milestones/(\*\*\)$|\*\*/\*|config|standing-rules|approvals|acceptance)",
         ".milestones/config is shell the driver sources; approvals and acceptance are sealed"),
        (r"^Write\(", "Claude Code matches file writes against Edit rules only"),
    ]
    # run and enter take --mount, --direct and a command. The owner allowed them in the milestone fragment only
    # ("opt-in projects only"), so a linked project keeps the no-prompt launch flow; no other fragment gets them.
    launch = (r"^Bash\(agent-sandbox (run|enter)\b", "run and enter take --mount, --direct and a command")
    hits = []
    for frag in sorted(REPO.glob("skills/*/project-settings.json")):
        checks = bad if frag.parent.name == SUP else [*bad, launch]
        for rule in json.loads(frag.read_text()).get("permissions", {}).get("allow", []):
            hits += [f"{frag.parent.name}: {rule}: {why}" for pat, why in checks if re.search(pat, rule)]
    assert hits == []


OPT_IN_RULES = ["Bash(agent-sandbox run:*)", "Bash(agent-sandbox enter:*)", "Edit(**/.milestones/mutations/**)"]


def test_the_launch_and_mutation_rules_reach_a_linked_project_and_nothing_global(env, project, tmp_path):
    home = Path(env["HOME"])
    before = sorted(p.relative_to(home) for p in home.rglob("*"))
    other = tmp_path / "not opted in"
    other.mkdir()
    subprocess.run(["git", "init", "-q", str(other)], check=True, env=env)
    link(env, project, SUP)
    r = run(env, "apply", SUP, "--project", str(project))
    assert r.returncode == 0, r.stderr
    allow = settings(project)["permissions"]["allow"]
    assert [rule for rule in OPT_IN_RULES if rule not in allow] == []
    (line,) = settings(project)["autoMode"]["environment"]
    assert "memlog, run and enter commands" in line
    # Nothing outside the opted-in project: no user settings, no other project's settings.
    assert sorted(p.relative_to(home) for p in home.rglob("*")) == before
    assert not (other / ".claude").exists()
    r = run(env, "apply", SUP, "--project", str(other))
    assert r.returncode == 1 and not (other / ".claude/settings.local.json").exists()
    assert run(env, "remove", SUP, "--project", str(project)).returncode == 0
    assert [rule for rule in OPT_IN_RULES if rule in settings(project).get("permissions", {}).get("allow", [])] == []


def test_unlink_refuses_while_the_settings_still_name_the_skill(env, project):
    link(env, project, GATE)
    assert run(env, "apply", GATE, "--project", str(project)).returncode == 0
    r = subprocess.run(["bash", str(LINK), "unlink", GATE, "--project", str(project)],
                       capture_output=True, text=True, env=env, check=False)
    assert r.returncode == 1 and "project-settings.py remove" in r.stderr
    assert (project / ".claude/skills" / GATE).is_symlink()
    assert run(env, "remove", GATE, "--project", str(project)).returncode == 0
    r = subprocess.run(["bash", str(LINK), "unlink", GATE, "--project", str(project)],
                       capture_output=True, text=True, env=env, check=False)
    assert r.returncode == 0, r.stderr
    assert not (project / ".claude/skills" / GATE).exists()


def test_bad_usage_exits_2(env, project):
    assert run(env, "apply").returncode == 2
    assert run(env, "frobnicate", GATE).returncode == 2
    assert run(env, "show", GATE, "--dry-run").returncode == 2
    assert run(env, "apply", "no-such-skill", "--project", str(project)).returncode == 1
