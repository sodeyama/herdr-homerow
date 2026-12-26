"""Fast tests for the parts that never talk to Herdr."""

import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import homerow

DEFAULTS = {
    "detach": "prefix+q",
    "close_pane": "prefix+x",
    "new_tab": "prefix+c",
    "focus_pane_left": "prefix+h",
    "switch_tab": "prefix+1..9",
}
SETTINGS = homerow.parse_toml(homerow.DEFAULT_CONFIG)


def resolve(keys, **settings):
    return homerow.resolve_layout({**SETTINGS, **settings}, keys, DEFAULTS)


class LayoutTest(unittest.TestCase):
    def test_displaced_defaults_move_to_alt(self):
        layout, bindings, moved, skipped = resolve({})
        self.assertEqual(layout["agents"], SETTINGS["agents"])
        self.assertIn(("a", "agent-10"), bindings)
        self.assertIn(("q", "tab-1"), bindings)
        self.assertEqual(moved["detach"], "prefix+alt+q")
        self.assertEqual(moved["switch_tab"], "prefix+alt+1..9")
        self.assertNotIn("new_tab", moved)
        self.assertEqual(skipped, {})

    def test_your_own_bindings_win(self):
        keys = {"zoom": ["prefix+a"], "command": [{"key": "prefix+w", "command": "lazygit"}]}
        layout, bindings, _, skipped = resolve(keys)
        self.assertEqual(layout["agents"][:11], "123456789sd")
        self.assertEqual(layout["tabs"][:2], "qe")
        self.assertEqual(layout["move"], "hjkl")
        self.assertIn(("s", "agent-10"), bindings)
        self.assertEqual(skipped, {"a": "zoom", "w": "lazygit"})

    def test_a_moved_default_never_steals_your_alt_key(self):
        _, _, moved, _ = resolve({"zoom": "prefix+alt+q"})
        self.assertEqual(moved["detach"], "")

    def test_native_number_keys_are_reused(self):
        layout, bindings, _, skipped = resolve({"focus_agent": "prefix+1..9"})
        self.assertEqual(layout["agents"], SETTINGS["agents"])
        self.assertEqual(bindings[0], ("a", "agent-10"))
        self.assertEqual(skipped, {})

    def test_number_keys_you_use_for_tabs_stay_on_tabs(self):
        layout, _, _, _ = resolve({"switch_tab": "prefix+1..9"})
        self.assertEqual(layout["agents"][:2], "as")

    def test_the_waiting_key_yields_to_your_own_binding(self):
        layout, bindings, _, skipped = resolve({"goto": ["prefix+g", "prefix+space"]})
        self.assertEqual(layout["waiting"], "")
        self.assertNotIn("next-waiting", [action for _, action in bindings])
        self.assertEqual(skipped["space"], "goto")

    def test_the_waiting_key_can_be_moved_or_turned_off(self):
        self.assertIn(("0", "next-waiting"), resolve({}, waiting="0")[1])
        self.assertNotIn("next-waiting", [action for _, action in resolve({}, waiting="")[1]])

    def test_custom_layout_leaves_vim_pane_keys_alone(self):
        _, _, moved, _ = resolve({}, move="")
        self.assertNotIn("focus_pane_left", moved)

    def test_the_move_keys_come_as_a_set(self):
        _, bindings, moved, _ = resolve({})
        self.assertIn(("j", "move-next-agent"), bindings)
        self.assertEqual(moved["focus_pane_left"], "prefix+alt+h")
        layout, bindings, _, skipped = resolve({"goto": "prefix+k"})
        self.assertEqual((layout["move"], skipped), ("", {"k": "goto"}))
        self.assertFalse([action for _, action in bindings if action.startswith("move-")])


class SettingsTest(unittest.TestCase):
    def read(self, text):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "config.toml").write_text(text)
            with mock.patch.object(homerow, "plugin_config_dir", lambda: Path(directory)):
                return homerow.read_settings()

    def test_a_config_from_before_the_move_keys_stays_as_it_was(self):
        self.assertEqual(self.read('agents = "123456789asdfghjklzxvbnmp"')["move"], "")
        self.assertEqual(self.read('agents = "123456789asdfg"')["move"], "")
        self.assertEqual(self.read(homerow.DEFAULT_CONFIG)["move"], "hjkl")

    def test_wrong_move_keys_are_refused(self):
        for text in ('move = "hjk"', 'move = "aikl"', 'move = "hjk/"', 'tabs = ""\nmove = "qwer"', 'help = "h"\nmove = "hjkl"'):
            with self.subTest(text), self.assertRaises(homerow.HomerowError):
                self.read(text)


