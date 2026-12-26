"""検証した Herdr の公式ソースに、このディレクトリのクライアント差分を適用する。"""

import argparse
import hashlib
import io
from pathlib import Path
import shutil
import subprocess
import tarfile
import urllib.request

HERE = Path(__file__).resolve().parent
VERSION = "0.9.5"
URL = f"https://codeload.github.com/herdrdev/herdr/tar.gz/refs/tags/v{VERSION}"
SHA256 = "a2486b09a8153630f6a19e72606ba1c961a6194bce13c09cba67ccce5e4252de"


def prepare(directory, archive):
    if archive:
        data = archive.read_bytes()
    else:
        with urllib.request.urlopen(URL, timeout=60) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise SystemExit("Herdr ソースの SHA-256 が一致しません")
    source = directory.resolve() / f"herdr-{VERSION}"
    # 作業中のツリーには上書きしない。
    source.mkdir(parents=True, exist_ok=False)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as bundle:
        bundle.extractall(source.parent, filter="data")
    patch = HERE / f"herdr-{VERSION}.patch"
    subprocess.run(["git", "apply", "--check", patch], cwd=source, check=True)
    subprocess.run(["git", "apply", patch], cwd=source, check=True)
    shell = source / "src/client/shell"
    if "mod homerow;" not in (shell.parent / "shell.rs").read_text():
        raise SystemExit("パッチを適用できませんでした。Git 作業ツリーの外を指定してください")
    shutil.copyfile(HERE / "homerow.rs", shell / "homerow.rs")
    (shell / "homerow").mkdir()
    for path in (HERE / "homerow").glob("*.rs"):
        shutil.copyfile(path, shell / "homerow" / path.name)
    return source


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="ソースを展開する Git 作業ツリー外のディレクトリ")
    parser.add_argument("--archive", type=Path, help="ダウンロード済みの公式 tar.gz を使用")
    args = parser.parse_args()
    print(prepare(args.directory, args.archive))
