#!/usr/bin/env python3
"""homerow: one key for every agent and tab in Herdr.

  setup [--dry-run]   add the key bindings and the sidebar label to Herdr's config.toml
  uninstall           take all of that out again and give tabs their names back
  sync                relabel the sidebar and the tab bar (Herdr events run this)
  next                focus the next agent that is waiting for you
  move STEP           step through agents and tabs until esc (runs in a popup)
  help                show which key does what
"""

import codecs
import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import select
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import termios
import time
import tty
import unicodedata

PLUGIN_ID = "sodeyama.homerow"
ITEM = r'\{ token = "\$homerow"(?:[^{}]|\{[^{}]*\})*\}'
TOKEN = re.compile(f", {ITEM}|{ITEM}(?:, )?")
MARK, MARK_COLOR = "▶", "#ff9e64"  # in the sidebar, on the agent that the move keys show
DEFAULT_ROWS = '[["state_icon", "machine", "workspace", "tab"], ["agent"]]'
BLOCK_START = "# >>> homerow >>> (managed: rerun setup instead of editing)"
BLOCK_END = "# <<< homerow <<<"
BLOCK = re.compile(r"\n# >>> homerow >>>[^\n]*\n.*?# <<< homerow <<<", re.S)
MAX_AGENTS = 30  # must match the actions declared in herdr-plugin.toml
MAX_TABS = 12
SINGLE_KEYS = {"waiting": "next-waiting", "help": "help"}  # setting -> action
MOVES = ("previous-tab", "next-agent", "previous-agent", "next-tab")  # the `move` keys, in order
SWITCH_LAYOUT = "switch_ascii_input_source_in_prefix"  # Herdr's own setting, under [experimental]

DEFAULT_CONFIG = """\
# homerow settings. After editing, run:
#   herdr plugin action invoke sodeyama.homerow.setup

# Keys for agents, in sidebar order. All of them are pressed after the Herdr prefix.
agents = "123456789asdfgzxvbnmp"

# Keys for the tabs of the current workspace, left to right.
tabs = "qwertyuio"

# Keys to step through what is open: previous tab, next agent, previous agent, next tab. The first
# one starts it, then they work without the prefix until esc. Empty turns it off.
move = "hjkl"

# Key for the next agent that waits for you: first those with a question, then those that
# finished. Empty turns it off.
waiting = "space"

# Key for the overview of all keys. Empty turns it off.
help = "/"

# Give unnamed tabs a name: the agent's title, or the folder when there is no agent.
name_tabs = true

# Longest automatic tab name, in terminal cells.
tab_name_width = 20

# Color of the labels in the sidebar, like "#7aa2f7". Empty follows your theme.
label_color = ""

# macOS: make the keys work while a Japanese, Chinese or Korean input method is on. Setup then
# lets Herdr switch to a plain keyboard layout after the prefix, and adds that layout to your
# input sources if it is missing.
ime = false
"""


class HomerowError(Exception):
    pass


# --- paths -----------------------------------------------------------------


def herdr_config_path():
    override = os.environ.get("HERDR_CONFIG_PATH")
    if override:
        return Path(override)
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "herdr" / "config.toml"


def plugin_config_dir():
    inherited = os.environ.get("HERDR_PLUGIN_CONFIG_DIR")
    if inherited and os.environ.get("HERDR_PLUGIN_ID") == PLUGIN_ID:
        return Path(inherited)
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "herdr" / "plugins" / "config" / PLUGIN_ID


def plugin_state_dir():
    inherited = os.environ.get("HERDR_PLUGIN_STATE_DIR")
    if inherited and os.environ.get("HERDR_PLUGIN_ID") == PLUGIN_ID:
        return Path(inherited)
    base = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(base) / "herdr" / "plugins" / PLUGIN_ID


def session_path(suffix):
    """State is per Herdr session: plugins are shared, tabs and agents are not."""
    name = re.sub(r"[^A-Za-z0-9]", "_", os.environ.get("HERDR_SOCKET_PATH", "default"))
    return plugin_state_dir() / (name + suffix)


def stable_script():
    """A link to this file for Herdr's config, because a plugin update moves the file itself."""
    return plugin_state_dir() / "homerow.py"


def refresh_link():
    link, target = stable_script(), os.path.realpath(__file__)
    if os.path.realpath(link) != target:
        link.parent.mkdir(parents=True, exist_ok=True)
        temporary = link.with_name(f"{link.name}.{os.getpid()}")
        os.symlink(target, temporary)
        os.replace(temporary, link)


def write_atomic(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="") as stream:
            stream.write(text)
        if path.exists():
            shutil.copymode(path, temporary)
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise


def read_json(path, fallback):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return fallback


# --- Herdr -----------------------------------------------------------------