class ConfigTest(unittest.TestCase):
    CONFIGS = {
        "empty": "",
        "no trailing newline": 'onboarding = false',
        "keys": '[keys] # mine\nprefix = "ctrl+a"\n\n[ui]\nmouse_capture = true\n',
        "rows": '[ui.sidebar.agents]\nrow_gap = 1\nrows = [\n  # first\n  ["agent"]\n]\n[keys]\n',
        "icon first": '[ui.sidebar.agents]\nrows = [["state_icon", "workspace"], ["agent"]]\n',
        "icon only": '[ui.sidebar.agents]\nrows = [["state_icon"]]\n',
        "empty row": "[ui.sidebar.agents]\nrows = [[]]\n",
        "gap only": "[ui.sidebar.agents]\nrow_gap = 1\n",
        "per agent": '[ui.sidebar.agents.rows_by_agent]\nclaude = [["agent"]]\ncodex = [["tab"]]\n',
        "own command": '[[keys.command]]\nkey = "prefix+alt+g"\ntype = "popup"\ncommand = "lazygit"\n',
        "windows newlines": '[keys]\r\nprefix = "ctrl+a"\r\n',
        "experimental": "[experimental]\npane_history = true\n",
    }

    def test_setup_is_valid_repeatable_and_reversible(self):
        for name, before in self.CONFIGS.items():
            with self.subTest(name):
                _, bindings, moved, _ = resolve(homerow.parse_toml(before).get("keys", {}))
                after = homerow.add_homerow(before, bindings, moved, "#7aa2f7", ime=True)
                parsed = homerow.parse_toml(after)
                self.assertTrue(homerow.shows_label(after))
                self.assertEqual(parsed["keys"]["detach"], "prefix+alt+q")
                self.assertTrue(parsed["experimental"][homerow.SWITCH_LAYOUT])
                self.assertEqual(
                    sum(homerow.PLUGIN_ID in c["command"] for c in parsed["keys"]["command"]), len(bindings)
                )
                for rows in parsed["ui"]["sidebar"]["agents"].get("rows_by_agent", {}).values():
                    self.assertEqual(rows[0][0]["token"], "$homerow")
                    self.assertEqual(rows[0][0]["fg"], "#7aa2f7")
                self.assertEqual(homerow.remove_homerow(after), before)

    def test_the_input_method_setting_is_opt_in_and_yours_wins(self):
        self.assertNotIn(homerow.SWITCH_LAYOUT, homerow.add_homerow("", [], {}))
        for own in ("true", "false"):
            before = f"[experimental]\n{homerow.SWITCH_LAYOUT} = {own}\n"
            after = homerow.add_homerow(before, [], {}, ime=True)
            self.assertEqual(after.count(homerow.SWITCH_LAYOUT), 1)
            self.assertIn(before, after)

    def test_ime_aliases_respect_the_users_keys_and_existing_actions(self):
        before = '[keys]\nzoom = "prefix+ｊ"\n[[keys.command]]\nkey = "prefix+１"\ncommand = "logs"\n'
        bindings = [("1", "agent-1"), ("a", "agent-2"), ("j", "move-next-agent"),
                    ("w", "tab-2"), ("/", "help"), ("space", "next-waiting")]

        def keys(enabled):
            after = homerow.add_homerow(before, bindings, {}, ime=enabled)
            self.assertEqual(homerow.remove_homerow(after), before)
            return [entry["key"] for entry in homerow.parse_toml(after)["keys"]["command"][1:]]

        self.assertEqual(keys(False), ["prefix+" + key for key, _ in bindings])
        self.assertEqual(keys(True), [
            "prefix+1", ["prefix+a", "prefix+ａ"], "prefix+j",
            ["prefix+w", "prefix+ｗ"], ["prefix+/", "prefix+／"], "prefix+space",
        ])

    def test_move_handles_split_utf8_and_only_converts_fullwidth_shortcuts(self):
        layout = {"move": "hjkl", "ime": True}
        data = "ｊあｋ".encode()
        with mock.patch.object(homerow, "show", return_value={}), \
                mock.patch.object(homerow.select, "select", return_value=([0], [], [])), \
                mock.patch.object(homerow.os, "read", side_effect=[data[:1], data[1:], "ｑ".encode()]), \
                mock.patch.object(homerow, "step", side_effect=["two", "one"]) as step:
            self.assertIsNone(homerow.choose("one", layout))
        self.assertEqual(step.call_args_list, [
            mock.call({}, "one", "next-agent"), mock.call({}, "two", "previous-agent")
        ])

    def test_the_label_sits_next_to_the_state_icon(self):
        after = homerow.add_homerow(self.CONFIGS["icon first"], [], {})
        icon, label, workspace = homerow.parse_toml(after)["ui"]["sidebar"]["agents"]["rows"][0]
        self.assertEqual((icon, label["token"], label["bold"], workspace), ("state_icon", "$homerow", True, "workspace"))
        self.assertEqual(label["rules"][0]["starts_with"], homerow.MARK)

    def test_labels_of_earlier_versions_are_removed_too(self):
        for token in ('{ token = "$homerow", bold = true }', '{ token = "$homerow", bold = true, fg = "#7aa2f7" }'):
            before = f'[ui.sidebar.agents]\nrows = [["state_icon", {token}, "workspace"], [{token}, "agent"]]\n'
            self.assertEqual(homerow.remove_homerow(before), self.CONFIGS["icon first"])


