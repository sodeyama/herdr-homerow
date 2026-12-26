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
