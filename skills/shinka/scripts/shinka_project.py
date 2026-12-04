"""Load a booth's Shinka project facts: the ```toml block in <booth>/.shinka/PROJECT.md.

Found from $SHINKA_PROJECT (a path to the file) or by walking up from a start folder. Paths in the block are
relative to the booth, the folder that holds `.shinka/`.
"""
import glob
import os
import re
import tomllib

TEMPLATE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "PROJECT.template.md")
RECORD_SUFFIX = ".sha.json"   # RULE.sha.json beside a logged rule; hooks/guard.py keeps its own copy (tested)
SHORT_SHA = 7   # a git sha is matched by its short form; one shorter than this is matched as written
BLOCK = re.compile(r"^```toml[^\n]*\n(.*?)^```", re.S | re.M)


class ProjectError(Exception):
    pass


def parse(text):
    m = BLOCK.search(text)
    if not m:
        raise ProjectError("PROJECT.md has no ```toml block")
    try:
        return tomllib.loads(m.group(1))
    except tomllib.TOMLDecodeError as e:
        raise ProjectError(f"PROJECT.md's toml block does not parse: {e}") from e


def find(start, env=None):
    env = os.environ if env is None else env
    if env.get("SHINKA_PROJECT"):
        return os.path.abspath(env["SHINKA_PROJECT"])
    d = os.path.abspath(start or os.getcwd())
    while True:
        p = os.path.join(d, ".shinka", "PROJECT.md")
        if os.path.isfile(p):
            return p
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


class Project:
    def __init__(self, file):
        self.file = file
        self.booth = os.path.dirname(os.path.dirname(file))
        with open(file, encoding="utf-8") as f:
            self.cfg = parse(f.read())

    def get(self, section, key, default=None):
        return self.cfg.get(section, {}).get(key, default)

    def path(self, rel):
        return rel if os.path.isabs(rel) else os.path.normpath(os.path.join(self.booth, rel))

    def receipt(self, name):
        return os.path.join(self.booth, ".shinka", name)

    def expand(self, patterns):
        """Existing files matching booth-relative globs, sorted."""
        out = set()
        for pat in patterns:
            for p in glob.glob(self.path(pat), recursive=True):
                if os.path.isfile(p):
                    out.add(p)
        return sorted(out)


def load(start=None, env=None):
    file = find(start, env)
    if not file or not os.path.isfile(file):
        raise ProjectError(f"no .shinka/PROJECT.md above {start or os.getcwd()} and SHINKA_PROJECT is unset; "
                           f"create one from {TEMPLATE}")
    return Project(file)
