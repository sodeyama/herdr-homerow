"""本物の Herdr を2つ起動し、SSH の接続先だけをテスト用の端末に置き換える。"""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time
import unicodedata
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from sandbox import CONFIG, Sandbox

BINARY = os.environ.get("HERDR_BIN")
REMOTE = os.environ.get("HERDR_REMOTE_BIN", BINARY)
REACH = os.environ.get("HERDR_REACH_DIR")
PROFILE = "0123456789abcdef0123456789abcdef"
LOCAL_CONFIG = CONFIG + """
[experimental]
switch_ascii_input_source_in_prefix = false
[keys]
prefix = "ctrl+b"
previous_agent = "prefix+up"
next_agent = "prefix+down"
[ui.sidebar.agents]
rows = [["state_icon", "machine", "workspace"], ["agent"]]
"""
REACH_KEYS = "".join(f"""
[[keys.command]]
key = "prefix+{key}"
type = "plugin_action"
command = "sodeyama.reach.{action}"
""" for key, action in ((",", "say"), ("0", "delegate"), ("m", "compact"), (".", "open")))


def connect(local, remote):
    folder = local.root / "state/herdr/client"
    folder.mkdir(parents=True, exist_ok=True)
    profile = dict(id=PROFILE, label="SimRemote", target="test.invalid", session="homerow-test", enabled=True)
    (folder / "endpoints.json").write_text(json.dumps({"version": 1, "ssh": [profile]}))
    # SSH の引数を評価せず、テスト専用のバイナリとセッションだけを許可する。
    ssh = local.root / "ssh"
    ssh.write_text("#!/bin/sh\n" + f"binary={shlex.quote(REMOTE)}\nroot={shlex.quote(str(remote.root))}\n" + r"""
for arg do last=$arg; done
case "$*" in *test.invalid*) ;; *) exit 2;; esac
export HOME="$root" XDG_CONFIG_HOME="$root" XDG_STATE_HOME="$root/state" HERDR_CONFIG_PATH="$root/herdr/config.toml"
unset HERDR_SOCKET_PATH HERDR_CLIENT_SOCKET_PATH HERDR_ENV HERDR_SESSION
if [ "$last" = "command -v herdr" ]; then echo "$binary"; exit 0; fi
case "$last" in *'herdr-remote-output-ready:1'*) script=$last ;; *) script=$(cat) ;; esac
printf '\n%s\n' 'herdr-remote-output-ready:1'
case "$script" in
    *'uname -s'*) uname -s; uname -m ;;
    *'version='*|*'command -v herdr'*) echo "$binary" ;;
    *'status client --json'*) exec "$binary" status client --json ;;
    *'remote-api-bridge'*) exec "$binary" --session homerow-test remote-api-bridge ;;
    *'remote-client-bridge'*) exec "$binary" --session homerow-test remote-client-bridge ;;
    *) exit 2 ;;
esac
""")
    ssh.chmod(0o700)
    # ブラウザーは起動せず、選んだ URL と起動先だけを確認する。
    for name in ("open", "xdg-open"):
        opener = local.root / name
        opener.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\" >> \"$HOME/opened\"\n")
        opener.chmod(0o700)
    local.env["PATH"] = str(local.root) + os.pathsep + local.env["PATH"]
    return folder / "endpoint-selection.json"


