"""Record the README demo: real Herdr and real homerow in the test sandbox, with mock agents.

  HERDR_BIN=/path/to/herdr python3 record.py demo.json
"""

import codecs
import json
import os
from pathlib import Path
import shutil
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from sandbox import Sandbox

COLUMNS, ROWS = 109, 32
CONFIG = """\
onboarding = false
[terminal]
default_shell = "/bin/sh"
shell_mode = "non_login"
[theme]
name = "tokyo-night"
[ui]
sidebar_width = 30
prompt_new_tab_name = false
[ui.toast]
delivery = "off"
[ui.sidebar.agents]
rows = [["state_icon", "workspace", "agent"]]
[update]
version_check = false
manifest_check = false
"""
SPACES = [
    ("storefront", "claude", "idle", "Fix checkout rounding"),
    ("orders-api", "codex", "working", "Add idempotency keys"),
    ("billing", "claude", "blocked", "Migrate invoices table"),
    ("mobile", "gemini", "idle", "Offline cart sync"),
    ("infra", "codex", "working", "Shrink the base image"),
    ("docs", "claude", "idle", "Rewrite quick start"),
    ("auth", "claude", "working", "Rotate signing keys"),
    ("emails", "opencode", "idle", "Dark mode templates"),
    ("analytics", "claude", "working", "Backfill sessions"),
    ("admin", "codex", "idle", "Bulk refund screen"),
    ("ranker", "claude", "blocked", "Compare two models"),
    ("release", "claude", "idle", "Draft the changelog"),
]
STATUS = {"idle": "done, waiting for you", "working": "running the tests", "blocked": "needs your approval"}
SCREEN = r"""printf '\033]2;{title}\007\033[H\033[2J\n  \033[1;35m●\033[0m \033[1m{agent}\033[0m  \033[2min {space}\033[0m\n\n  \033[1m{title}\033[0m\n\n  \033[32m✓\033[0m read the code\n  \033[32m✓\033[0m wrote a failing test\n  \033[33m◐\033[0m {status}\n'
exec cat >/dev/null
"""
KEYS = [
    ("a", "agent 10, admin"),
    ("3", "agent 3, billing"),
    ("d", "agent 12, release"),
    ("1", "agent 1, storefront"),
    ("w", "tab 2, web"),
    ("r", "tab 4, logs"),
    ("q", "tab 1"),
]


def main(output):
    herdr = Sandbox(os.environ.get("HERDR_BIN") or shutil.which("herdr"), CONFIG, COLUMNS - 1, ROWS)
    try:
        herdr.start()
        herdr.link_plugin()
        started = herdr.call("workspace", "list")["workspaces"][0]["workspace_id"]
        workspaces = []
        for space, agent, state, title in SPACES:
            workspace, pane = herdr.workspace(space)
            script = herdr.root / f"{space}.sh"
            script.write_text(SCREEN.format(title=title, agent=agent, space=space, status=STATUS[state]))
            herdr.run("pane", "run", pane, f"exec sh {script}")
            herdr.agent(pane, agent, state)
            workspaces.append(workspace)
        for name in ("web", "e2e"):
            (herdr.root / name).mkdir()
            herdr.run("tab", "create", "--workspace", workspaces[0], "--cwd", str(herdr.root / name), "--no-focus")
        herdr.run("tab", "create", "--workspace", workspaces[0], "--label", "logs", "--no-focus")
        herdr.run("workspace", "focus", workspaces[0])
        herdr.run("workspace", "close", started)
        settings = herdr.root / "herdr" / "plugins" / "config" / "sodeyama.homerow" / "config.toml"
        settings.write_text('label_color = "#e0af68"\n')
        herdr.pump(1)

        frames, clock = [], 0.0
        decode = codecs.getincrementaldecoder("utf-8")("replace").decode

        def capture(seconds, caption=None):
            nonlocal clock
            begin = time.monotonic()
            while time.monotonic() - begin < seconds:
                chunk = herdr.pump(0.03)
                if chunk or caption:
                    frames.append([clock + time.monotonic() - begin, decode(chunk), caption])
                    caption = None
            clock += seconds

        first = herdr.redraw()
        frames.append([0.0, first, "before"])
        capture(1.8)
        herdr.action("setup")
        capture(2.8, "setup")
        for key, target in KEYS:
            frames.append([clock, "", f"key {key} {target}"])
            herdr.press(key)
            capture(1.5)
        capture(0.8, "end")
        Path(output).write_text(json.dumps({"columns": COLUMNS, "rows": ROWS, "length": clock, "frames": frames}))
    finally:
        herdr.close()


if __name__ == "__main__":
    main(sys.argv[1])