class InputMethodTest(unittest.TestCase):
    def run_setup(self, enabled, config="", ime=True, platform="darwin", **options):
        """Run setup with a fake macOS; the tests must not touch the real input sources."""
        enable = mock.Mock()
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stdout(io.StringIO()) as output:
            path = Path(directory) / "config.toml"
            path.write_text(config)
            fakes = {
                "read_settings": lambda: {**SETTINGS, "ime": ime},
                "default_bindings": lambda: DEFAULTS,
                "diagnostics": lambda text: set(),
                "herdr_config_path": lambda: path,
                "plugin_state_dir": lambda: Path(directory),
                "find_server": lambda: False,
                "ascii_layout": lambda: ("ABC", enabled, enable),
            }
            with mock.patch.multiple(homerow, **fakes), mock.patch.object(sys, "platform", platform):
                homerow.setup(**options)
            return enable.called, homerow.SWITCH_LAYOUT in path.read_text(), output.getvalue()

    def test_a_missing_layout_is_added(self):
        added, switched, output = self.run_setup(enabled=False)
        self.assertTrue(added and switched)
        self.assertIn("ABC", output)

    def test_a_dry_run_only_announces_it(self):
        added, switched, output = self.run_setup(enabled=False, dry_run=True)
        self.assertFalse(added or switched)
        self.assertIn("ABC", output)

    def test_input_sources_are_left_alone_when_nothing_is_missing(self):
        self.assertEqual(self.run_setup(enabled=True)[:2], (False, True))
        self.assertEqual(self.run_setup(enabled=False, ime=False)[:2], (False, False))
        self.assertEqual(self.run_setup(enabled=False, platform="linux")[:2], (False, False))

    def test_your_own_false_wins(self):
        added, _, output = self.run_setup(enabled=False, config=f"[experimental]\n{homerow.SWITCH_LAYOUT} = false\n")
        self.assertFalse(added)
        self.assertIn("no effect", output)