def request(method, **params):
    path = os.environ.get("HERDR_SOCKET_PATH")
    if not path:
        raise HomerowError("HERDR_SOCKET_PATH is not set; run this from inside Herdr")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(5)
        connection.connect(path)
        message = {"id": "homerow", "method": method, "params": params}
        connection.sendall(json.dumps(message).encode() + b"\n")
        with connection.makefile("rb") as stream:
            reply = json.loads(stream.readline() or b"{}")
    if "result" not in reply:
        raise HomerowError(f"{method}: {reply.get('error', 'no reply from Herdr')}")
    return reply["result"]


def herdr(*args, **environment):
    binary = os.environ.get("HERDR_BIN_PATH") or shutil.which("herdr")
    if not binary:
        raise HomerowError("herdr was not found on PATH")
    return subprocess.run(
        [binary, *args], env={**os.environ, **environment}, capture_output=True, text=True, timeout=20
    )


# --- labels ----------------------------------------------------------------


def cells(text):
    """How wide text is on screen."""
    wide = sum(unicodedata.east_asian_width(character) in "WF" for character in text)
    return len(text) + wide - sum(map(bool, map(unicodedata.combining, text)))


def shorten(text, width):
    return truncate(" ".join(text.split()), width)


def truncate(text, width):
    if cells(text) <= width:
        return text
    kept, used = "", 1  # one cell for the ellipsis
    for character in text:
        used += cells(character)
        if used > width:
            break
        kept += character
    return kept.rstrip() + "…"


def agent_title(agent):
    title = agent.get("terminal_title_stripped") or ""
    if agent.get("agent") == "codex":  # "[ ! ] Action Required | title | project"
        parts = [part for part in title.split(" | ") if not part.rstrip().endswith("Action Required")]
        title = parts[0] if parts else ""
    title = title.strip()
    # The title of a branched Claude session is an old prompt, and some agents show their command line.
    vague = title.endswith("(Branch)") or title.startswith(f"{agent.get('agent')} -")
    return "" if vague or title.lower() in ("", "claude", "claude code", "codex") else title


def folder_name(path):
    """The folder, without the repository's name in front when it is a worktree like "api-fix-login"."""
    folder = Path(path)
    try:
        pointer = (folder / ".git").read_text(encoding="utf-8")  # a file only in worktrees
    except (OSError, ValueError):
        return folder.name
    repository = re.search(r"([^/]+)/\.git/worktrees/", pointer)
    prefix = repository.group(1) + "-" if repository else ""
    return folder.name[len(prefix) :] if folder.name.startswith(prefix) else folder.name


def automatic_name(tab_id, agents, panes, width):
    for agent in agents:
        if agent["tab_id"] == tab_id and agent_title(agent):
            return shorten(agent_title(agent), width)
    for pane in panes:
        folder = folder_name(pane.get("foreground_cwd") or pane.get("cwd") or "")
        if pane["tab_id"] == tab_id and folder:
            return shorten(folder, width)
    return ""


def own_name(label, position, record):
    """The name the user gave a tab, without homerow's key. None means unnamed."""
    if record:
        if label == record["label"]:
            return record["name"]
        if record["key"] and label.startswith(record["key"] + " "):
            label = label[len(record["key"]) + 1 :]
    label = label.strip()
    return None if not label or label == str(position) else label


def agent_labels(snapshot, layout, marked=None):
    labels = {}
    for position, agent in enumerate(snapshot["agents"]):
        label = f"[{layout['agents'][position]}]" if position < len(layout["agents"]) else ""
        labels[agent["pane_id"]] = (MARK if agent["pane_id"] == marked else "") + label or None
    return labels


def write_labels(snapshot, labels):
    for pane in snapshot["panes"]:
        wanted = labels.get(pane["pane_id"])
        if pane.get("tokens", {}).get("homerow") != wanted:
            attempt("pane.report_metadata", pane_id=pane["pane_id"], source=PLUGIN_ID, tokens={"homerow": wanted})


def marked_pane():
    """The pane that the move keys show right now. They refresh the file every second."""
    path = session_path(".moving")
    try:
        return path.read_text() if time.time() - path.stat().st_mtime < 3 else None
    except OSError:
        return None


def plan(snapshot, layout, records):
    """Pure part of sync: which tabs to rename, and where each key leads."""
    agents, tabs, panes = snapshot["agents"], snapshot["tabs"], snapshot["panes"]
    renames, new_records = {}, {}
    jumps = [f"agent {n} {agent['pane_id']}" for n, agent in enumerate(agents[: len(layout["agents"])], 1)]
    positions = {}
    for tab in tabs:
        workspace = tab["workspace_id"]
        position = positions[workspace] = positions.get(workspace, 0) + 1
        key = layout["tabs"][position - 1] if position <= len(layout["tabs"]) else ""
        name = own_name(tab["label"], position, records.get(tab["tab_id"]))
        shown = name
        if name is None and layout["name_tabs"]:
            shown = automatic_name(tab["tab_id"], agents, panes, layout["tab_name_width"])
        label = " ".join(filter(None, (key, shown))) or str(position)
        new_records[tab["tab_id"]] = {"key": key, "name": name, "label": label}
        if label != tab["label"]:
            renames[tab["tab_id"]] = label
        if key:
            jumps.append(f"tab-{workspace} {position} {tab['tab_id']}")
    return jumps, renames, new_records


