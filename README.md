<div align="center">

**English** | [日本語](README.ja.md)

<img src="assets/logo.svg" alt="homerow" width="470">

**Jump to an agent or tab in [Herdr](https://herdr.dev) by pressing the key next to its name.**

[![test](https://github.com/sodeyama/herdr-homerow/actions/workflows/test.yml/badge.svg)](https://github.com/sodeyama/herdr-homerow/actions/workflows/test.yml)
![Herdr 0.9.5+](https://img.shields.io/badge/Herdr-0.9.5%2B-bb9af7)
![macOS and Linux](https://img.shields.io/badge/macOS%20%7C%20Linux-7aa2f7)
![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-9ece6a)
[![MIT](https://img.shields.io/badge/license-MIT-e0af68)](LICENSE)

<img src="assets/demo/demo.gif" alt="Preview remote agents with j and k, press Enter to focus, jump to logs with Ctrl+B then w, and preview tabs with h and l. Press Ctrl+B then period, Tab and a to read report.md." width="860">

<sub>Recorded with the multi-machine client, Reach and two Herdr instances. The SSH connection and agents are simulated.</sub>

</div>

In the demo, the sidebar shows `[a]` next to `release`. Press `Ctrl+B`, then `a` to jump straight to the tenth agent. The same pattern works for tabs. Press `Ctrl+B`, then `w` for `w logs`.

- **Preview before switching.** Press `Ctrl+B`, then `j`. Keep moving with `j` / `k` for agents or `h` / `l` for tabs. Press `Enter` to go there.
- **Open links and files on screen.** With [Reach](#use-reach-with-remote-agents-and-files), press `Ctrl+B`, then `.`. In the demo, `Tab` switches from URLs to files and `a` opens `report.md`.
- **Find who needs you.** Press `Ctrl+B`, then `Space`. Questions come first, followed by work that finished while you were away.
- **Check your shortcuts.** Press `Ctrl+B`, then `/`. On macOS you can also [enable fullwidth keys](#japanese-chinese-and-korean-input-on-macos).

The plugin works with stock Herdr on one machine. To include SSH connections as shown above, add the [multi-machine client](#navigate-across-ssh-connections).

## Install

You need Herdr 0.9.5 or later and Python 3.9 or later. Run these inside Herdr:

```sh
herdr plugin install sodeyama/herdr-homerow
herdr plugin action invoke sodeyama.homerow.setup
```

The first command shows you what will run and asks before installing. The second adds the key bindings to your Herdr config, after saving a backup next to it.

<details>
<summary><b>One-line install</b></summary>

<br>

This does both steps without asking:

```sh
curl -fsSL https://raw.githubusercontent.com/sodeyama/herdr-homerow/main/install.sh | sh
```

</details>

<details>
<summary><b>Update</b></summary>

<br>

```sh
herdr plugin update sodeyama.homerow
herdr plugin action invoke sodeyama.homerow.setup
```

</details>

<details>
<summary><b>Uninstall</b></summary>

<br>

Run both, in this order. The first restores your config and tab names, the second removes the plugin.

```sh
herdr plugin action invoke sodeyama.homerow.uninstall
herdr plugin uninstall sodeyama.homerow
```

</details>

## The keys

<div align="center">
<img src="assets/keyboard.svg" alt="Number row, home row and bottom row go to agents. The top letter row goes to tabs. H, J, K and L step through tabs and agents. C still opens a new tab. Space goes to the next agent that is waiting. Slash opens the overview." width="740">
</div>

Press your Herdr prefix (default `Ctrl+B`) before each shortcut. The map shows the defaults for 21 agents in sidebar order and 9 tabs from left to right. Your existing bindings take priority, so follow the labels on screen.

`space` takes you to the next agent that needs you. Press it again for the one after that. Agents with a question come first, then the ones that finished while you were elsewhere. When nobody else is waiting, you stay where you are.

### Look around with `h` `j` `k` `l`

`prefix` `j` shows the next agent, and from there the keys work without the prefix:

| Key | Action |
|---|---|
| `j` `k` | next and previous agent |
| `l` `h` | next and previous tab of the workspace |
| `esc` or `enter` | go there |
| `q` or `Ctrl+C` | stay where you were |

The arrow keys work too. You see each agent's screen as you pass, and `▶` marks it in the sidebar, but focus stays put until you press `Enter` or `Esc`. A finished agent you only pass still counts as waiting for you.

### All keys

`/` shows all of this in a popup, together with the other shortcuts your config sets. It leaves out those with Alt, which `prefix` `?` lists. From a shell, `herdr plugin action invoke sodeyama.homerow.help` opens the same popup.

### What happens to Herdr's own shortcuts

When a key overlaps a Herdr default, the original action moves to **the same key with Alt**. If that combination is also taken, the original action loses its binding.

| Was | Now | |
|---|---|---|
| `prefix` `q` | `prefix` `alt+q` | detach |
| `prefix` `h` `j` `k` `l` | `prefix` `alt+h` `j` `k` `l` | move between panes |
| `prefix` `x` | `prefix` `alt+x` | close pane |
| `prefix` `z` | `prefix` `alt+z` | zoom |
| `prefix` `1`…`9` | `prefix` `alt+1`…`9` | go to tab by number |

The same goes for `b`, `e`, `g`, `n`, `o`, `p`, `r`, `s`, `v` and `w`. Setup lists every shortcut it moves. If you'd rather keep some of them, give homerow fewer keys, as shown below.

> [!IMPORTANT]
> On macOS, your terminal must send Option as Alt for the moved shortcuts to work. In Ghostty, that's `macos-option-as-alt = true`. In iTerm2, set the Option key to `+Esc` under Settings > Profiles > Keys.

## Navigate across SSH connections

1. Install the plugin locally, then [build the optional Herdr 0.9.5 client](client/README.md#ビルドと確認). Updating the plugin alone leaves the client unchanged.
2. Detach and reconnect to the same session with the new binary. Keep the server running to preserve your panes.
3. Use local key bindings. Check that the sidebar labels continue across online machines.

In the first demo, press `Ctrl+B`, then `j` from local `[6] docs` to preview remote `[7] search`. Press `j` for `[8] analytics` and `k` to go back to `search`. Focus stays on docs until you press `j`, then `Enter` to select analytics.

Press `Ctrl+B`, then `w` to jump straight to the logs tab. Press `Ctrl+B`, then `h` to preview the previous tab. Use `l` to see the logs again, then `h` and `Enter` to return to the agent.

**Navigation and shortcut help need no remote plugin.** Press `Ctrl+B`, then `/` to see your local shortcuts even when a remote pane is selected. The client also accepts `／` and `・`.

### Use Reach with remote agents and files

These examples use the bindings below for [Reach](https://github.com/sodeyama/herdr-reach) on your local machine. Press the prefix first. Web links open in your local browser. To preview files or interact with remote agents, [register the companion plugin on the remote machine](client/README.md#接続先への追加設定).

| Key | Action |
|---|---|
| `,` / `，` / `、` | List remote agents. Jump with the same keys as the sidebar or press `Tab` to reply. |
| `.` / `．` / `。` | Pick a URL from the selected pane. Press `Tab` for files. If there are no URLs, the file list opens directly. |
| `m` / `ｍ` | Select remote Claude Code sessions to compact. |
| `0` / `０` | Start a new task on the remote machine. |

<img src="assets/demo/reach.gif" alt="On a simulated connection, open the remote agent list with Ctrl+B then comma, jump to analytics with 8, preview report.md with Ctrl+B then period and a, and show local shortcuts" width="860">

In the demo, `Ctrl+B` followed by `,` opens the list. Press `8` to jump to `analytics`. Its output mentions `report.md`. Press `Ctrl+B`, then `.`, then `a` for a read-only preview on the remote machine. Press `Esc` to close it.

## Configure

Settings live in `config.toml` in the folder printed by `herdr plugin config-dir sodeyama.homerow`:

```toml
# Keys for agents, in sidebar order.
agents = "123456789asdfgzxvbnmp"

# Keys for the tabs of the current workspace, left to right.
tabs = "qwertyuio"

# Keys to look around: previous tab, next agent, previous agent, next tab. Empty turns it off.
move = "hjkl"

# Key for the next agent that waits for you. Empty turns it off.
waiting = "space"

# Key for the overview of all keys. Empty turns it off.
help = "/"

# Give unnamed tabs a name: the agent's title, or the folder.
name_tabs = true

# Longest automatic tab name, in terminal cells.
tab_name_width = 20

# Color of the labels in the sidebar. Empty follows your theme.
label_color = ""

# macOS: make the keys work while a Japanese, Chinese or Korean input method is on.
ime = false
```

Run setup again after editing. You can assign up to 30 agent keys and 12 tab keys using distinct lowercase letters and digits. If your file is from before `move` existed, looking around is off until you add it. Take its keys out of `agents` first.

**Keep `h` `j` `k` `l` for panes**, plus zoom, split and close:

```toml
agents = "123456789asdfg"
move = ""
```

**Keep every Herdr shortcut except the numbers.** Tabs get no key:

```toml
agents = "123456789adfimtuy"
tabs = ""
move = ""
```

### Japanese, Chinese and Korean input on macOS

Set `ime = true` and run setup again. If a key reaches Herdr as a fullwidth digit, lowercase letter or slash during the layout switch, the shortcut still works. For example, `prefix` `２` works like `prefix` `2`. Your existing fullwidth bindings keep priority. Text still in the IME's composition buffer has yet to reach the terminal.

Herdr switches to a plain keyboard layout after the prefix and switches back when you finish moving. Setup enables `switch_ascii_input_source_in_prefix` and adds the missing layout, usually ABC, to your macOS input sources. An explicit `false` keeps automatic switching off.

The layout stays in your input sources after uninstalling. You can remove it in System Settings > Keyboard > Input Sources.

## How it works on one machine

```text
 something changes in Herdr ──▶ homerow.py ──▶ [a] in the sidebar, q in the tab bar
                                     │
                                     ▼
                                 jump map
                                     │
 prefix + a ──▶ hop.sh ──────────────┴──▶ focus that agent
```

Herdr runs `homerow.py` when agents, tabs or workspaces change. It labels them and saves which key leads where. A keypress runs `hop.sh`, a tiny shell script that reads that map, so a key always goes to what its label shows. The script took about 20 ms per jump on an M-series Mac. `space` asks Herdr who is waiting at that moment instead of reading the map. `h` `j` `k` `l` open a popup that reads the other panes, and Herdr only changes focus when you leave it.

The stock plugin uses Herdr's public plugin API.

## Good to know

- **Tab labels are real tab names.** Herdr has no other way for a plugin to write in the tab bar, so `logs` becomes `w logs`, and scripts that look up tabs by name will see that. Uninstalling restores your names. Tabs you never named keep their number as a fixed name.
- **Unnamed tabs use the agent's title.** For stale titles from branched Claude Code sessions or command lines, homerow uses the folder name. For example, the `api-fix-login` worktree of `api` appears as `fix-login`.
- **Don't combine it with another plugin that renames tabs.** They will overwrite each other. To leave tab names alone, set `tabs = ""` and `name_tabs = false`; agents keep their keys.
- **With one machine, keys follow "spaces" order.** With multiple machines in the optional client, labels and targets move together when you sort the sidebar or a machine goes offline. Remote tab keys appear only in your local client.
- **An agent's new title** shows up in the tab bar at the next event, such as the agent finishing or you switching tabs.

## Development

```sh
git clone https://github.com/sodeyama/herdr-homerow
cd herdr-homerow
herdr plugin link .   # use your working copy
tests/run.sh          # unit tests, then a real Herdr in a throwaway sandbox
```

The tests never touch your Herdr config or sessions. Set `HERDR_BIN` to test against another Herdr binary. To record the demo again, see the [recording instructions](assets/demo/README.md).

## License

[MIT](LICENSE). homerow is a community plugin and is not affiliated with Herdr.