class PlanTest(unittest.TestCase):
    LAYOUT = {"agents": "12a", "tabs": "qw", "name_tabs": True, "tab_name_width": 12}

    def plan(self, labels, records=None, agents=(), **layout):
        tabs = [{"tab_id": f"w1:t{n}", "workspace_id": "w1", "label": label} for n, label in enumerate(labels, 1)]
        panes = [{"pane_id": f"w1:p{n}", "tab_id": f"w1:t{n}", "cwd": f"/src/repo-{n}"} for n in range(1, len(tabs) + 1)]
        snapshot = {"tabs": tabs, "panes": panes, "agents": list(agents)}
        return homerow.plan(snapshot, {**self.LAYOUT, **layout}, records or {})

    def test_unnamed_tabs_show_the_folder(self):
        jumps, renames, _ = self.plan(["1", "logs", "3"])
        self.assertEqual(renames, {"w1:t1": "q repo-1", "w1:t2": "w logs", "w1:t3": "repo-3"})
        self.assertEqual(jumps, ["tab-w1 1 w1:t1", "tab-w1 2 w1:t2"])

    def test_nothing_is_renamed_twice(self):
        _, renames, records = self.plan(["1", "logs"])
        _, again, _ = self.plan([renames["w1:t1"], renames["w1:t2"]], records)
        self.assertEqual(again, {})

    def test_agent_title_beats_the_folder_and_is_shortened(self):
        def agent(title, kind="claude"):
            return [{"pane_id": "w1:p1", "tab_id": "w1:t1", "agent": kind, "terminal_title_stripped": title}]

        for title, kind, expected in (
            ("Fix the flaky login test", "claude", "q Fix the fla…"),
            ("Claude Code", "claude", "q repo-1"),
            ("yes, delete it (Branch)", "claude", "q repo-1"),
            ("agy --conversation 20e0e8ac", "agy", "q repo-1"),
            ("[ ! ] Action Required | Ship it | web", "codex", "q Ship it"),
            ("ログイン画面の修正", "claude", "q ログイン画…"),
        ):
            with self.subTest(title):
                self.assertEqual(self.plan(["1"], agents=agent(title, kind))[1]["w1:t1"], expected)

    def test_worktrees_show_what_tells_them_apart(self):
        with tempfile.TemporaryDirectory() as directory:
            for name, pointer, expected in (
                ("api-fix-login", "gitdir: /src/api/.git/worktrees/api-fix-login\n", "fix-login"),
                ("fix-login", "gitdir: /src/api/.git/worktrees/fix-login\n", "fix-login"),
                ("api-docs", "gitdir: ../.git/modules/api-docs\n", "api-docs"),
                ("plain", None, "plain"),
            ):
                with self.subTest(name):
                    folder = Path(directory, name)
                    folder.mkdir()
                    if pointer:
                        (folder / ".git").write_text(pointer)
                    self.assertEqual(homerow.folder_name(str(folder)), expected)
            (Path(directory, "main") / ".git").mkdir(parents=True)
            self.assertEqual(homerow.folder_name(directory + "/main"), "main")

    def test_names_can_stay_off(self):
        _, renames, _ = self.plan(["1"], name_tabs=False)
        self.assertEqual(renames, {"w1:t1": "q"})

    def test_tab_names_can_be_left_alone(self):
        jumps, renames, _ = self.plan(["1", "logs"], tabs="", name_tabs=False)
        self.assertEqual((jumps, renames), ([], {}))

    def test_agents_beyond_the_last_key_get_no_label(self):
        agents = [{"pane_id": f"w1:p{n}", "tab_id": "w1:t1"} for n in range(1, 5)]
        labels = homerow.agent_labels({"agents": agents}, self.LAYOUT)
        self.assertEqual(list(labels.values()), ["[1]", "[2]", "[a]", None])
        self.assertEqual(len(self.plan(["1"], agents=agents)[0]), 4)  # three agents and a tab

    def test_the_sidebar_marks_what_the_move_keys_show(self):
        agents = [{"pane_id": f"w1:p{n}"} for n in range(1, 5)]
        for marked, expected in (("w1:p2", ["[1]", "▶[2]", "[a]", None]), ("w1:p4", ["[1]", "[2]", "[a]", "▶"])):
            self.assertEqual(list(homerow.agent_labels({"agents": agents}, self.LAYOUT, marked).values()), expected)


