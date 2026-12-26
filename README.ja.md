<div align="center">

[English](README.md) | **日本語**

<img src="assets/logo.svg" alt="homerow" width="470">

**[Herdr](https://herdr.dev) のすべてのエージェントとタブに、キーを 1 つずつ。**

[![test](https://github.com/sodeyama/herdr-homerow/actions/workflows/test.yml/badge.svg)](https://github.com/sodeyama/herdr-homerow/actions/workflows/test.yml)
![Herdr 0.9.5+](https://img.shields.io/badge/Herdr-0.9.5%2B-bb9af7)
![macOS and Linux](https://img.shields.io/badge/macOS%20%7C%20Linux-7aa2f7)
![no dependencies](https://img.shields.io/badge/dependencies-none-9ece6a)
[![MIT](https://img.shields.io/badge/license-MIT-e0af68)](LICENSE)

<img src="assets/demo/demo.gif" alt="ctrl+b のあとに文字を押すと、その文字が付いたエージェントやタブへ直接移動する" width="860">

<sub>本物の Herdr と homerow。エージェントだけが見本です。</sub>

</div>

Herdr は番号でエージェントやタブに移動できますが、届くのは最初の 9 個までで、どれが何番かは画面に出ません。十数個も動かしていると、行を数えることになります。

homerow は、それぞれの横に移動用のキーを表示します。サイドバーには `[a]`、タブバーには `q` のように出ます。プレフィックスに続けてそのキーを押せば、移動できます。

- **エージェント 21 個とタブ 9 個まで**、プレフィックスのあとの 1 キーで移動
- **`h` `j` `k` `l` で見て回る**。プレフィックスなしで次々に切り替え、止まった場所にだけ移ります
- **Space で、待っているエージェントへ移動**。質問があるものが先、終わったものがその次です
- **表示はいつも正しいまま**。開く、閉じる、動かす、名前を変えるのどれにも追従します
- **名前のないタブに名前が付く**。エージェントの題名か、フォルダ名を使います。worktree は見分けに必要な部分だけを出します（`my-long-repository-n…` ではなく `fix-login`）
- **自分のキー設定が優先**。homerow は空いているキーだけを使い、削除すると設定は元に戻ります
- **1 台なら標準の Herdr で動く**。SSH 接続先もまとめて選ぶには [0.9.5 用のクライアント](client/README.md) を使います

## 導入

Herdr 0.9.5 以降と Python 3.9 以降が必要です。Herdr の中で実行してください。

```sh
herdr plugin install sodeyama/herdr-homerow
herdr plugin action invoke sodeyama.homerow.setup
```

1 行目は、実行する内容を表示し、確認してから導入します。2 行目は、Herdr の設定のバックアップを隣に保存してから、キー設定を足します。

<details>
<summary><b>1 行で導入する</b></summary>

<br>

確認なしで、両方の手順を行います。

```sh
curl -fsSL https://raw.githubusercontent.com/sodeyama/herdr-homerow/main/install.sh | sh
```

</details>

<details>
<summary><b>更新</b></summary>

<br>

```sh
herdr plugin update sodeyama.homerow
herdr plugin action invoke sodeyama.homerow.setup
```

</details>

<details>
<summary><b>削除</b></summary>

<br>

この順に両方を実行します。1 行目で設定とタブ名を元に戻し、2 行目でプラグインを削除します。

```sh
herdr plugin action invoke sodeyama.homerow.uninstall
herdr plugin uninstall sodeyama.homerow
```

</details>

## キー

<div align="center">
<img src="assets/keyboard.svg" alt="数字の段、ホームの段、下の段はエージェント。上の文字の段はタブ。H・J・K・L はタブとエージェントを順に見て回る。C はこれまでどおり新しいタブ。Space は次に待っているエージェント。スラッシュはキーの一覧。" width="740">
</div>

どれも Herdr のプレフィックスに続けて押します。変えていなければ `ctrl+b` です。

`space` は、あなたを待っている次のエージェントへ移動します。もう一度押すと、その次へ進みます。質問があるエージェントが先で、見ていない間に終わったものがその次です。ほかに待っているものがなければ、その場に残ります。

### `h` `j` `k` `l` で見て回る

`prefix` `j` で次のエージェントが表示されます。そのあとは、プレフィックスなしでキーが効きます。

| | |
|---|---|
| `j` `k` | 次と前のエージェント |
| `l` `h` | 同じワークスペースの次と前のタブ |
| `esc` か `enter` | そこへ移動する |
| `q` | 移動せずに元の場所へ戻る |

矢印キーも使えます。通り過ぎるエージェントの画面が見え、サイドバーでは `▶` が付きますが、`esc` を押すまでは移動していません。通り過ぎただけなら、終わったエージェントは待っているもののまま残ります。

### キーの一覧

`/` は、ここにあるキーと、設定してあるほかのショートカットをまとめて表示します。Alt を使うものは省くので、`prefix` `?` で見てください。シェルからは `herdr plugin action invoke sodeyama.homerow.help` で同じ画面が開きます。

### Herdr のもとのショートカット

一部の文字は、Herdr がもともと使っています。それらは**同じ文字に Alt を足したキー**へ移ります。

| もと | 移動先 | |
|---|---|---|
| `prefix` `q` | `prefix` `alt+q` | detach |
| `prefix` `h` `j` `k` `l` | `prefix` `alt+h` `j` `k` `l` | ペインの移動 |
| `prefix` `x` | `prefix` `alt+x` | ペインを閉じる |
| `prefix` `z` | `prefix` `alt+z` | 拡大 |
| `prefix` `1`…`9` | `prefix` `alt+1`…`9` | 番号でタブへ移動 |

`b`・`e`・`g`・`n`・`o`・`p`・`r`・`s`・`v`・`w` も同じです。setup は、移したショートカットをすべて表示します。もとのまま残したいものがあれば、下の設定で homerow が使うキーを減らしてください。

> [!IMPORTANT]
> macOS では、移したショートカットを使うために、ターミナルが Option を Alt として送る必要があります。Ghostty は `macos-option-as-alt = true`、iTerm2 は Settings > Profiles > Keys で Option キーを `+Esc` にします。

## 設定

`herdr plugin config-dir sodeyama.homerow` で表示されるフォルダの `config.toml` に書きます。

```toml
# エージェントのキー。サイドバーの順に割り当てます。
agents = "123456789asdfgzxvbnmp"

# いまのワークスペースのタブのキー。左から順に割り当てます。
tabs = "qwertyuio"

# 見て回るキー。順に、前のタブ、次のエージェント、前のエージェント、次のタブ。空にすると無効です。
move = "hjkl"

# 待っている次のエージェントへ移動するキー。空にすると無効です。
waiting = "space"

# キーの一覧を出すキー。空にすると無効です。
help = "/"

# 名前のないタブに、エージェントの題名かフォルダ名を付けます。
name_tabs = true

# 自動で付けるタブ名の長さ。半角の文字数で、全角は 2 文字分です。
tab_name_width = 20

# サイドバーの文字の色。空にするとテーマに合わせます。
label_color = "#e0af68"

# macOS: 日本語・中国語・韓国語の入力中でも、キーが効くようにします。
ime = false
```

変えたあとは、setup をもう一度実行します。`move` ができる前の設定ファイルでは、書き足すまで見て回る機能は無効です。足すときは、先に `agents` から同じ文字を外してください。

**ペイン移動の `h` `j` `k` `l` と、拡大・分割・閉じるを残す:**

```toml
agents = "123456789asdfg"
move = ""
```

**数字以外の Herdr のショートカットをすべて残す。** タブにはキーが付きません:

```toml
agents = "123456789adfimtuy"
tabs = ""
move = ""
```

### macOS で日本語を入力しているとき

プラグイン設定で `ime = true` にして setup をもう一度実行すると、英数への切り替え直後に全角で届いた数字・英小文字・`／` でも移動できます。たとえば `prefix` `２` は `prefix` `2` と同じです。すでに割り当てた全角キーはそのまま残します。IME が変換中で端末に渡していない文字は受け取れません。

Herdr はプレフィックスのあとだけ英数の配列に切り替え、終わったら戻します。見て回っている間は英数の配列を保ちます。setup は Herdr の `switch_ascii_input_source_in_prefix` を有効にし、足りない配列（通常は ABC）を追加します。明示的に `false` にしてある場合は自動切り替えを行いません。

追加した配列は、homerow を削除しても残ります。消すときは、システム設定 > キーボード > 入力ソースから操作してください。

## しくみ

```text
 Herdr で何かが変わる ──▶ homerow.py ──▶ サイドバーに [a]、タブバーに q
                               │
                               ▼
                          移動先の対応表
                               │
 prefix + a ──▶ hop.sh ────────┴──▶ そのエージェントへ移動
```

エージェント・タブ・ワークスペースが変わると、Herdr が `homerow.py` を動かします。`homerow.py` は表示を付け直し、どのキーがどこへ行くかを保存します。キーを押すと、小さなシェルスクリプトの `hop.sh` がその対応表を読むので、移動先は必ず表示と一致します。M シリーズの Mac では、1 回の移動が約 20 ミリ秒でした。`space` だけは対応表を使わず、その時点で待っているエージェントを Herdr に聞きます。`h` `j` `k` `l` は、ほかのペインを読んで見せる小窓を開きます。Herdr のフォーカスが変わるのは、小窓を抜けるときだけです。

標準版では Herdr の公開プラグイン API を使います。

### SSH で接続したマシンを含める

[0.9.5 用のクライアント](client/README.md) は手元のキーをオンラインの行に上から順に割り当てます。接続先にも同じペイン ID がある場合は、マシンとペインの両方で区別します。数字・文字の直接移動、`j` と `k` の巡回、`space` の応答待ち移動がマシンをまたぎます。`h` と `l` はプレビュー先のワークスペース内でタブを選びます。連打はクライアントが受け取り、`esc` か `enter` で決定するまでフォーカスを変えません。接続先にプラグインを入れる必要はありません。

リモートでも `/` で手元のキー一覧を開けます。[Reach の接続先用プラグイン](client/README.md#リモートで使えるショートカット)を追加すると、`,` で接続先のセッション一覧を表示し、`.` で Web リンクを手元で開いたり、接続先のファイルを読んだりできます。

## 知っておくとよいこと

- **タブの文字は、本当のタブ名です。** プラグインがタブバーに文字を出す方法がほかにないため、`logs` は `w logs` になります。タブを名前で探すスクリプトからも、そう見えます。削除すると名前は元に戻ります。名前を付けていなかったタブには、番号が名前として残ります。
- **中身の分からない題名は使いません。** 分岐した Claude Code のセッションは古い依頼文が題名に残り、コマンド行をそのまま題名にするエージェントもあります。そうしたタブにはフォルダ名を付けます。
- **タブ名を変えるほかのプラグインとは併用しないでください。** 互いに上書きし合います。タブ名に触らせたくないときは、`tabs = ""` と `name_tabs = false` にします。エージェントのキーは残ります。
- **1 台ではキーは "spaces" 順です。** 複数マシン用クライアントで接続先があるときは、並べ替えや切断に合わせてラベルと移動先が一緒に変わります。リモートのタブの文字は手元だけに表示します。
- **エージェントの題名の変化**は、作業の完了やタブの切り替えなど、次の出来事のときにタブバーへ反映されます。

## 開発

```sh
git clone https://github.com/sodeyama/herdr-homerow
cd herdr-homerow
herdr plugin link .   # 手元のコピーを使います
tests/run.sh          # 単体テストのあと、使い捨ての環境で本物の Herdr を動かします
```

テストは、手元の Herdr の設定やセッションに触れません。別の Herdr で試すときは `HERDR_BIN` で指定します。デモの録り直しは [`assets/demo`](assets/demo) を見てください。

## ライセンス

[MIT](LICENSE)。homerow は有志が作ったプラグインで、Herdr の公式のものではありません。
