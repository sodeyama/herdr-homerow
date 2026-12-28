<div align="center">

[English](README.md) | **日本語**

<img src="assets/logo.svg" alt="homerow" width="470">

**[Herdr](https://herdr.dev) で、エージェントやタブに表示されたキーを押して移動。**

[![test](https://github.com/sodeyama/herdr-homerow/actions/workflows/test.yml/badge.svg)](https://github.com/sodeyama/herdr-homerow/actions/workflows/test.yml)
![Herdr 0.9.5+](https://img.shields.io/badge/Herdr-0.9.5%2B-bb9af7)
![macOS and Linux](https://img.shields.io/badge/macOS%20%7C%20Linux-7aa2f7)
![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-9ece6a)
[![MIT](https://img.shields.io/badge/license-MIT-e0af68)](LICENSE)

<img src="assets/demo/demo.gif" alt="j と k で接続先のエージェントを往復し、Enter で移動。Ctrl+B → w でログを開き、h と l でタブを往復。Ctrl+B → . から Tab でファイル一覧に切り替え、report.md を読む" width="860">

<sub>複数マシン用クライアントと Reach を使用。Herdr を 2 つ起動し、SSH 接続とエージェントを模擬しています。</sub>

</div>

動画のサイドバーで `release` に付いているキーは `[a]` です。`Ctrl+B` に続けて `a` を押すと、10 番目のエージェントにも直接移動できます。タブバーの `w logs` なら `Ctrl+B` → `w` です。

- **画面を見てから選ぶ**には `Ctrl+B` → `j`。続けて `j` / `k` でエージェント、`h` / `l` でタブを見て回り、`Enter` で移動します。
- **画面に出たリンクやファイルを開く**には [Reach](#reach-で接続先のエージェントやファイルを開く) で `Ctrl+B` → `.`。動画では `Tab` で URL 一覧からファイル一覧に切り替え、`a` で `report.md` を読みます。
- **返事が必要なものを探す**には `Ctrl+B` → `Space`。質問待ちを優先し、次に未確認の完了分へ移動します。
- **キーを確認する**には `Ctrl+B` → `/`。macOS で日本語入力中に使うには [IME の設定](#macos-で日本語を入力しているとき) を参照してください。

標準の Herdr とプラグインで 1 台の中を移動できます。動画のように手元と SSH 接続先をまとめて選ぶには、[複数マシン用クライアント](#ssh-接続先もまとめて選ぶ) を追加します。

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

図は初期設定です。Herdr のプレフィックス（既定は `Ctrl+B`）に続けて押します。エージェントはサイドバーの順に 21 個、タブは左から 9 個にキーが付きます。自分で割り当てたキーは優先されるので、実際の表示に従ってください。

`space` は、あなたを待っている次のエージェントへ移動します。もう一度押すと、その次へ進みます。質問があるエージェントが先で、見ていない間に終わったものがその次です。ほかに待っているものがなければ、その場に残ります。

### `h` `j` `k` `l` で見て回る

`prefix` `j` で次のエージェントが表示されます。そのあとは、プレフィックスなしでキーが効きます。

| キー | 操作 |
|---|---|
| `j` `k` | 次と前のエージェント |
| `l` `h` | 同じワークスペースの次と前のタブ |
| `esc` か `enter` | そこへ移動する |
| `q` か `Ctrl+C` | 移動せずに元の場所へ戻る |

矢印キーも使えます。通り過ぎるエージェントの画面が見え、サイドバーでは `▶` が付きます。移動先を決めるまで、入力先は元のペインのままです。通り過ぎただけなら、終わったエージェントは待っているもののまま残ります。

### キーの一覧

`/` は、ここにあるキーと、設定してあるほかのショートカットをまとめて表示します。Alt を使うものは省くので、`prefix` `?` で見てください。シェルからは `herdr plugin action invoke sodeyama.homerow.help` で同じ画面が開きます。

### Herdr のもとのショートカット

Herdr の標準ショートカットと重なる場合、元の操作は **同じ文字に Alt を足したキー** に移ります。移動先も使用中なら、元の操作にはキーが付きません。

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

## SSH 接続先もまとめて選ぶ

1. 手元で上の導入手順を済ませ、[Herdr 0.9.5 用クライアントをビルド](client/README.md#ビルドと確認)します。通常のプラグイン更新ではクライアントの変更は入りません。
2. 手元の Herdr を detach し、ビルドしたクライアントで同じセッションに接続し直します。実行中のペインを残すため、サーバーは停止しません。
3. 手元のキー設定を使い、サイドバーでオンラインの接続先にもキーが続いていることを確認します。

冒頭の動画では、手元の `[6] docs` から `Ctrl+B` → `j` で接続先の `[7] search` をプレビューします。`j` で `[8] analytics` に進み、`k` で `search` に戻ります。`j` → `Enter` で初めて入力先が `analytics` に変わります。

`Ctrl+B` → `w` でログタブに直接移動したら、`Ctrl+B` → `h` で前のタブをプレビューできます。続けて `l` でログ、`h` で元のエージェントを表示し、`Enter` で決定します。

**移動とキー一覧には、接続先にプラグインを追加する必要はありません。** リモートを選択中でも `Ctrl+B` → `/` で手元のキー一覧が開きます。全角の `／` と `・` も使えます。

### Reach で接続先のエージェントやファイルを開く

手元の [Reach](https://github.com/sodeyama/herdr-reach) に次のキーを割り当てた例です。プレフィックスに続けて押します。Web リンクは手元のブラウザーで開けます。ファイルの表示やエージェントの操作には [接続先用プラグインの登録](client/README.md#接続先への追加設定) が必要です。

| キー | 操作 |
|---|---|
| `,` / `，` / `、` | 接続先のエージェント一覧を開く。サイドバーと同じキーで移動し、`Tab` で返信を書く |
| `.` / `．` / `。` | 選択中のペインにある URL を開く。`Tab` でファイル一覧へ。URL がなければ直接ファイル一覧を開く |
| `m` / `ｍ` | 接続先の Claude Code セッションを選び、compact を実行する |
| `0` / `０` | 接続先で新しい依頼を作成する |

<img src="assets/demo/reach.gif" alt="模擬接続先で Ctrl+B → コンマから一覧を開き、8 で analytics を選択。Ctrl+B → ピリオドから report.md を読み取り専用で表示し、手元のキー一覧を確認" width="860">

動画では `Ctrl+B` → `,` で一覧を開き、`8` で `analytics` に移動します。画面にある `report.md` を読むには `Ctrl+B` → `.` → `a`。接続先に読み取り専用のプレビューが開き、`Esc` で閉じられます。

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
label_color = ""

# macOS: 日本語・中国語・韓国語の入力中でも、キーが効くようにします。
ime = false
```

変えたあとは、setup をもう一度実行します。キーは英小文字と数字を重複なく使い、エージェント用に最大 30 個、タブ用に最大 12 個まで指定できます。`move` ができる前の設定ファイルでは、書き足すまで見て回る機能は無効です。足すときは、先に `agents` から同じ文字を外してください。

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

## 1 台でのしくみ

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

## 知っておくとよいこと

- **タブの文字は、本当のタブ名です。** プラグインがタブバーに文字を出す方法がほかにないため、`logs` は `w logs` になります。タブを名前で探すスクリプトからも、そう見えます。削除すると名前は元に戻ります。名前を付けていなかったタブには、番号が名前として残ります。
- **名前のないタブにはエージェントの題名を使います。** 分岐した Claude Code の古い題名やコマンド行しかないときは、フォルダ名を使います。たとえば `api` の worktree `api-fix-login` は `fix-login` と表示します。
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

テストは、手元の Herdr の設定やセッションに触れません。別の Herdr で試すときは `HERDR_BIN` で指定します。デモの録り直しは [収録手順](assets/demo/README.md) を見てください。

## ライセンス

[MIT](LICENSE)。homerow は有志が作ったプラグインで、Herdr の公式のものではありません。