def sync_once():
    layout = read_json(plugin_state_dir() / "layout.json", None)
    if not layout:
        return  # not set up yet: leave Herdr alone
    refresh_link()
    snapshot = request("session.snapshot")["snapshot"]
    records = read_json(session_path(".tabs.json"), {})
    jumps, renames, new_records = plan(snapshot, layout, records)
    # The map goes first, so a visible label never points at an old target.
    write_atomic(session_path(".jumps"), "\n".join(jumps) + "\n")
    write_atomic(session_path(".tabs.json"), json.dumps(new_records, ensure_ascii=False))
    write_labels(snapshot, agent_labels(snapshot, layout, marked_pane()))
    for tab_id, label in renames.items():
        attempt("tab.rename", tab_id=tab_id, label=label)


def next_waiting(agents, last):
    """Whom to visit next, as {pane, rank, position}. None when nobody else is waiting.

    Agents with a question come before finished ones, each group in sidebar order. A finished
    agent stops waiting as soon as you look at it, so `last` remembers where the round was.
    """
    ranks = {"blocked": 0, "done": 1}
    waiting, here = [], None
    for position, agent in enumerate(agents):
        stop = {"pane": agent["pane_id"], "rank": ranks.get(agent["agent_status"]), "position": position}
        if agent["focused"]:
            here = last if last and last["pane"] == stop["pane"] else stop
        elif stop["rank"] is not None:
            waiting.append(stop)

    def order(stop):
        return stop["rank"], stop["position"]

    waiting.sort(key=order)
    if here and here["rank"] is not None:
        waiting.sort(key=lambda stop: order(stop) <= order(here))  # stable: the rest of the round first
    return waiting[0] if waiting else None


def go_to_next_waiting():
    path = session_path(".waiting.json")
    stop = next_waiting(request("session.snapshot")["snapshot"]["agents"], read_json(path, None))
    if stop:
        request("agent.focus", target=stop["pane"])
        write_atomic(path, json.dumps(stop))
    else:
        notify("No one is waiting", "No other agent has a question or a finished turn")


def attempt(method, **params):
    try:
        request(method, **params)
    except HomerowError as error:  # the pane or tab closed in the meantime
        print(error, file=sys.stderr)


def sync():
    """Run at most one sync at a time; events that arrive meanwhile cost one more pass."""
    pending = session_path(".pending")
    pending.parent.mkdir(parents=True, exist_ok=True)
    pending.touch()
    with open(session_path(".lock"), "w") as lock:
        while pending.exists():
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return
            while pending.exists():
                pending.unlink()
                sync_once()
            fcntl.flock(lock, fcntl.LOCK_UN)


# --- input method ----------------------------------------------------------


def macos_frameworks():
    """Carbon, which knows the input sources, and CoreFoundation, which reads its answers."""
    import ctypes

    def framework(name):
        return ctypes.CDLL(f"/System/Library/Frameworks/{name}.framework/{name}")

    carbon, foundation, pointer = framework("Carbon"), framework("CoreFoundation"), ctypes.c_void_p
    carbon.TISCopyCurrentASCIICapableKeyboardLayoutInputSource.restype = pointer
    carbon.TISCopyCurrentKeyboardInputSource.restype = pointer
    carbon.TISGetInputSourceProperty.restype = pointer
    carbon.TISGetInputSourceProperty.argtypes = [pointer, pointer]
    carbon.TISEnableInputSource.argtypes = [pointer]
    carbon.TISSelectInputSource.argtypes = [pointer]
    foundation.CFBooleanGetValue.argtypes = [pointer]
    foundation.CFEqual.argtypes = [pointer, pointer]
    foundation.CFEqual.restype = ctypes.c_ubyte
    return carbon, foundation


@contextlib.contextmanager
def plain_typing(wanted):
    """Keep an input method from swallowing keys. Herdr does this for one key after the prefix only."""
    if not wanted or sys.platform != "darwin":
        yield
        return
    import ctypes

    carbon, foundation = macos_frameworks()
    source_id = ctypes.c_void_p.in_dll(carbon, "kTISPropertyInputSourceID")
    before = carbon.TISCopyCurrentKeyboardInputSource()
    plain = carbon.TISCopyCurrentASCIICapableKeyboardLayoutInputSource()
    if not before or not plain or foundation.CFEqual(
        carbon.TISGetInputSourceProperty(before, source_id), carbon.TISGetInputSourceProperty(plain, source_id)
    ):
        yield
        return
    if carbon.TISSelectInputSource(plain) != 0:
        yield
        return
    try:
        yield
    finally:
        carbon.TISSelectInputSource(before)


