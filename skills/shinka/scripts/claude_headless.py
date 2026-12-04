#!/usr/bin/env python3
"""ShinkaEvolve headless provider, routed through the local Claude Code CLI (/shinka `hide`, `proposer-settings`).

Set SHINKA_HEADLESS_COMMAND to `python3 <this file>`. It implements the protocol of
`shinka/llm/providers/headless.py`:

  <cmd> --check
  <cmd> claude --prompt-file P --work-dir W --allow read-only --usage [--model M] [--reasoning-effort E]

stdout: the assistant's text, then ONE final line of JSON {"usage": {...}}.

Every project fact comes from the booth's .shinka/PROJECT.md ([proposer] section), found from $SHINKA_PROJECT or
by walking up from --work-dir. With no project file it refuses: reads are default-deny.

Enforced here, never left to the prompt:
  - read-only tools (Read, Glob, Grep), allowed only under [proposer] allow_dirs, minus [proposer] deny and,
    with deny_sibling_runs, every other folder in [project] run_root;
  - Opus at most: a request for anything stronger runs on Opus, and a Sonnet or Haiku id runs on that family;
  - --reasoning-effort reaches the CLI as --effort; an unknown effort refuses;
  - max_output_tokens reaches the CLI as CLAUDE_CODE_MAX_OUTPUT_TOKENS (an already-set env value wins);
  - while [proposer] drain_file exists, a new proposal waits (drain), up to drain_max_hours. Shinka kills a call
    after SHINKA_HEADLESS_TIMEOUT seconds (default 1200), so that must exceed the hold; --check warns when not.
It runs on the user's Claude Code login (the subscription), with no settings sources, MCP servers or slash
commands, so a call reads ~3k tokens of context, not ~400k.
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shinka_project  # noqa: E402

ALLOWED_MODELS = {"opus", "sonnet", "haiku", "claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"}
EFFORTS = {"low", "medium", "high", "xhigh", "max"}
SHINKA_TIMEOUT_DEFAULT = 1200   # shinka/llm/constants.py TIMEOUT, overridden by SHINKA_HEADLESS_TIMEOUT
TOOLS = ("Read", "Grep", "Glob")
SYSTEM = "You answer the request in the user message. Use tools only to read files you are pointed at."


def clamp(model):
    """Opus at most. A dated or full Sonnet/Haiku id keeps its family; anything else runs on Opus."""
    if model in ALLOWED_MODELS:
        return model
    name = (model or "").lower()
    for family in ("haiku", "sonnet"):
        if family in name:
            return family
    return "opus"


def rule(tool, path):
    return f"{tool}(/{path})"   # an absolute path becomes //abs/path, the CLI's absolute form


def read_rules(project):
    allow_dirs = [project.path(d) for d in project.get("proposer", "allow_dirs", [])]
    if not allow_dirs:
        raise shinka_project.ProjectError("[proposer] allow_dirs is empty: the proposer would read nothing")
    allow = [rule(t, f"{d.rstrip('/')}/**") for d in allow_dirs for t in TOOLS]
    hide = [project.path(p) for p in project.get("proposer", "deny", [])]
    hide += [project.path(r) for r in project.get("verdict", "rules", [])]   # hidden even if no deny glob matches
    run_root = project.get("project", "run_root")
    run_dir = project.get("project", "run_dir")
    if project.get("proposer", "deny_sibling_runs", False) and run_root and run_dir:
        root, own = project.path(run_root), project.path(run_dir)
        for name in sorted(os.listdir(root)) if os.path.isdir(root) else []:
            p = os.path.join(root, name)
            if os.path.isdir(p) and os.path.abspath(p) != os.path.abspath(own):
                hide.append(f"{p}/**")
    deny = [rule(t, p) for p in hide for t in TOOLS]
    return allow, deny


def drain_seconds(project):
    return float(project.get("proposer", "drain_max_hours", 8)) * 3600


def shinka_timeout():
    try:
        return float(os.environ.get("SHINKA_HEADLESS_TIMEOUT") or SHINKA_TIMEOUT_DEFAULT)
    except ValueError:
        return float(SHINKA_TIMEOUT_DEFAULT)


def timeout_warning(project):
    if not project.get("proposer", "drain_file"):
        return None
    hold, timeout = drain_seconds(project), shinka_timeout()
    if hold < timeout:
        return None
    return (f"SHINKA_HEADLESS_TIMEOUT={timeout:.0f}s is not above the drain hold of {hold:.0f}s: Shinka kills a held "
            f"call at its timeout and counts it as a failed query. Export SHINKA_HEADLESS_TIMEOUT above "
            f"{hold:.0f} plus one call's length, or lower [proposer] drain_max_hours.")


def drain_hold(project):
    rel = project.get("proposer", "drain_file")
    if not rel:
        return
    f = project.path(rel)
    poll = float(os.environ.get("SHINKA_DRAIN_POLL", "30"))
    limit = drain_seconds(project)
    t0 = time.time()
    told = False
    while os.path.exists(f) and time.time() - t0 < limit:
        if not told:
            print(f"drain: {f} exists, holding this proposal", file=sys.stderr)
            warning = timeout_warning(project)
            if warning:
                print(f"drain: {warning}", file=sys.stderr)
            told = True
        time.sleep(poll)
    if os.path.exists(f):
        print(f"drain: held {limit / 3600:.1f} h, proceeding with {f} still present", file=sys.stderr)


def parse_args(argv):
    opts, i = {}, 1
    while i < len(argv):
        if argv[i] == "--usage":
            opts["--usage"] = True
            i += 1
        else:
            opts[argv[i]] = argv[i + 1] if i + 1 < len(argv) else ""
            i += 2
    return opts


def check():
    r = subprocess.run(["claude", "--version"], capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip())
    if r.returncode != 0:
        return r.returncode
    try:
        p = shinka_project.load(start=os.getcwd())
        allow, deny = read_rules(p)
    except shinka_project.ProjectError as e:
        print(f"project: {e}")
        return 0   # Shinka checks the CLI at startup; the project is checked again on every call
    print(f"project={p.file} allow_rules={len(allow)} deny_rules={len(deny)} "
          f"max_output_tokens={p.get('proposer', 'max_output_tokens')} drain_file={p.get('proposer', 'drain_file')}")
    warning = timeout_warning(p)
    if warning:
        print(f"warning: {warning}")
    return 0


def main(argv):
    if argv[:1] == ["--check"]:
        return check()
    if argv[:1] in (["-h"], ["--help"]):
        print(__doc__.strip())
        return 0
    if not argv or argv[0] != "claude":
        print(f"only the 'claude' agent is supported, got {argv[:1]}", file=sys.stderr)
        return 2
    opts = parse_args(argv)
    effort = opts.get("--reasoning-effort") or None
    if effort is not None and effort not in EFFORTS:
        print(f"unknown --reasoning-effort {effort!r}; expected one of {sorted(EFFORTS)}", file=sys.stderr)
        return 2
    work_dir = opts.get("--work-dir") or None
    try:
        project = shinka_project.load(start=work_dir or os.getcwd())
        allow, deny = read_rules(project)
    except shinka_project.ProjectError as e:
        print(f"claude_headless: {e}", file=sys.stderr)
        return 2
    if not opts.get("--prompt-file"):
        print("claude_headless: --prompt-file is required (see --help)", file=sys.stderr)
        return 2
    with open(opts["--prompt-file"], encoding="utf-8") as f:
        prompt = f.read()
    model = clamp(opts.get("--model"))
    drain_hold(project)
    try:   # PROJECT.md may change during a drain: the call runs on the rules as they stand now
        project = shinka_project.load(start=work_dir or os.getcwd())
        allow, deny = read_rules(project)
    except shinka_project.ProjectError as e:
        print(f"claude_headless: {e}", file=sys.stderr)
        return 2

    cmd = ["claude", "-p", "--output-format", "json", "--model", model,
           "--tools", ",".join(TOOLS), "--allowedTools", *allow]
    if deny:   # variadic: with no values the parser would take the next flags as deny entries
        cmd += ["--disallowedTools", *deny]
    cmd += ["--permission-mode", "dontAsk", "--strict-mcp-config",
            "--disable-slash-commands", "--setting-sources", "", "--system-prompt", SYSTEM]
    if effort:
        cmd += ["--effort", effort]
    env = dict(os.environ)
    max_tokens = project.get("proposer", "max_output_tokens")
    if max_tokens and not env.get("CLAUDE_CODE_MAX_OUTPUT_TOKENS"):
        env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] = str(max_tokens)

    r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, env=env, cwd=work_dir)
    if r.returncode != 0:
        sys.stderr.write(r.stderr or r.stdout)
        return r.returncode
    try:
        out = json.loads(r.stdout)
    except json.JSONDecodeError:
        sys.stderr.write("claude -p did not return JSON:\n" + r.stdout[:2000])
        return 3
    text = (out.get("result") or "").strip()
    if not text:
        sys.stderr.write("empty result from claude -p\n" + r.stdout[:2000])
        return 4
    u = out.get("usage") or {}
    usage = {
        "input_tokens": int(u.get("input_tokens") or 0) + int(u.get("cache_read_input_tokens") or 0)
        + int(u.get("cache_creation_input_tokens") or 0),
        "output_tokens": int(u.get("output_tokens") or 0),
        "cost": 0.0,   # subscription: no per-call charge; the CLI's estimate is kept for information only
        "subscription_estimate_usd": out.get("total_cost_usd"),
        "model": model,
        "effort": effort,
    }
    log = project.get("proposer", "token_log")
    if log:
        path = project.path(log)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                "prompt_bytes": len(prompt.encode()), **usage}) + "\n")
    print(text)
    print(json.dumps({"usage": usage}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
