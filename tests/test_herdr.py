"""End-to-end tests against a real Herdr. Set HERDR_BIN to test a specific binary."""

import os
import shutil
import sys
import unittest

from sandbox import CONFIG, Sandbox

BINARY = os.environ.get("HERDR_BIN") or shutil.which("herdr")


@unittest.skipUnless(BINARY, "herdr is not installed")
class HerdrTest(unittest.TestCase):
    config = CONFIG

    def setUp(self):
        self.herdr = Sandbox(BINARY, self.config)
        self.addCleanup(self.herdr.close)
        self.herdr.start()
        self.herdr.link_plugin()

    def set_up_homerow(self):
        self.herdr.action("setup")
        self.eventually(lambda: "homerow.tab-1" in self.herdr.config.read_text())
        self.herdr.pump(1)

    def eventually(self, condition, message=None):
        self.assertTrue(self.herdr.wait(condition), message)

    def assert_labels(self, workspace, expected):
        self.herdr.wait(lambda: self.herdr.labels(workspace) == expected)
        self.assertEqual(self.herdr.labels(workspace), expected)

    def assert_jump(self, key, field, target):
        self.herdr.press(key)
        self.eventually(lambda: self.herdr.focused()[field] == target, f"prefix+{key} did not reach {target}")

    def test_agents_past_nine_are_one_key_away(self):
        panes = [self.herdr.workspace(f"project-{number}", "claude")[1] for number in range(1, 13)]
        self.set_up_homerow()
        screen = self.herdr.screen()
        for label in ("[1]", "[9]", "[a]", "[s]", "[d]"):
            self.assertIn(label, screen)
        for key, position in (("a", 10), ("d", 12), ("1", 1), ("9", 9), ("s", 11)):
            self.assert_jump(key, "pane_id", panes[position - 1])

    @unittest.skipUnless(sys.platform == "darwin", "macOS IME")
    def test_fullwidth_shortcuts_and_move_without_touching_the_host_ime(self):
        self.herdr.config.write_text(
            self.config + "\n[experimental]\nswitch_ascii_input_source_in_prefix = false\n"
        )
        plugin = self.herdr.root / "herdr/plugins/config/sodeyama.homerow/config.toml"
        plugin.parent.mkdir(parents=True, exist_ok=True)
        plugin.write_text('ime = true\nmove = "hjkl"\n')
        first, second, third = [self.herdr.workspace(name, "claude")[1] for name in ("one", "two", "three")]
        tab = self.herdr.call("tab", "create", "--workspace", first.split(":")[0], "--no-focus")
        self.set_up_homerow()
        self.assert_jump("１", "pane_id", first)
        self.assert_jump("ｗ", "tab_id", tab["tab"]["tab_id"])
        self.assert_jump("q", "pane_id", first)
        self.start_moving("ｊ")
        self.type("ｊ\r")
        self.eventually(lambda: self.herdr.focused()["pane_id"] == third)
        self.assert_jump("２", "pane_id", second)

    def test_labels_move_up_when_an_agent_leaves(self):
        panes = [self.herdr.workspace(f"project-{number}", "claude")[1] for number in range(1, 5)]
        self.set_up_homerow()
        self.herdr.run("pane", "close", panes[1])
        self.herdr.pump(1)
        self.assert_jump("2", "pane_id", panes[2])
        self.herdr.run("pane", "release-agent", panes[2], "--source", "custom:test", "--agent", "claude")
        self.herdr.pump(1)
        self.assert_jump("2", "pane_id", panes[3])

    def test_space_visits_everyone_who_is_waiting(self):
        panes = [self.herdr.workspace(f"project-{number}", "claude")[1] for number in range(1, 6)]
        for pane, states in ((panes[1], ("working", "idle")), (panes[2], ("blocked",)), (panes[4], ("working", "idle"))):
            for state in states:
                self.herdr.agent(pane, state=state)
        self.set_up_homerow()
        for position in (3, 2, 5, 3):  # the question, both finished ones, the question again
            self.assert_jump(" ", "pane_id", panes[position - 1])
        self.herdr.agent(panes[2], state="working")
        self.herdr.press(" ")
        self.herdr.pump(1)
        self.assertEqual(self.herdr.focused()["pane_id"], panes[2])

    def start_moving(self, key):
        self.herdr.press(key)
        self.eventually(lambda: " MOVE " in self.herdr.screen(), "the move popup did not open")

    def type(self, text):
        os.write(self.herdr.terminal, text.encode())
        self.herdr.pump(0.4)

    def text(self, pane):
        return self.herdr.run("pane", "read", pane).stdout

    def test_moving_only_visits_where_you_stop(self):
        panes = [self.herdr.workspace(f"project-{number}", "claude")[1] for number in range(1, 5)]
        self.herdr.run("tab", "create", "--workspace", panes[2].split(":")[0], "--label", "logs", "--no-focus")
        for state in ("working", "idle"):
            self.herdr.agent(panes[1], state=state)
        self.herdr.run("pane", "send-text", panes[2], "echo SCREEN-$((1+2))")
        self.herdr.run("pane", "send-keys", panes[2], "enter")
        self.set_up_homerow()
        self.assert_jump("1", "pane_id", panes[0])

        self.start_moving("j")
        self.assert_sidebar("[1]", "▶[2]", "[3]", "[4]")
        self.type("j")
        self.assert_sidebar("[1]", "[2]", "▶[3]", "[4]")
        self.eventually(lambda: "SCREEN-3" in self.herdr.screen(), "the popup did not show the third agent")
        self.assertLessEqual(self.herdr.screen().count("project-4"), 2)  # spaces and agents: no second list
        self.herdr.agent(panes[3], state="working")  # an event that relabels everything
        self.herdr.pump(0.6)
        self.assert_sidebar("[1]", "[2]", "▶[3]", "[4]")
        self.assertEqual(self.herdr.focused()["pane_id"], panes[0])
        self.type("l\x1b")
        self.eventually(lambda: "logs" in self.tab_label(), "esc did not go to the second tab")
        self.assert_sidebar("[1]", "[2]", "[3]", "[4]")
        statuses = {agent["pane_id"]: agent["agent_status"] for agent in self.herdr.call("agent", "list")["agents"]}
        self.assertEqual(statuses[panes[1]], "done")

        self.start_moving("k")
        self.type("kq")
        self.eventually(lambda: " MOVE " not in self.herdr.screen())
        self.assertIn("logs", self.tab_label())

    def assert_sidebar(self, *expected):
        observed = ()

        def matches():
            nonlocal observed
            values = tuple(agent["tokens"].get("homerow") for agent in self.herdr.call("agent", "list")["agents"])
            # クライアント側のプレビューは他の画面と共有するメタデータを書き換えない。
            if values != expected and any(label.startswith("▶") for label in expected):
                screen = self.herdr.screen()
                values = tuple("▶" + label if label and "▶" + label in screen else label for label in values)
            observed = values
            return observed == expected

        # screen() は端末の大きさを変えるため、判定に使った画面をそのまま検査する。
        self.herdr.wait(matches)
        self.assertEqual(observed, expected)

    def tab_label(self):
        focused = self.herdr.focused()
        tabs = self.herdr.call("tab", "list", "--workspace", focused["workspace_id"])["tabs"]
        return next(tab["label"] for tab in tabs if tab["tab_id"] == focused["tab_id"])

    def test_keys_typed_while_moving_never_reach_an_agent(self):
        panes = [self.herdr.workspace(f"project-{number}", "claude")[1] for number in range(1, 6)]
        self.set_up_homerow()
        self.assert_jump("1", "pane_id", panes[0])
        before = {pane: self.text(pane) for pane in panes}
        for key in ("\x02", "j", "j", "x", "j"):  # faster than the popup opens
            os.write(self.herdr.terminal, key.encode())
            self.herdr.pump(0.04)
        self.eventually(lambda: " MOVE " in self.herdr.screen())
        self.type("\x1b")
        # Herdr drops keys until the popup is there, so a slow machine may get less far than jjj.
        self.eventually(lambda: self.herdr.focused()["pane_id"] in panes[1:4], "esc did not go to another agent")
        self.assertEqual({pane: self.text(pane) for pane in panes}, before)

    def test_slash_shows_the_keys(self):
        self.set_up_homerow()
        self.herdr.press("/")
        self.eventually(lambda: "next agent waiting for you" in self.herdr.screen())
        os.write(self.herdr.terminal, b"j")  # scrolls
        self.herdr.pump(0.5)
        self.assertIn("next agent waiting for you", self.herdr.screen())
        os.write(self.herdr.terminal, b"\x1b")
        self.eventually(lambda: "next agent waiting for you" not in self.herdr.screen())

    def test_tabs_follow_their_position_and_keep_their_names(self):
        workspace, pane = self.herdr.workspace("api", "claude")
        self.set_up_homerow()
        self.assert_labels(workspace, ["q api"])
        tabs = [self.herdr.focused()["tab_id"]]
        for name in ("web", "docs"):
            (self.herdr.root / name).mkdir()
            tabs.append(
                self.herdr.call(
                    "tab", "create", "--workspace", workspace, "--cwd", str(self.herdr.root / name), "--no-focus"
                )["tab"]["tab_id"]
            )
        self.assert_labels(workspace, ["q api", "w web", "e docs"])
        self.assertIn(" w web ", self.jump_and_draw(pane))

        self.herdr.run("tab", "rename", tabs[2], "e release notes")
        self.assert_labels(workspace, ["q api", "w web", "e release notes"])
        self.herdr.run("tab", "rename", tabs[2], "notes")
        self.assert_labels(workspace, ["q api", "w web", "e notes"])
        self.assert_jump("e", "tab_id", tabs[2])

        self.herdr.run("tab", "close", tabs[1])
        self.assert_labels(workspace, ["q api", "w notes"])
        self.assert_jump("q", "pane_id", pane)
        self.assert_jump("w", "tab_id", tabs[2])

    def jump_and_draw(self, pane):
        self.assert_jump("1", "pane_id", pane)
        return self.herdr.screen()

    def test_restart_keeps_names_and_keys(self):
        workspace, pane = self.herdr.workspace("api")
        self.set_up_homerow()
        tab = self.herdr.call("tab", "create", "--workspace", workspace, "--label", "logs", "--no-focus")["tab"]
        self.assert_labels(workspace, ["q api", "w logs"])
        self.herdr.stop()
        self.herdr.start()
        self.assert_labels(workspace, ["q api", "w logs"])
        self.herdr.run("tab", "focus", tab["tab_id"])
        self.herdr.pump(0.5)
        self.assert_jump("q", "pane_id", pane)

    def test_uninstall_leaves_no_trace(self):
        workspace, _ = self.herdr.workspace("api", "claude")
        tab = self.herdr.call("tab", "create", "--workspace", workspace, "--label", "logs", "--no-focus")["tab"]
        before = self.herdr.config.read_text()
        self.set_up_homerow()
        self.assert_labels(workspace, ["q api", "w logs"])
        self.herdr.action("uninstall")
        self.assert_labels(workspace, ["1", "logs"])
        self.eventually(lambda: self.herdr.config.read_text() == before)
        self.assertEqual(list(self.herdr.root.glob("state/**/homerow.py")), [])
        self.herdr.run("tab", "rename", tab["tab_id"], "build")
        self.herdr.pump(1)
        self.assert_labels(workspace, ["1", "build"])
        self.assertNotIn("[1]", self.herdr.screen())

    def test_config_stays_valid(self):
        self.set_up_homerow()
        self.assertIn("config: ok", self.herdr.run("config", "check").stdout)


class CustomisedHerdrTest(HerdrTest):
    """The same behaviour on top of a config that already has keys and sidebar rows."""

    config = CONFIG.replace("[ui]\n", '[ui]\nagent_panel_sort = "priority"\n') + """
[keys]
prefix = "ctrl+b" # tmux
detach = "prefix+alt+d"

[ui.sidebar.agents]
rows = [
  # keep it short
  ["state_icon", "workspace"],
  ["agent"]
]

[ui.sidebar.agents.rows_by_agent]
claude = [["state_icon", "workspace"], ["terminal_title_stripped"]]

[[keys.command]]
key = "prefix+alt+g"
type = "popup"
command = "lazygit"
"""


if __name__ == "__main__":
    unittest.main()