@unittest.skipUnless(BINARY, "HERDR_BIN に修正版の実行ファイルを指定してください")
class Machines(unittest.TestCase):
    def setUp(self):
        self.remote = Sandbox(REMOTE)
        self.addCleanup(self.remote.close)
        self.local = Sandbox(BINARY, LOCAL_CONFIG + REACH_KEYS, rows=140)
        self.addCleanup(self.local.close)
        self.selection = connect(self.local, self.remote)
        self.remote.start()
        workspace, self.v = self.remote.workspace("Remote", "codex")
        self.b = self.remote.call("pane", "split", self.v, "--direction", "right", "--no-focus")["pane"]["pane_id"]
        self.remote.agent(self.b, "codex")
        self.logs = self.remote.call("tab", "create", "--workspace", workspace, "--label", "logs",
                                     "--no-focus")["root_pane"]["pane_id"]
        for i, pane in enumerate([self.v, self.b], 1):
            self.remote.run("pane", "send-text", pane, f"echo REMOTE-$(({i}+10))")
            self.remote.run("pane", "send-keys", pane, "enter")
        self.remote.run("agent", "focus", self.b)
        if stock := os.environ.get("HERDR_SERVER_BIN"):
            # 公式サーバーを変更せずに新クライアントだけを接続する構成も試す。
            process = subprocess.Popen([stock, *self.local.command[1:], "server"], env=self.local.env,
                                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
            self.addCleanup(self.stop_server, process)
            for _ in range(80):
                if self.local.run("pane", "list", check=False).returncode == 0:
                    break
                time.sleep(0.05)
            else:
                self.fail("公式サーバーが起動しませんでした")
            self.assertIsNone(process.poll())
        self.local.start()
        self.local.link_plugin()
        config = self.local.root / "herdr/plugins/config/sodeyama.homerow/config.toml"
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text('ime = true\nmove = "hjkl"\n')
        panes = [self.local.workspace(f"L{i}", "codex")[1] for i in range(1, 17)]
        self.first, self.x = panes[0], panes[-1]
        self.assertIn(self.v, panes)
        self.local.action("setup")
        self.local.run("agent", "focus", self.x)
        self.check_screen("[v]", "[b]")

    def check_screen(self, *labels):
        def matches():
            screen = self.local.screen()
            return all(label in screen for label in labels)

        self.assertTrue(self.local.wait(matches), f"画面にそろわない表示 {labels}")

    def stop_server(self, process):
        if self.local.pid:
            self.local.stop()
        elif process.poll() is None:
            self.local.run("server", "stop", check=False)
        process.wait(timeout=10)

    def send(self, keys):
        if sys.platform != "darwin":
            keys = unicodedata.normalize("NFKC", keys)
        os.write(self.local.terminal, keys.encode())
        self.local.pump(0.15)

    def check_focus(self, endpoint, pane):
        def reached():
            current = json.loads(self.selection.read_text()) if self.selection.exists() else {}
            selected = self.remote if current.get("selected_profile") == PROFILE else self.local
            return selected is endpoint and selected.focused()["pane_id"] == pane

        self.assertTrue(self.local.wait(reached), f"移動失敗 {endpoint is self.remote=} {pane=}")

    def test_remote_help(self):
        self.send("\x02v")
        self.check_focus(self.remote, self.v)
        for key in ("/", "／", "・"):
            self.send("\x02" + key)
            self.check_screen("agents, in sidebar order", "tabs of this workspace", "this overview")
            self.send("ｊｋ\x1b")
            self.check_screen("REMOTE-11")
            self.check_focus(self.remote, self.v)

    def test_remote_links(self):
        self.send("\x02v")
        self.check_focus(self.remote, self.v)
        url = "https://example.invalid/a?x=1"
        for pane, value in ((self.b, "https://other.invalid"), (self.v, url)):
            self.remote.run("pane", "send-text", pane, f"echo '{value}'")
            self.remote.run("pane", "send-keys", pane, "enter")
        self.check_screen(url, "https://other.invalid")
        opened = self.local.root / "opened"
        for key in (".", "．", "。"):
            self.send("\x02" + key)
            self.check_screen("Open which link or file?", "[a] " + url)
            self.assertNotIn("other.invalid", self.local.screen())
            self.send("\x1b")
            self.check_screen("REMOTE-11")
            self.assertFalse(opened.exists())
        self.send("\x02。ａ")
        self.assertTrue(self.local.wait(opened.exists))
        self.assertEqual(opened.read_text().splitlines(), [url])
        self.assertFalse((self.remote.root / "opened").exists())
        self.check_focus(self.remote, self.v)

    @unittest.skipUnless(REACH, "HERDR_REACH_DIR に herdr-reach を指定してください")
    def test_local_reach(self):
        self.local.run("plugin", "link", str(Path(REACH).resolve()))
        self.local.run("pane", "send-text", self.x, "echo https://local.invalid/page")
        self.local.run("pane", "send-keys", self.x, "enter")
        self.check_screen("https://local.invalid/page")
        for key, label in ((",", "This session"), ("、", "This session"),
                           (".", "Open which link or file?"), ("。", "Open which link or file?")):
            self.send("\x02" + key)
            self.check_screen(label)
            self.send("\x1b")
            self.check_screen("https://local.invalid/page")
            self.check_focus(self.local, self.x)
        self.assertFalse((self.local.root / "opened").exists())

    def link_remote(self):
        from prepare_remote import prepare

        package = self.remote.root / "plugin-package"
        prepare(Path(REACH), package)
        self.remote.run("plugin", "link", str(package))

    @unittest.skipUnless(REACH, "HERDR_REACH_DIR に herdr-reach を指定してください")
    def test_remote_files(self):
        self.link_remote()
        self.send("\x02v")
        self.check_focus(self.remote, self.v)
        (self.remote.root / "Remote" / "sample.md").write_text("REMOTE-TEXT\n")
        self.remote.run("pane", "send-text", self.v, "echo sample.md")
        self.remote.run("pane", "send-keys", self.v, "enter")
        self.check_screen("sample.md")
        self.send("\x02.")
        self.check_screen("Remote files", "[a] sample.md")
        self.send("ａ")
        self.check_screen("REMOTE-TEXT")
        self.send("\x1b")
        self.check_screen("REMOTE-11")
        self.assertFalse((self.local.root / "opened").exists())
        self.remote.run("pane", "send-text", self.v, "echo https://also.invalid")
        self.remote.run("pane", "send-keys", self.v, "enter")
        self.check_screen("https://also.invalid")
        self.send("\x02．\t")
        self.check_screen("Remote files", "[a] sample.md")
        self.send("\x1b")
        self.check_focus(self.remote, self.v)

    @unittest.skipUnless(REACH, "HERDR_REACH_DIR に herdr-reach を指定してください")
    def test_remote_reach(self):
        self.link_remote()
        config = self.remote.root / "herdr/plugins/config/sodeyama.homerow.remote/config.toml"
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text('[[delegate.agents]]\nname = "Test"\ncommand = "false"\n')
        self.remote.agent(self.b, "claude")
        self.send("\x02v")
        self.check_focus(self.remote, self.v)
        for keys, labels in ((",，、", ("This session", "Agents ·", "[b] Remote")),
                             ("mｍ", ("Compact", "mark · esc cancel")),
                             ("0０", ("New agent for Remote", "Test"))):
            for key in keys:
                with self.subTest(key=key):
                    self.send("\x02" + key)
                    self.check_screen(*labels)
                    self.send("\x1b")
                    self.check_screen("REMOTE-11")
                    self.check_focus(self.remote, self.v)
                    self.assertEqual(self.local.focused()["pane_id"], self.x)
        self.send("\x02、")
        self.check_screen("[b] Remote")
        self.send("ｂ")
        self.check_focus(self.remote, self.b)
        self.assertEqual(self.local.focused()["pane_id"], self.x)

    def test_machines(self):
        for key, endpoint, pane in (("ｖ", self.remote, self.v), ("b", self.remote, self.b),
                                    ("ｘ", self.local, self.x), ("v", self.remote, self.v),
                                    ("ｂ", self.remote, self.b), ("x", self.local, self.x)):
            self.send("\x02" + key)
            self.check_focus(endpoint, pane)

        for keys in ("jj", "ｊｊ", "jｊ"):
            self.send("\x02" + keys)
            self.check_screen("▶[b]", "REMOTE-12")
            self.check_focus(self.local, self.x)
            self.send("ｑ")
            self.check_focus(self.local, self.x)

        self.send("\x02ｊj\r")
        self.check_focus(self.remote, self.b)
        self.send("\x02ｗ")
        self.check_focus(self.remote, self.logs)
        self.send("\x02ｈ")
        self.check_screen("▶[b]", "REMOTE-12")
        self.send("\x1b")
        self.check_focus(self.remote, self.b)
        self.send("\x02ｊ\r")
        self.check_focus(self.local, self.first)
        self.send("\x02k\x1b")
        self.check_focus(self.remote, self.b)
        self.send("\x02１")
        self.check_focus(self.local, self.first)

        self.remote.agent(self.v, "codex", "blocked")
        self.local.agent(self.x, "codex", "working")
        self.local.pump(0.4)
        self.local.agent(self.x, "codex", "idle")
        self.local.pump(0.4)
        self.send("\x02　")
        self.check_focus(self.remote, self.v)
        self.send("\x02 ")
        self.check_focus(self.local, self.x)


if __name__ == "__main__":
    unittest.main()