class NextWaitingTest(unittest.TestCase):
    def tour(self, statuses, presses, start=None):
        """Press the key over and over; looking at a finished agent makes it idle, as in Herdr."""
        statuses, focused, last, visited = dict(statuses), start, None, []
        for _ in range(presses):
            agents = [{"pane_id": p, "agent_status": s, "focused": p == focused} for p, s in statuses.items()]
            stop = homerow.next_waiting(agents, last)
            if not stop:
                visited.append(None)
                continue
            focused, last = stop["pane"], stop
            visited.append(focused)
            if statuses[focused] == "done":
                statuses[focused] = "idle"
        return visited

    def test_questions_come_first_and_every_finished_agent_is_reached(self):
        statuses = {"a": "done", "b": "blocked", "c": "working", "d": "done", "e": "blocked", "f": "idle"}
        self.assertEqual(self.tour(statuses, 6), ["b", "e", "a", "d", "b", "e"])

    def test_the_round_starts_over_after_you_went_elsewhere(self):
        agents = [
            {"pane_id": "a", "agent_status": "blocked", "focused": False},
            {"pane_id": "b", "agent_status": "blocked", "focused": False},
            {"pane_id": "c", "agent_status": "working", "focused": True},
        ]
        self.assertEqual(homerow.next_waiting(agents, {"pane": "a", "rank": 0, "position": 0})["pane"], "a")

    def test_it_never_stays_on_the_agent_you_are_looking_at(self):
        self.assertEqual(self.tour({"a": "blocked", "b": "blocked"}, 2, start="a"), ["b", "a"])
        self.assertEqual(self.tour({"a": "blocked", "b": "working"}, 1, start="a"), [None])

    def test_nobody_is_waiting(self):
        self.assertEqual(self.tour({"a": "idle", "b": "working"}, 1), [None])
        self.assertEqual(self.tour({}, 1), [None])


class MoveTest(unittest.TestCase):
    """w1 has a shell tab and an agent, w2 an agent next to a shell and a second tab, w3 one agent."""

    TABS = {"w1:t1": ["s1"], "w1:t2": ["a1"], "w2:t1": ["a2", "s2"], "w2:t2": ["s3"], "w3:t1": ["a3"]}
    SNAPSHOT = {
        "workspaces": [{"workspace_id": f"w{n}", "label": f"project-{n}"} for n in (1, 2, 3)],
        "tabs": [{"tab_id": tab, "workspace_id": tab[:2], "label": f"tab {tab}"} for tab in TABS],
        "layouts": [{"tab_id": tab, "focused_pane_id": panes[-1]} for tab, panes in TABS.items()],
        "panes": [{"pane_id": pane, "tab_id": tab} for tab, panes in TABS.items() for pane in panes],
        "agents": [
            {"pane_id": f"a{n}", "tab_id": tab, "workspace_id": tab[:2], "agent_status": status, "agent": "claude"}
            for n, tab, status in ((1, "w1:t2", "idle"), (2, "w2:t1", "done"), (3, "w3:t1", "blocked"))
        ],
    }

    def walk(self, pane, *moves):
        for name in moves:
            pane = homerow.step(self.SNAPSHOT, pane, name)
        return pane

    def test_agents_go_round_in_sidebar_order(self):
        self.assertEqual(self.walk("a1", "next-agent"), "a2")
        self.assertEqual(self.walk("a1", "next-agent", "next-agent", "next-agent"), "a1")
        self.assertEqual(self.walk("a1", "previous-agent"), "a3")

    def test_from_a_shell_it_goes_to_the_closest_agent(self):
        self.assertEqual(self.walk("s1", "next-agent"), "a1")
        self.assertEqual(self.walk("s1", "previous-agent"), "a3")
        self.assertEqual(self.walk("s3", "next-agent"), "a3")
        self.assertEqual(self.walk("s3", "previous-agent"), "a2")

    def test_tabs_stay_in_their_workspace_and_open_where_you_left_them(self):
        self.assertEqual(self.walk("s3", "next-tab"), "s2")
        self.assertEqual(self.walk("a2", "previous-tab"), "s3")
        self.assertEqual(self.walk("a3", "next-tab"), "a3")

    def test_nowhere_to_go(self):
        self.assertEqual(self.walk("closed", "next-agent"), "a1")
        empty = {**self.SNAPSHOT, "agents": []}
        self.assertEqual(homerow.step(empty, "s1", "next-agent"), "s1")
        self.assertEqual(homerow.step(empty, "closed", "previous-tab"), "closed")

    def screen(self, pane="a2", content="", columns=100, rows=12):
        layout = {"agents": "12a", "move": "hjkl"}
        lines = homerow.move_screen(self.SNAPSHOT, pane, content, layout, columns, rows)
        return lines, [homerow.STYLE.sub("", line) for line in lines]

    def test_the_screen_shows_the_tabs_and_the_end_of_the_pane(self):
        lines, plain = self.screen(content="\n".join(f"\x1b[32mline {n}\x1b[0m" for n in range(50)))
        self.assertEqual(len(plain), 12)
        self.assertIn("[2] project-2  tab w2:t1  tab w2:t2", plain[0])
        self.assertIn(f"{homerow.REVERSE} tab w2:t1 ", lines[0])
        self.assertNotIn("w1:t1", plain[0])
        self.assertEqual(plain[1:11], [f"line {n}" for n in range(40, 50)])
        self.assertIn("j/k agent   h/l tab", plain[11])

    def test_the_screen_fits_any_size(self):
        content = "\x1b[1m" + "日本語の長い行" * 30 + "\x1b[0m\n\ttab\n"
        for columns, rows in ((100, 12), (41, 5), (20, 3), (10, 1)):
            for pane in ("a1", "a3", "s3", "closed"):
                with self.subTest(columns=columns, rows=rows, pane=pane):
                    _, plain = self.screen(pane, content, columns, rows)
                    self.assertEqual(len(plain), rows)
                    self.assertLessEqual(max(map(homerow.cells, plain)), columns)

    def test_keys_are_told_apart(self):
        self.assertEqual(homerow.KEY.findall("jj\x1b"), ["j", "j", "\x1b"])
        self.assertEqual(homerow.KEY.findall("\x1b[B\x1bOA\x1b[1;5Cq"), ["\x1b[B", "\x1bOA", "\x1b[1;5C", "q"])


