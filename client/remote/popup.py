"""選択中の接続先でのみ Reach を実行する。キーは表示用のコピーに反映する。"""
import json
import os
import re
import sys

import host
import reach


def local_snapshot():
    snapshot = host.get_snapshot()
    labels = json.loads(os.environ.get("HOMEROW_LABELS", "{}"))
    for pane in snapshot["panes"]:
        key = labels.get(pane["pane_id"], "")
        if re.fullmatch(r"\[[A-Za-z0-9]\]", key):
            pane["tokens"] = {**(pane.get("tokens") or {}), "homerow": key}
    return snapshot


def main():
    # ポップアップを開くまでにフォーカスが移っていたら処理しない。
    expected = os.environ.get("HOMEROW_PANE")
    if not expected or expected != host.here():
        host.notify("homerow", "The selected pane changed. Please try again.")
        return 1
    action = os.environ["HERDR_PLUGIN_ENTRYPOINT_ID"]
    if action == "files":
        from files import open_files

        try:
            open_files(expected)
        except (OSError, host.ReachError) as error:
            host.notify("homerow", str(error))
            return 1
        return 0
    if action not in ("say", "compact", "delegate"):
        return 2
    reach.get_snapshot = local_snapshot
    return reach.main([action])


if __name__ == "__main__":
    sys.exit(main())
