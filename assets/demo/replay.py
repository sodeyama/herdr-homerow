"""Play a recording from record.py, with the pressed keys written below the screen."""

import json
import re
import sys
import time

PURPLE, DIM, BOLD, RESET = "\033[38;2;187;154;247m", "\033[38;2;120;130;170m", "\033[1m", "\033[0m"
CAP = "\033[48;2;65;72;104m\033[38;2;255;255;255m\033[1m"


def caption(text):
    kind, _, rest = text.partition(" ")
    if kind == "key":
        key, target = rest.split(" ", 1)
        return f"{CAP} ctrl+b {RESET} {CAP} {key} {RESET}  {PURPLE}→{RESET}  {BOLD}{target}{RESET}"
    return {
        "before": f"{DIM}plain Herdr: 12 agents, keys for the first 9 at most, nothing on screen says which{RESET}",
        "setup": f"{BOLD}herdr plugin action invoke sodeyama.homerow.setup{RESET}",
        "end": f"{DIM}every agent and every tab, one key after the prefix{RESET}",
    }[kind]


def main(path):
    recording = json.load(open(path))
    row, current = recording["rows"] + 2, ""
    sys.stdout.write("\033[?1049h\033[?25l\033[2J")
    begin = time.monotonic()
    for moment, output, text in recording["frames"]:
        time.sleep(max(0, moment - (time.monotonic() - begin)))
        current = caption(text) if text else current
        # Keep the replay inert: no cursor or mouse modes, no questions to the terminal.
        output = re.sub(r"\033\](?:[^\007\033])*(?:\007|\033\\)", "", output)
        output = re.sub(r"\033\[(?:\?[\d;]*[hlu]|[>=]?\d*c|\d*n|[<>=][\d;]*u)", "", output)
        sys.stdout.write(output + f"\0337\033[{row};1H\033[0m\033[2K  {current}\0338")
        sys.stdout.flush()
    time.sleep(max(0, recording["length"] - (time.monotonic() - begin)) + 5)


main(sys.argv[1])