class HelpTest(unittest.TestCase):
    KEYS = {
        "prefix": "ctrl+a",
        "detach": ["prefix+alt+q", "prefix+shift+q"],
        "zoom": "ctrl+z",
        "rename_tab": "",
        "command": [
            {"key": "prefix+a", "command": "sodeyama.homerow.agent-10", "description": "agent 10"},
            {"key": "prefix+j", "command": "exec python3 /state/sodeyama.homerow/homerow.py move x", "description": "step"},
            {"key": "prefix+f5", "command": "lazygit"},
            {"key": "prefix+alt+t", "command": "htop"},
        ],
        "settings": "prefix+alt+s",
    }

    def lines(self, columns=90, **layout):
        return homerow.help_lines({"agents": "12a", "tabs": "qw", "move": "hjkl", "waiting": "space", "help": "/", **layout}, self.KEYS, columns)

    def test_it_lists_homerow_and_your_own_bindings(self):
        text = "\n".join(self.lines())
        for part in ("Press ctrl+a", "1 2 a", "q w", "h j k l", "space", "  shift+q ", "ctrl+z (no prefix)", "lazygit"):
            self.assertIn(part, text)
        for part in ("agent 10", "rename tab", "alt+", "settings", "htop", "step\n"):
            self.assertNotIn(part, text)

    def test_keys_that_are_off_are_left_out(self):
        self.assertNotIn("waiting", "\n".join(self.lines(waiting="", tabs="")))

    def test_columns_line_up_next_to_wide_characters(self):
        keys = {"command": [{"key": f"prefix+f{n}", "command": "x", "description": d} for n, d in enumerate(("日本語", "a", "b", "c"))]}
        rows = [line for line in homerow.help_lines({"agents": "", "tabs": ""}, keys, 90) if "  f" in line]
        self.assertEqual(len(rows), 2)
        self.assertEqual(*(homerow.cells(row[: row.rindex("  f")]) for row in rows))

    def test_it_fits_narrow_popups(self):
        self.assertLessEqual(max(map(len, self.lines(30))), 30)
        self.assertGreater(len(self.lines(30)), len(self.lines(120)))


class ManifestTest(unittest.TestCase):
    def test_every_position_has_an_action(self):
        manifest = homerow.parse_toml((Path(homerow.__file__).with_name("herdr-plugin.toml")).read_text())
        actions = {action["id"] for action in manifest["actions"]}
        wanted = {f"agent-{n}" for n in range(1, homerow.MAX_AGENTS + 1)}
        wanted |= {f"tab-{n}" for n in range(1, homerow.MAX_TABS + 1)}
        self.assertEqual(actions, wanted | {"setup", "uninstall", *homerow.SINGLE_KEYS.values()})
        self.assertEqual(manifest["id"], homerow.PLUGIN_ID)


if __name__ == "__main__":
    unittest.main()
