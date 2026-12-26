<div align="center">

**English** | [日本語](README.ja.md)

<img src="assets/logo.svg" alt="homerow" width="470">

**One key for every agent and every tab in [Herdr](https://herdr.dev).**

[![test](https://github.com/sodeyama/herdr-homerow/actions/workflows/test.yml/badge.svg)](https://github.com/sodeyama/herdr-homerow/actions/workflows/test.yml)
![Herdr 0.9.5+](https://img.shields.io/badge/Herdr-0.9.5%2B-bb9af7)
![macOS and Linux](https://img.shields.io/badge/macOS%20%7C%20Linux-7aa2f7)
![no dependencies](https://img.shields.io/badge/dependencies-none-9ece6a)
[![MIT](https://img.shields.io/badge/license-MIT-e0af68)](LICENSE)

<img src="assets/demo/demo.gif" alt="Pressing ctrl+b and a letter jumps straight to the agent or tab that shows that letter" width="860">

<sub>Real Herdr, real homerow, mock agents.</sub>

</div>

Herdr can jump to an agent or tab by number, but only to the first nine, and the screen doesn't tell you which number is which. With a dozen agents running, you end up counting rows.

homerow writes the key next to each one: `[a]` in the sidebar, `q` in the tab bar. Press your prefix, then that key, and you're there.

- **Up to 21 agents and 9 tabs**, each one key after the prefix
- **`h` `j` `k` `l` look around**: step through agents and tabs without the prefix, and only go where you stop
- **Space goes to whoever is waiting for you**: agents with a question first, then finished ones
- **Labels stay correct** when you open, close, move or rename things
- **Unnamed tabs get a name**: the agent's title, or the folder. Worktrees show only what tells them apart: `fix-login`, not `my-long-repository-n…`
- **Your own key bindings win.** homerow only takes keys you haven't assigned, and uninstalling restores your config
- **Works with stock Herdr on one machine.** Use the [optional 0.9.5 client](client/README.md) for shortcuts across SSH machines.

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

All of them come after your Herdr prefix, which is `ctrl+b` unless you changed it.

`space` takes you to the next agent that needs you. Press it again for the one after that. Agents with a question come first, then the ones that finished while you were elsewhere. When nobody else is waiting, you stay where you are.

### Look around with `h` `j` `k` `l`

`prefix` `j` shows the next agent, and from there the keys work without the prefix:

| | |
|---|---|
| `j` `k` | next and previous agent |
| `l` `h` | next and previous tab of the workspace |
| `esc` or `enter` | go there |
| `q` | stay where you were |

The arrow keys work too. You see each agent's screen as you pass, and `▶` marks it in the sidebar, but you aren't there until `esc`. A finished agent you only pass still counts as waiting for you.

### All keys

`/` shows all of this in a popup, together with the other shortcuts your config sets. It leaves out those with Alt, which `prefix` `?` lists. From a shell, `herdr plugin action invoke sodeyama.homerow.help` opens the same popup.

### What happens to Herdr's own shortcuts

Some of these letters already do something in Herdr. Those shortcuts move to **the same letter with Alt**:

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
label_color = "#e0af68"

# macOS: make the keys work while a Japanese, Chinese or Korean input method is on.
ime = false
```

Run setup again after editing. If your file is from before `move` existed, looking around is off until you add it. Take its keys out of `agents` first.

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

## How it works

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

### Moving across machines

The [optional 0.9.5 client](client/README.md) assigns keys in sidebar order across online machines. It uses the machine and pane ID together, so identical IDs on two machines are safe. Direct jumps, `j` and `k`, and `space` can cross machines. `h` and `l` stay in the workspace you are previewing. The client handles rapid keystrokes while it loads the preview. Focus changes only on `esc` or `enter`. Only the local machine needs the plugin.

Press `/` after the prefix to see your local shortcuts while working on a remote machine. With [Reach on the remote machine](client/README.md#リモートで使えるショートカット), use `,` to list its agents and `.` to open web links locally or preview files remotely.

## Good to know

- **Tab labels are real tab names.** Herdr has no other way for a plugin to write in the tab bar, so `logs` becomes `w logs`, and scripts that look up tabs by name will see that. Uninstalling restores your names. Tabs you never named keep their number as a fixed name.
- **Titles that say nothing are skipped.** A branched Claude Code session keeps an old prompt as its title, and some agents show their command line. Such tabs get the folder's name.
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

The tests never touch your Herdr config or sessions. Set `HERDR_BIN` to test against another Herdr binary. To record the demo again, see [`assets/demo`](assets/demo).

## License

[MIT](LICENSE). homerow is a community plugin and is not affiliated with Herdr.