def ascii_layout():
    """The macOS keyboard layout Herdr switches to after the prefix, as (name, enabled, enable).

    macOS refuses to switch to a layout that is not among the user's input sources, which is
    common with a Japanese input method, and Herdr then silently stays on the input method.
    """
    import ctypes

    pointer = ctypes.c_void_p
    carbon, foundation = macos_frameworks()
    foundation.CFStringGetCString.argtypes = [pointer, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32]
    source = carbon.TISCopyCurrentASCIICapableKeyboardLayoutInputSource()
    if not source:
        raise HomerowError("macOS has no plain keyboard layout to switch to")

    def value(name):
        return carbon.TISGetInputSourceProperty(source, pointer.in_dll(carbon, name))

    def enable():
        status = carbon.TISEnableInputSource(source)
        if status:
            raise HomerowError(f"macOS did not add the {name} keyboard layout (error {status})")

    buffer, utf8 = ctypes.create_string_buffer(256), 0x08000100
    foundation.CFStringGetCString(value("kTISPropertyLocalizedName"), buffer, len(buffer), utf8)
    name = buffer.value.decode()
    return name, bool(foundation.CFBooleanGetValue(value("kTISPropertyInputSourceIsEnabled"))), enable


# --- config.toml -----------------------------------------------------------


def parse_toml(text):
    try:
        import tomllib
    except ImportError:  # Python 3.9 and 3.10
        try:
            import tomli as tomllib
        except ImportError:
            try:
                from pip._vendor import tomli as tomllib
            except ImportError:
                raise HomerowError("setup needs Python 3.11+, or `pip install tomli`") from None
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise HomerowError(f"config is not valid TOML: {error}") from None


def as_list(value):
    return value if isinstance(value, list) else [value]


def prefix_keys(value):
    """Plain keys used by a binding: "prefix+q" -> q, "prefix+1..9" -> 1 to 9."""
    keys = set()
    for binding in as_list(value):
        if isinstance(binding, str) and binding.startswith("prefix+"):
            key = binding[len("prefix+") :]
            keys.update("123456789" if key == "1..9" else [key])
    return keys


def default_bindings():
    """Herdr's own defaults, read from the installed version instead of hard-coded."""
    section = re.search(r"^\[keys\]\n(.*?)^\[", herdr("--default-config").stdout, re.S | re.M)
    found = re.findall(r'^# (\w+) = "(prefix\+[^"]+)"', section.group(1), re.M) if section else []
    return {name: binding for name, binding in found if name != "key"}


def read_settings():
    path = plugin_config_dir() / "config.toml"
    if not path.exists():
        write_atomic(path, DEFAULT_CONFIG)
    # A config from before the move keys may have h, j, k and l set aside for something else.
    settings = {**parse_toml(DEFAULT_CONFIG), "move": "", **parse_toml(path.read_text(encoding="utf-8"))}
    used = settings["agents"] + settings["tabs"] + settings["move"]
    if len(settings["move"]) not in (0, len(MOVES)) or "q" in settings["move"]:
        raise HomerowError(f"{path}: move must be four keys other than q, or empty")
    if not re.fullmatch(r"[a-z0-9]*", used):
        raise HomerowError(f"{path}: keys must be a-z or 0-9")
    if len(set(used)) != len(used):
        raise HomerowError(f"{path}: every key can be used only once")
    for name in SINGLE_KEYS:
        others = [*used, *(settings[other] for other in SINGLE_KEYS if other != name)]
        if not re.fullmatch(r"[^\s\"\\+]*", settings[name]) or (settings[name] and settings[name] in others):
            raise HomerowError(f"{path}: {name} must be one key that nothing else here uses")
    if not re.fullmatch(r"(#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6})?", settings["label_color"]):
        raise HomerowError(f"{path}: label_color must look like #7aa2f7")
    if len(settings["agents"]) > MAX_AGENTS or len(settings["tabs"]) > MAX_TABS:
        raise HomerowError(f"{path}: at most {MAX_AGENTS} agent keys and {MAX_TABS} tab keys")
    return settings


def claimed_keys(keys):
    claimed = {}
    for name, value in keys.items():
        if name == "command":
            for command in as_list(value):
                claimed.update(dict.fromkeys(prefix_keys(command.get("key")), command.get("command", "")))
        elif name not in ("prefix", "indexed"):
            claimed.update(dict.fromkeys(prefix_keys(value), name))

    return claimed


def resolve_layout(settings, keys, defaults):
    """Decide who gets each key. The user's bindings win, then homerow, then Herdr's defaults."""
    claimed = claimed_keys(keys)
    layout, bindings, skipped = dict(settings), [], {}
    for kind, native in (("agents", "focus_agent"), ("tabs", "switch_tab")):
        kept = ""
        for key in settings[kind]:
            position = len(kept) + 1
            if claimed.get(key) == native and key == str(position):
                kept += key  # Herdr already jumps there with this key
            elif key in claimed:
                skipped[key] = claimed[key]
            else:
                kept += key
                bindings.append((key, f"{kind[:-1]}-{position}"))
        layout[kind] = kept
    for name, action in SINGLE_KEYS.items():
        key = settings[name]
        if key in claimed:
            skipped[key] = claimed[key]
            layout[name] = ""
        elif key:
            bindings.append((key, action))
    owned = {key: claimed[key] for key in settings["move"] if key in claimed}
    if owned:  # half of the keys would be of little use
        skipped.update(owned)
        layout["move"] = ""
    else:
        bindings += [(key, f"move-{move}") for key, move in zip(settings["move"], MOVES)]

    taken = {key for key, _ in bindings}
    moved = {}
    for name, binding in defaults.items():
        if name not in keys and prefix_keys(binding) & taken:
            target = binding.replace("prefix+", "prefix+alt+")
            free = not prefix_keys(target) & set(claimed)
            moved[name] = target if free else ""
    return layout, bindings, moved, skipped


