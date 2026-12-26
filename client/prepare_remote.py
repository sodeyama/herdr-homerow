"""Reach の実行に必要な公開ファイルだけを、接続先用のプラグインにまとめる。"""
import argparse
from pathlib import Path
import shutil
import tomllib

ROOT = Path(__file__).resolve().parent
MODULES = ("compact", "delegate", "host", "links", "reach", "status", "terminal")


def prepare(reach, destination):
    plugin = tomllib.loads((reach / "herdr-plugin.toml").read_text(encoding="utf-8"))
    if (plugin["id"], plugin["version"]) != ("sodeyama.reach", "0.1.0"):
        raise ValueError("sodeyama.reach 0.1.0 を指定してください")
    files = {f"{name}.py": reach / f"{name}.py" for name in MODULES}
    files.update({"LICENSE.reach": reach / "LICENSE", "LICENSE": ROOT.parent / "LICENSE"})
    for name in ("herdr-plugin.toml", "popup.py", "files.py"):
        files[name] = ROOT / "remote" / name
    for source in files.values():
        if not source.is_file() or source.is_symlink():
            raise ValueError(f"通常のファイルではありません {source}")
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name, source in files.items():
        shutil.copyfile(source, destination / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reach", type=Path, help="手元の herdr-reach のソース")
    parser.add_argument("destination", type=Path, help="新しく作るディレクトリ")
    args = parser.parse_args()
    prepare(args.reach, args.destination)
