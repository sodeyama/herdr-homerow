"""record.py の出力を再生し、下部に操作キーと説明を表示する。"""

import json
import re
import sys
import time

GOLD, BOLD, RESET = "\033[38;2;224;175;104m", "\033[1m", "\033[0m"
CAP = "\033[48;2;65;72;104m\033[38;2;255;255;255m\033[1m"
INCOMPLETE = re.compile(r"\033(?:\[[0-?]*[ -/]*|\][^\007\033]*(?:\033)?)?\Z")


def caption(text):
    keys, title = text
    labels = " ".join(f"{CAP} {key} {RESET}" for key in keys.split())
    return f"{GOLD}{BOLD}homerow{RESET}   {labels}  \033[38;2;192;202;245m{BOLD}{title}{RESET}"


def main(path):
    recording = json.load(open(path))
    row, current = recording["rows"] + 2, ""
    sys.stdout.write("\033[?1049h\033[?25l\033[2J")
    begin = time.monotonic()
    pending = ""
    for moment, output, text in recording["frames"]:
        time.sleep(max(0, moment - (time.monotonic() - begin)))
        current = caption(text) if text else current
        # PTY の読み取り境界で分割された制御列の途中に字幕を挿入しない。
        output, pending = pending + output, ""
        if tail := INCOMPLETE.search(output):
            output, pending = output[:tail.start()], tail.group()
        # 再生時はカーソルやマウスの設定を変えず、端末への問い合わせも取り除く。
        output = re.sub(r"\033\](?:[^\007\033])*(?:\007|\033\\)", "", output)
        output = re.sub(r"\033\[(?:\?[\d;]*[hlu]|[>=]?\d*c|\d*n|[<>=][\d;]*u)", "", output)
        sys.stdout.write(output + f"\0337\033[{row};1H\033[0m\033[2K  {current}\0338")
        sys.stdout.flush()
    time.sleep(max(0, recording["length"] - (time.monotonic() - begin)) + 5)


main(sys.argv[1])