def block(*lines):
    return "\n" + "\n".join((BLOCK_START, *lines, BLOCK_END))


def after_header(text, table):
    match = re.search(rf"^[ \t]*\[[ \t]*{re.escape(table)}[ \t]*\][ \t]*(?:#[^\r\n]*)?(?=\r?$)", text, re.M)
    return match.end() if match else None


def add_token(text, start, token):
    """Add the label to the array of rows that begins after `start`, next to the state icon."""
    match = re.compile(r'\s*\[(?:\s|#[^\n]*\n)*\[(\s*"state_icon")?').match(text, start)
    if not match:
        return text
    if match.group(1):
        token = ", " + token
    elif not re.compile(r"\s*\]").match(text, match.end()):
        token += ", "
    return text[: match.end()] + token + text[match.end() :]


def remove_homerow(text):
    return TOKEN.sub("", BLOCK.sub("", text))


def add_homerow(text, bindings, moved, color="", ime=False):
    rule = f'rules = [{{ starts_with = "{MARK}", fg = "{MARK_COLOR}" }}]'
    token = '{ token = "$homerow", bold = true, ' + (f'fg = "{color}", ' if color else "") + rule + " }"
    config = parse_toml(text)
    sidebar = config.get("ui", {}).get("sidebar", {}).get("agents", {})
    footer = []

    if ime and SWITCH_LAYOUT not in config.get("experimental", {}):
        start = after_header(text, "experimental")
        if start is None:
            footer += ["[experimental]", f"{SWITCH_LAYOUT} = true"]
        else:
            text = text[:start] + block(f"{SWITCH_LAYOUT} = true") + text[start:]

    # Per-agent rows replace the default rows, so they need the label too.
    start = after_header(text, "ui.sidebar.agents.rows_by_agent")
    for name in sidebar.get("rows_by_agent", {}) if start is not None else ():
        row = re.compile(rf'^[ \t]*"?{re.escape(name)}"?[ \t]*=', re.M).search(text, start)
        text = add_token(text, row.end(), token) if row else text

    start = after_header(text, "ui.sidebar.agents")
    default_rows = "rows = " + add_token(DEFAULT_ROWS, 0, token)
    if start is None:
        footer += ["[ui.sidebar.agents]", default_rows]
    elif "rows" in sidebar:
        row = re.compile(r"^[ \t]*rows[ \t]*=", re.M).search(text, start)
        text = add_token(text, row.end(), token) if row else text
    else:
        text = text[:start] + block(default_rows) + text[start:]

    relocated = [f'{name} = "{binding}"' for name, binding in moved.items()]
    start = after_header(text, "keys")
    if start is None:
        footer = ["[keys]", *relocated, *footer]
    elif relocated:
        text = text[:start] + block(*relocated) + text[start:]

    claimed = set(claimed_keys(config.get("keys", {}))) | {key for key, _ in bindings}
    for key, action in bindings:
        shortcut = f"prefix+{key}"
        # IME の切り替え前に確定した全角キーも受け取る。既存の割り当てを優先する。
        if ime and re.fullmatch(r"[a-z0-9/]", key):
            wide = chr(ord(key) + 0xFEE0)
            if wide not in claimed:
                shortcut = [shortcut, f"prefix+{wide}"]
        run = ['type = "plugin_action"', f'command = "{PLUGIN_ID}.{action}"']
        if action.startswith("move-"):
            # Herdr holds back what you type while a popup of this type opens. It would reach the
            # agent if an action opened the popup.
            command = f"exec python3 {shlex.quote(str(stable_script()))} move {action[len('move-'):]}"
            size = ['width = "100%"', 'height = "100%"']
            run = ['type = "popup"', f"command = {json.dumps(command, ensure_ascii=False)}", *size]
        footer += [
            "[[keys.command]]",
            f"key = {json.dumps(shortcut, ensure_ascii=False)}",
            *run,
            f'description = "{"homerow keys" if action == "help" else action.replace("-", " ")}"',
        ]
    if not footer:
        return text
    end = len(text) - text.endswith("\n")
    return text[:end] + block(*footer) + text[end:]


def diagnostics(text):
    with tempfile.TemporaryDirectory(prefix="homerow-") as directory:
        candidate = Path(directory) / "config.toml"
        candidate.write_text(text, encoding="utf-8")
        result = herdr("config", "check", HERDR_CONFIG_PATH=str(candidate))
    return set((result.stdout + result.stderr).splitlines()) - {"config: ok", "config: issues found"}


