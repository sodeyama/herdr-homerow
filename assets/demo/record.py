"""README 用に、2 つのテスト用 Herdr を複数マシン対応クライアントで操作する。"""

import argparse
import codecs
import json
import os
from pathlib import Path
import shutil
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "client"))
os.environ.setdefault("HERDR_BIN", shutil.which("herdr") or "herdr")
from prepare_remote import prepare
from test_machines import BINARY, PROFILE, REACH_KEYS, REMOTE, Sandbox, connect

COLUMNS, ROWS = 96, 28
CONFIG = """\
onboarding = false
[terminal]
default_shell = "/bin/sh"
shell_mode = "non_login"
[theme]
name = "tokyo-night"
[ui]
sidebar_width = 32
prompt_new_tab_name = false
[ui.toast]
delivery = "off"
[ui.sidebar.agents]
rows = [["state_icon", "machine", "workspace"]]
[update]
version_check = false
manifest_check = false
[experimental]
switch_ascii_input_source_in_prefix = false
"""
LOCAL = [
    ("storefront", "claude", "idle", "Fix checkout rounding"),
    ("orders-api", "codex", "working", "Add idempotency keys"),
    ("billing", "claude", "blocked", "Migrate invoices table"),
    ("mobile", "gemini", "idle", "Sync the offline cart"),
    ("infra", "codex", "working", "Shrink the base image"),
    ("docs", "claude", "idle", "Rewrite the quick start"),
]
SERVER = [
    ("search", "codex", "working", "Index the product catalog"),
    ("analytics", "claude", "working", "Backfill sessions"),
    ("emails", "gemini", "idle", "Update dark mode templates"),
    ("release", "codex", "idle", "Prepare the release notes"),
]
STATUS = {"idle": "All checks passed", "working": "Running the tests", "blocked": "Approve the migration?"}
SCREEN = r"""printf '\033]2;{title}\007\033[H\033[2J\n  \033[1;35m●\033[0m \033[1m{agent}\033[0m   \033[36m{machine}\033[0m / {space}\n\n  \033[1m{title}\033[0m\n\n  \033[32m✓\033[0m Read the code\n  \033[32m✓\033[0m Add regression tests\n  {status}\n'
exec cat >/dev/null
"""
LOGS = r"""printf '\033[H\033[2J\n  \033[1;36manalytics / logs\033[0m\n\n  10:24:01   Read events         8,420 rows\n  10:24:02   Backfill sessions   1,706 rows\n  10:24:04   Verify counts       \033[32mPASS\033[0m\n'
exec cat >/dev/null
"""


def populate(host, machine, spaces, reach=False):
    initial = host.call("workspace", "list")["workspaces"][0]["workspace_id"]
    panes = {}
    for space, agent, state, title in spaces:
        workspace, pane = host.workspace(space)
        script = host.root / f"{space}.sh"
        status = {"idle": r"\033[32m✓", "working": r"\033[33m◐", "blocked": r"\033[31m?"}[state]
        content = status + r"\033[0m " + STATUS[state]
        if reach and space == "analytics":
            (host.root / space / "report.md").write_text(
                "# Session backfill\n\nEvents read       8,420\nSessions added    1,706\nRejected rows         0\n\n"
                "All event counts match the source.\n"
            )
            content += r"\n\n  Results saved to report.md"
        script.write_text(SCREEN.format(title=title, agent=agent, space=space, machine=machine, status=content))
        host.run("pane", "run", pane, f"exec sh {script}")
        host.agent(pane, agent, state)
        panes[space] = pane
        if space == "analytics":
            logs = host.call("tab", "create", "--workspace", workspace, "--label", "logs", "--no-focus")
            panes["logs"] = logs["root_pane"]["pane_id"]
            (host.root / "logs.sh").write_text(LOGS)
            host.run("pane", "run", panes["logs"], f"exec sh {host.root}/logs.sh")
    host.run("agent", "focus", panes[spaces[0][0]])
    host.run("workspace", "close", initial)
    return panes


def main(output, reach):
    local = Sandbox(BINARY, CONFIG + (REACH_KEYS if reach else ""), COLUMNS - 1, ROWS)
    remote = Sandbox(REMOTE, CONFIG, COLUMNS, ROWS)
    try:
        selection = connect(local, remote)
        remote.start()
        other = populate(remote, "SimRemote", SERVER, reach)
        if reach:
            package = remote.root / "plugin-package"
            prepare(reach, package)
            remote.run("plugin", "link", str(package))
        local.start()
        home = populate(local, "Local", LOCAL)
        local.link_plugin()
        settings = local.root / "herdr/plugins/config/sodeyama.homerow/config.toml"
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_text('label_color = "#e0af68"\nmove = "hjkl"\nime = true\n')
        local.action("setup")
        local.pump(1)
        first = local.redraw()
        if "[a]" not in first or "SimRemote" not in first:
            raise RuntimeError("複数マシン対応の Herdr 0.9.5 を HERDR_BIN に指定してください")
        intro = "Reach on SimRemote" if reach else "10 agents across two machines"
        frames = [[0, first, ["", intro]]]
        clock = 0.0
        decode = codecs.getincrementaldecoder("utf-8")("replace").decode

        def capture(seconds):
            nonlocal clock
            begin = time.monotonic()
            while time.monotonic() - begin < seconds:
                chunk = local.pump(0.03)
                if chunk:
                    frames.append([clock + time.monotonic() - begin, decode(chunk), None])
            clock += time.monotonic() - begin

        def step(keys, label, title, target, seconds=1.8):
            frames.append([clock, "", [label, title]])
            capture(0.25)
            os.write(local.terminal, keys.encode())
            capture(seconds - 0.25)
            if target is None:
                return
            profile = json.loads(selection.read_text()).get("selected_profile")
            host, panes = (remote, other) if profile == PROFILE else (local, home)
            if target not in panes or host.focused()["pane_id"] != panes[target]:
                raise RuntimeError(f"{label} で {target} を選択できませんでした")

        capture(1.5)
        step("\x02a", "ctrl+b a", "Jump to agent 10 on SimRemote", "release", 2.1)
        if reach:
            step("\x02,", "ctrl+b ,", "List agents on SimRemote", None, 2.5)
            step("8", "8", "Select analytics by its sidebar key", "analytics", 2.0)
            step("\x02.", "ctrl+b .", "Find files in the selected pane", None, 2.3)
            step("a", "a", "Read report.md on SimRemote", None, 2.7)
            step("\x1b", "esc", "Close the preview", "analytics", 1.4)
            step("\x02/", "ctrl+b /", "Check local shortcuts from SimRemote", None, 2.6)
            step("\x1b", "esc", "Return to analytics", "analytics", 1.3)
        else:
            step("\x026", "ctrl+b 6", "Back to local docs", "docs")
            step("\x02j", "ctrl+b j", "Preview search on SimRemote", "docs", 2.1)
            step("j", "j", "Preview analytics without the prefix", "docs")
            step("\r", "enter", "Focus analytics", "analytics")
            step("\x02w", "ctrl+b w", "Switch to the logs tab", "logs", 2.1)
            step("\x02 ", "ctrl+b space", "Answer a question on Local", "billing", 2.2)
            step("\x021", "ctrl+b 1", "Return to storefront", "storefront")
        Path(output).write_text(json.dumps({"columns": COLUMNS, "rows": ROWS, "length": clock, "frames": frames}))
    finally:
        local.close()
        remote.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--reach", type=Path, help="Reach のデモを収録する場合にソースの場所を指定")
    args = parser.parse_args()
    main(args.output, args.reach)
