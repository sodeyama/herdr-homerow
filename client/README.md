# 複数マシン用の Herdr 0.9.5 クライアント

この差分は、手元の Herdr が表示しているマシンの一覧とキー入力を扱います。サーバーの通信形式は変わりません。通常のプラグイン導入だけでは、この差分は入りません。

## ビルドと確認

Git、Python 3.12 以降、Rust 1.96.1、Zig 0.16.0 を使います。リポジトリのルートで実行します。

```sh
work=$(mktemp -d)
src=$(python3 client/prepare.py "$work") &&
  (cd "$src" && cargo build --release --locked --bin herdr) &&
  export HERDR_BIN="$src/target/release/herdr" &&
  "$HERDR_BIN" config check &&
  tests/run.sh &&
  python3 client/test_machines.py
```

`CARGO_TARGET_DIR` を指定している場合はその下の `release/herdr` を使います。テストは専用の一時ホームを使い、SSH は別のテスト用 Herdr に接続します。異なる組み合わせを試すには `HERDR_SERVER_BIN` に手元の公式版、`HERDR_REMOTE_BIN` に接続先役の公式版の絶対パスを指定します。Mac では入力ソースの切り替えをテスト中だけ無効にして全角入力を送ります。

`prepare.py` は [Herdr v0.9.5](https://github.com/herdrdev/herdr/tree/v0.9.5) の配布ソースの SHA-256 を照合し、空の作業先に差分を適用します。ダウンロード済みの公式 tar.gz には `--archive <path>` を指定できます。別のバージョンへはそのまま適用できません。

## 使い方

1. 手元の [homerow](../README.ja.md) の設定で使うキーを選び、プラグインの setup を実行します。
2. 開いている Herdr を detach して、同じ端末で `"$HERDR_BIN"` を実行します。名前付きセッションなら同じ `--session` を付けます。サーバーを停止すると実行中のペインが終了するので、クライアントだけを接続し直してください。
3. サイドバーでオンラインの接続先にもキーが続いていれば有効です。`j` と `k` で選び、`esc` か `enter` で移動します。`q` または `Ctrl+C` で取り消します。

移動キーは手元の設定から読み取ります。リモートのプレビューには、登録済みの接続先に対する Herdr の SSH API を使います。読み取れないときは `Preview unavailable` と表示します。サイドバーのキーや矢印の表示のためにリモートのメタデータやタブ名を書き換えることはありません。

元に戻すときは detach して公式版で接続します。公式の `herdr update` で実行ファイルを上書きするとクライアントの差分は外れます。更新時はサーバーのバージョンと互換性を確認してください。

## リモートで使えるショートカット

手元のキー設定を使う場合、接続先を選んだまま次の操作ができます。表のキーは prefix に続けて押す例です。`/` は homerow、残りは手元の [Reach](https://github.com/sodeyama/herdr-reach) に割り当てたキーに従います。IME で変換中の文字は、確定して端末に届いた時点で認識します。

| キー | 操作 |
| --- | --- |
| `/` `／` `・` | 手元のキー一覧を表示。`j` と `k` でスクロール |
| `,` `，` `、` | 接続先のエージェント一覧。サイドバーと同じキーで移動し、Tab で返事を書く |
| `.` `．` `。` | 選択ペインの Web リンクを手元のブラウザーで開く。Tab で接続先のファイル一覧へ |
| `m` `ｍ` | 接続先の Claude Code セッションを選んで compact |
| `0` `０` | 接続先のエージェントに新しい依頼を作る |

一覧は Esc で閉じます。Web リンクは HTTP と HTTPS が対象です。リンクがなければ直接ファイル一覧を開きます。ファイルの内容は接続先で読み取り専用表示します。テキストは先頭 512 KiB、ディレクトリは最大 1,000 件です。

### 接続先への追加設定

移動、キー一覧、Web リンクの選択は手元だけで動作します。エージェントの操作とファイルの表示には、対象マシンに専用プラグインを一度登録します。Herdr 0.9.3 と 0.9.5 で使えるポップアップ API を利用します。

1. 手元で Reach 0.1.0 のソースを用意し、homerow のルートから次を実行します。`prepare_remote.py` はプラグインのコードとライセンスだけを新しいディレクトリにまとめます。

   ```sh
   work=$(mktemp -d)
   python3 client/prepare_remote.py ../herdr-reach "$work/homerow-remote"
   HERDR_REACH_DIR="$PWD/../herdr-reach" python3 client/test_machines.py
   ```

2. `$work/homerow-remote` を接続先のユーザー専用の永続ディレクトリにコピーします。たとえば `~/.local/share/homerow-remote` に置いた場合、接続先で次を実行します。

   ```sh
   herdr plugin link "$HOME/.local/share/homerow-remote"
   herdr plugin list
   ```

3. 接続先で `sodeyama.homerow.remote` が `enabled` になり、手元で接続先を選択して一覧が開けば完了です。サーバーの再起動は不要です。解除は接続先で `herdr plugin unlink sodeyama.homerow.remote` を実行します。

キーを押すと、選択中の接続先だけにペイン ID とそのマシンのキー対応を渡します。ログの読み取りや新規依頼は接続先のユーザー権限で行います。Reach の追加設定は接続先の `herdr plugin config-dir sodeyama.homerow.remote` で確認したディレクトリに置きます。