def shows_label(text):
    rows = parse_toml(text)["ui"]["sidebar"]["agents"]["rows"]
    return any(isinstance(item, dict) and item.get("token") == "$homerow" for row in rows for item in row)


def read_config(path):
    if not path.exists():
        return ""
    with open(path, encoding="utf-8", newline="") as stream:
        return stream.read()


def save_config(path, before, after):
    if after == before:
        return
    path = path.resolve()  # keep dotfile symlinks
    if path.exists():
        shutil.copy2(path, path.with_name(path.name + ".homerow-backup"))
    write_atomic(path, after)


def find_server():
    """Outside a pane, ask Herdr where its server listens. Returns False when none runs."""
    if not os.environ.get("HERDR_SOCKET_PATH"):
        status = json.loads(herdr("status", "server", "--json").stdout or "{}")
        if not status.get("running"):
            return False
        os.environ["HERDR_SOCKET_PATH"] = status["socket"]
    return True


def setup(dry_run=False):
    settings = read_settings()
    path = herdr_config_path()
    before = read_config(path)
    clean = remove_homerow(before)
    layout, bindings, moved, skipped = resolve_layout(
        settings, parse_toml(clean).get("keys", {}), default_bindings()
    )
    ime = settings["ime"] and sys.platform == "darwin"
    after = add_homerow(clean, bindings, moved, settings["label_color"], ime)
    problems = sorted(diagnostics(after) - diagnostics(clean))
    if problems or not shows_label(after):
        details = "\n  ".join(problems or ["could not add $homerow to ui.sidebar.agents.rows"])
        raise HomerowError(f"{path} was left unchanged:\n  {details}")

    for name in ("agents", "tabs", "move", *SINGLE_KEYS):
        print(f"{name:7} {layout[name]}")
    for name, binding in moved.items():
        print(f"moved   {name} -> {binding or '(unbound)'}")
    for key, owner in skipped.items():
        print(f"kept    prefix+{key} stays on your own binding: {owner}")
    enable_layout = None
    if ime and not parse_toml(after)["experimental"][SWITCH_LAYOUT]:
        layout["switch_input"] = False
        print(f"kept    {SWITCH_LAYOUT} = false, so automatic switching has no effect")
    elif ime:
        name, enabled, enable = ascii_layout()
        if not enabled:
            print(f"adding  the {name} keyboard layout to your macOS input sources")
            enable_layout = enable
    if dry_run:
        return
    if enable_layout:
        enable_layout()
    save_config(path, before, after)
    write_atomic(plugin_state_dir() / "layout.json", json.dumps(layout))
    refresh_link()
    print(f"wrote   {path}")
    if find_server():
        request("server.reload_config")
        sync()
        notify("homerow is on", f"prefix + {layout['agents']} for agents, prefix + {layout['tabs']} for tabs")
    else:
        print("Herdr is not running; labels appear the next time it starts")


def uninstall():
    layout = plugin_state_dir() / "layout.json"
    if layout.exists():
        layout.unlink()  # from here on, events no longer relabel anything
    if stable_script().is_symlink():
        stable_script().unlink()
    path = herdr_config_path()
    before = read_config(path)
    save_config(path, before, remove_homerow(before))
    print(f"cleaned {path}")
    if find_server():
        restore_labels()
        request("server.reload_config")
        notify("homerow is off", "Your key bindings and tab names are back")


def notify(title, body):
    attempt("notification.show", title=title, body=body)


def restore_labels():
    """Give every tab its own name back and clear the sidebar labels."""
    records = read_json(session_path(".tabs.json"), {})
    snapshot = request("session.snapshot")["snapshot"]
    positions = {}
    for tab in snapshot["tabs"]:
        position = positions[tab["workspace_id"]] = positions.get(tab["workspace_id"], 0) + 1
        name = own_name(tab["label"], position, records.get(tab["tab_id"])) or str(position)
        if tab["tab_id"] in records and name != tab["label"]:
            attempt("tab.rename", tab_id=tab["tab_id"], label=name)
    for pane in snapshot["panes"]:
        if "homerow" in pane.get("tokens", {}):
            attempt("pane.report_metadata", pane_id=pane["pane_id"], source=PLUGIN_ID, tokens={"homerow": None})
    for suffix in (".tabs.json", ".jumps", ".pending", ".lock", ".waiting.json", ".moving"):
        if session_path(suffix).exists():
            session_path(suffix).unlink()


# --- move ------------------------------------------------------------------

STYLE = re.compile(r"(\x1b\[[0-9;:]*m)")
CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
KEY = re.compile(r"\x1b[\[O][A-D]|\x1b\[[0-?]*[ -/]*[@-~]|.", re.S)
RESET, BOLD, DIM, REVERSE = "\x1b[0m", "\x1b[1m", "\x1b[2m", "\x1b[7m"


