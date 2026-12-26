"""接続先のファイルを同じ接続先で読む。ローカルの同名ファイルや開くプログラムには渡さない。"""
from itertools import islice
import os
from pathlib import Path
import shutil
import stat
import unicodedata

import host
import links
import reach
from terminal import BOLD, DIM, Terminal, choose, clean, fit, wrap

LIMIT = 512 * 1024


def preview(path):
    if path.is_dir():
        return sorted(item.name for item in islice(path.iterdir(), 1000))
    if not path.is_file():
        return ["Only regular files can be previewed."]
    with open(path, "rb", opener=lambda name, flags: os.open(name, flags | os.O_NONBLOCK)) as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            return ["Only regular files can be previewed."]
        data = stream.read(LIMIT + 1)
    if b"\x00" in data:
        return ["Binary file · preview unavailable"]
    lines = data[:LIMIT].decode("utf-8", errors="replace").splitlines()
    if len(data) > LIMIT:
        lines.append("… preview truncated at 512 KiB")
    return lines


def view(terminal, path):
    lines = ["".join(c for c in line.expandtabs(4) if c.isprintable()) for line in preview(path)]
    first, width = 0, None
    while True:
        columns, rows = shutil.get_terminal_size()
        if width != columns:
            width = columns
            text = [row for line in lines for row in wrap(line, 0, columns)[0]]
        room = max(1, rows - 2)
        first = min(max(0, first), max(0, len(text) - room))
        terminal.draw([(fit(clean(str(path)), columns), BOLD),
                       (fit("j/k scroll · space page · esc close", columns), DIM),
                       *((row, "0") for row in text[first:first + room])])
        name, value = terminal.key()
        key = unicodedata.normalize("NFKC", value)
        if name == "cancel" or key == "q":
            return
        first += {"up": -1, "down": 1, "j": 1, "k": -1, " ": room}.get(key or name, 0)


def open_files(pane_id):
    snapshot = host.get_snapshot()
    pane = next((p for p in snapshot["panes"] if p["pane_id"] == pane_id), None)
    if not pane:
        raise host.ReachError("The selected pane is gone.")
    folder = host.folder_of(pane)
    columns = next((p["rect"]["width"] for layout in snapshot["layouts"]
                    for p in layout["panes"] if p["pane_id"] == pane_id), 80)
    screen = host.request("pane.read", pane_id=pane_id, source="visible")
    found = links.find(screen.get("read", screen)["text"], folder, columns)
    paths = [target for kind, target, _ in found if kind == "file"]
    items = [dict(key=reach.LINK_KEYS[i:i+1], label=clean(reach.shorten_path(path, folder)),
                  note="", path=path) for i, path in enumerate(paths)]
    with Terminal() as terminal:
        heading = "Remote files" if items else "No link or file on this screen"
        item = choose(terminal, heading, items, hint="enter preview · esc close")
        if item:
            view(terminal, Path(item["path"]))