def step(snapshot, pane_id, move):
    """The pane one step away: the next agent in sidebar order, or the next tab of the workspace."""
    agents = [agent["pane_id"] for agent in snapshot["agents"]]
    tab_of = {pane["pane_id"]: pane["tab_id"] for pane in snapshot["panes"]}
    if pane_id not in tab_of:  # closed in the meantime
        return agents[0] if agents else pane_id
    tabs = [tab["tab_id"] for tab in snapshot["tabs"]]
    here, delta = tabs.index(tab_of[pane_id]), 1 if move.startswith("next") else -1

    if move.endswith("tab"):
        workspace = snapshot["tabs"][here]["workspace_id"]
        row = [tab["tab_id"] for tab in snapshot["tabs"] if tab["workspace_id"] == workspace]
        target = row[(row.index(tabs[here]) + delta) % len(row)]
        active = {layout["tab_id"]: layout["focused_pane_id"] for layout in snapshot["layouts"]}
        return pane_id if target == tabs[here] else active[target]

    if pane_id in agents:
        return agents[(agents.index(pane_id) + delta) % len(agents)]
    # Not on an agent: the closest one in that direction, starting with this tab.
    ahead = [agent for agent in agents[::delta] if (tabs.index(tab_of[agent]) - here) * delta >= 0]
    return (ahead or agents[::delta] or [pane_id])[0]


def cut(text, width):
    if text.isascii() or 2 * len(text) <= width:
        return text[:width]
    for position, character in enumerate(text):
        width -= cells(character)
        if width < 0:
            return text[:position]
    return text


def clip(text, width):
    """Cut styled text to a number of cells."""
    kept = []
    for part in STYLE.split(text):
        if not STYLE.fullmatch(part):
            part = cut(CONTROL.sub("", part), width)
            width -= len(part) if part.isascii() else cells(part)
        kept.append(part)
    return "".join(kept) + RESET


def move_screen(snapshot, pane_id, content, layout, columns, rows):
    """The popup, line by line: where this is, the end of that pane, and the keys."""
    tab_id = next((pane["tab_id"] for pane in snapshot["panes"] if pane["pane_id"] == pane_id), None)
    workspace = next((tab["workspace_id"] for tab in snapshot["tabs"] if tab["tab_id"] == tab_id), None)
    name = next((space["label"] for space in snapshot["workspaces"] if space["workspace_id"] == workspace), "")
    key = agent_labels(snapshot, layout).get(pane_id) or ""
    header = f"{BOLD} {key} {name} {RESET}"
    for tab in snapshot["tabs"]:
        if tab["workspace_id"] == workspace:
            header += f"{REVERSE if tab['tab_id'] == tab_id else DIM} {tab['label']} {RESET}"
    back, down, up, forth = layout["move"]
    keys = f"{down}/{up} agent   {back}/{forth} tab   esc go there   q stay where you were"

    height = max(1, rows - 2)
    lines = content.splitlines()[-height:]  # the end is where an agent asks and answers
    lines += [""] * (height - len(lines))
    return [clip(line, columns) for line in (header, *lines, f"{REVERSE} MOVE {RESET}  {keys}")][:rows]


def draw(snapshot, pane_id, layout):
    try:
        content = request("pane.read", pane_id=pane_id, source="visible", format="ansi")["read"]["text"]
    except HomerowError:  # closed in the meantime
        content = ""
    lines = move_screen(snapshot, pane_id, content, layout, *shutil.get_terminal_size())
    frame = "".join(f"\x1b[{row}H{line}\x1b[K" for row, line in enumerate(lines, 1))
    sys.stdout.write("\x1b[?25l\x1b[?7l" + frame)
    sys.stdout.flush()


def show(pane_id, layout):
    """Show a pane in the popup, and mark its agent in Herdr's own sidebar."""
    snapshot = request("session.snapshot")["snapshot"]
    write_atomic(session_path(".moving"), pane_id)
    draw(snapshot, pane_id, layout)
    write_labels(snapshot, agent_labels(snapshot, layout, pane_id))
    return snapshot


def choose(pane_id, layout):
    """Follow the keys until esc. Returns the pane to go to, or None to stay."""
    moves = dict(zip(layout["move"], MOVES))
    for letter, name in zip("DBAC", MOVES):  # arrow keys, in both forms terminals send
        moves[f"\x1b[{letter}"] = moves[f"\x1bO{letter}"] = name
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    while True:
        snapshot = show(pane_id, layout)
        if select.select([0], [], [], 1)[0]:
            data = os.read(0, 1024)
            if not data:
                return None
            for key in KEY.findall(decoder.decode(data)):
                # 移動中の英数字だけを扱い、ペインの通常入力には触れない。
                if layout["ime"] and re.fullmatch(r"[ａ-ｚ０-９]", key):
                    key = chr(ord(key) - 0xFEE0)
                if key in moves:
                    pane_id = step(snapshot, pane_id, moves[key])
                elif key in ("\x1b", "\r"):
                    return pane_id
                elif key in ("q", "\x03"):
                    return None


def move(first):
    """Pick a pane with the keys and go there at the end, so agents you only pass stay unseen."""
    layout = read_json(plugin_state_dir() / "layout.json", {})
    if not layout.get("move"):
        raise HomerowError("the move keys are off; run setup")
    for closed in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(closed, lambda *_: sys.exit(1))  # still gives the input method back
    saved = termios.tcgetattr(0)
    try:
        tty.setraw(0, termios.TCSANOW)  # the default would drop what you typed while this started
        with plain_typing(layout.get("switch_input", layout["ime"])):
            snapshot = request("session.snapshot")["snapshot"]
            start = snapshot["focused_pane_id"]
            target = choose(step(snapshot, start, first), layout)
    finally:
        termios.tcsetattr(0, termios.TCSADRAIN, saved)
        if session_path(".moving").exists():
            session_path(".moving").unlink()
        snapshot = request("session.snapshot")["snapshot"]
        write_labels(snapshot, agent_labels(snapshot, layout))
    if target not in (None, start):
        request("pane.focus", pane_id=target)


# --- help ------------------------------------------------------------------


def help_lines(layout, keys, columns):
    """One screen with homerow's keys and what else the config binds, except to Alt.

    Those are mostly the defaults that homerow moved out of the way. Herdr's own overview has them.
    """

    def shown(value):
        bindings = [binding for binding in as_list(value) if isinstance(binding, str) and binding]
        bindings = [binding for binding in bindings if "alt+" not in binding]
        return ", ".join(b[len("prefix+") :] if b.startswith("prefix+") else f"{b} (no prefix)" for b in bindings)

    lines = [f"Press {keys.get('prefix', 'ctrl+b')}, then:", ""]
    own = [
        (" ".join(layout["agents"]), "agents, in sidebar order"),
        (" ".join(layout["tabs"]), "tabs of this workspace"),
        (" ".join(layout.get("move", "")), "step through tabs and agents, esc to finish"),
        (layout.get("waiting"), "next agent waiting for you"),
        (layout.get("help"), "this overview"),
    ]
    own = [(key, meaning) for key, meaning in own if key]
    room = max((len(key) for key, _ in own), default=0)
    lines += [f"  {key:{room}}  {meaning}" for key, meaning in own]

    others = [
        (shown(value), name.replace("_", " "))
        for name, value in keys.items()
        if name not in ("prefix", "command", "indexed")
    ]
    for command in as_list(keys.get("command", [])):
        if PLUGIN_ID not in command.get("command", ""):
            others.append((shown(command.get("key")), command.get("description") or command.get("command", "")))
    others = [(key, meaning) for key, meaning in others if key]
    if others:
        lines += ["", "Set in your Herdr config:", ""]
        room = max(len(key) for key, _ in others)
        entries = [f"  {key:{room}}  {meaning}" for key, meaning in others]
        wide = max(map(cells, entries)) + 2
        rows = len(entries) if columns < 2 * wide else (len(entries) + 1) // 2
        for row in range(rows):
            lines.append("".join(entry + " " * (wide - cells(entry)) for entry in entries[row::rows]).rstrip())
    lines += ["", f"All other shortcuts: {shown(keys.get('help', 'prefix+?'))}"]
    return [truncate(line, columns) for line in lines]


def show_help():
    layout = read_json(plugin_state_dir() / "layout.json", None)
    if not layout:
        raise HomerowError("run setup first: herdr plugin action invoke sodeyama.homerow.setup")
    keys = parse_toml(read_config(herdr_config_path())).get("keys", {})
    if os.environ.get("HERDR_PLUGIN_ENTRYPOINT_ID"):
        page(lambda columns: help_lines(layout, keys, columns))
    else:
        print("\n".join(help_lines(layout, keys, shutil.get_terminal_size().columns)))


def page(render):
    """Show lines in a popup. j, k and the arrows scroll, any other key closes."""
    saved, first = termios.tcgetattr(0), 0
    try:
        tty.setcbreak(0)
        while True:
            columns, rows = shutil.get_terminal_size()
            lines = render(columns)
            first = max(0, min(first, len(lines) - rows))
            sys.stdout.write("\x1b[?25l\x1b[2J\x1b[H" + "\n".join(lines[first : first + rows]))
            sys.stdout.flush()
            step = {b"j": 1, b"\x1b[B": 1, b"\x1bOB": 1, b"k": -1, b"\x1b[A": -1, b"\x1bOA": -1}.get(os.read(0, 64))
            if not step:
                return
            first += step
    finally:
        termios.tcsetattr(0, termios.TCSADRAIN, saved)


def main(arguments):
    commands = {
        ("setup",): setup,
        ("setup", "--dry-run"): lambda: setup(dry_run=True),
        ("uninstall",): uninstall,
        ("sync",): sync,
        ("next",): go_to_next_waiting,
        **{("move", name): lambda name=name: move(name) for name in MOVES},
        ("help",): show_help,
    }
    command = commands.get(tuple(arguments))
    if not command:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        command()
    except (HomerowError, OSError) as error:
        print(f"homerow: {error}", file=sys.stderr)
        if arguments[0] == "setup" and os.environ.get("HERDR_PLUGIN_ACTION_ID"):
            notify("homerow setup failed", str(error))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
