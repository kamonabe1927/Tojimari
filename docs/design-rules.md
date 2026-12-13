# 設計ルール

`tojimari/` のコードの作りについての決まり。R1〜R10 の 10 個だけで、ほかのルールはここに足さない。
番号はこの文書の中だけのもので、ほかの文書に出てくる番号とは関係ない。

## 使い方

- 編集の前: 触るファイルが、各ルールの「対象」に入るかを見る。入るルールの「禁止すること」をしない
- 編集の後: 差分を各ルールの「禁止すること」と照らす。当てはまるものがあれば、「例外」に入るかを確かめる。入らなければ直す
- どのルールの例外にも入らないが、どうしても必要なときは、編集を進めずに止まって聞く。この文書を自分で書き換えない

モジュールの分け方（ルールの中で使う呼び名）:

| 呼び名 | モジュール |
|---|---|
| 実行部 | `runner` |
| 解析のモジュール | `packages`、`processes`、`history`、`notices`、`rpmver`、`staleness` |
| 出力のモジュール | `table`、`jsonout`、`display` |
| 組み立てと入口 | `check`、`cli`、`__main__`、`__init__` |

---

## R1. 外部コマンドの実行と OS への問い合わせは `runner.py` だけで行う

- 対象: `tojimari/` の `runner.py` 以外のすべてのモジュール
- 禁止すること:
  - `subprocess` を import する、または使う
  - `sqlite3` を import する、または使う
  - ファイルを `open` する（読み取りだけでも）
  - `/proc` の下を読む（`open`、`os.readlink`、`os.stat`、`os.listdir` などを含む）
  - そのほか、OS の状態を問い合わせる呼び出し（`os.uname`、`os.geteuid`、`os.getpid` など）
- 例外:
  - 問い合わせの形（`rpm`・`dnf` の引数の配列、SQL を投げる関数）を定義するだけなら、`runner.py` の外に置いてよい。今のコードでは `packages.py` の `*_ARGV`、`history.py` の `query_*` がこれにあたる。実行するのは `runner.py`
  - `/proc` から読んだ生の値（文字列やタプル）を受け取って解釈するのはよい（`processes.py`）
  - `__main__.py` で標準出力・標準エラー出力の文字コードを設定するのは、OS への問い合わせにあたらない
  - `tests/` の中のファイルは対象外

## R2. 通信につながるモジュールをどこからも import しない

- 対象: `tojimari/` のすべてのモジュール（`runner.py` を含む）
- 禁止すること:
  - `socket`、`http`（`http.client`、`http.server` など）、`urllib.request`、`ssl`、`ftplib`、`smtplib` など、通信につながる標準ライブラリを import する
  - 外部へ情報を送る処理を足す（メール、Slack 通知などを含む）
- 例外:
  - `urllib.parse` は文字列を組み立てるだけで通信しないので、import してよい（今は `runner.py` で sqlite の URI を作るのに使っている）

## R3. 解析のモジュールは `runner` の関数を呼ばない

- 対象: 解析のモジュール（`packages`、`processes`、`history`、`notices`、`rpmver`、`staleness`）
- 禁止すること:
  - `runner` の関数（`run_command`、`read_history_db`、`scan_processes` など）を import する、または呼ぶ
  - `runner.System()` を自分で作る
- 例外:
  - `runner.CommandError` を参照するのはよい（`from tojimari.runner import CommandError` で import し、`except` で受ける、属性を読むなど）
  - 引数で受け取った `system` のメソッドを呼ぶのは、今のコードの作り（`staleness.collect(system, ...)`）。`system` は呼び出し側（`check`）から渡されたものに限り、自分で作らない
  - `runner` が解析のモジュールを import するのは逆向きなので、このルールの対象外

## R4. 出力のモジュールは `check` と `runner` を呼ばない

- 対象: 出力のモジュール（`table`、`jsonout`、`display`）
- 禁止すること:
  - `check` または `runner` を import する、または呼ぶ（`check.collect()`、`runner.System()` など）
  - 受け取ったレポートの外から情報を取ってきて出力に足す（ファイルを読む、コマンドを実行するなど。R1 も参照）
- 例外:
  - `display` を使うのはよい（今は `table` が `display` を使う）。レポートの中に入っている注意の文言を表に出すのも整形のうち
  - `cli` が `check` と出力のモジュールの両方を呼ぶのは対象外（`cli` は出力のモジュールではない）

## R5. 読み取りだけを行う

- 対象: `tojimari/` のすべてのモジュール。特に、コマンドの引数の配列を定義する `packages.py` と、実行する `runner.py`
- 禁止すること:
  - 書き込み系のコマンドを実行する、または引数の配列として定義する（`dnf install`、`dnf remove`、`dnf upgrade`、`dnf makecache`、`rpm -i`、`rpm -e` など、VM の状態やリポジトリ情報を変えるもの）
  - `dnf` の問い合わせからリポジトリ情報を取り直させる（今の引数の配列は `--cacheonly` を付けている。これを外す）
  - sqlite を `mode=ro` なしで開く（`read_history_db` の URI から `mode=ro` を外す）
  - ファイルを書き込みのモードで開く、作る、消す、名前を変える
- 例外:
  - 利用者に向けた注意の文言で、利用者自身が実行するコマンドとして `sudo dnf makecache` などを勧めるのはよい（`notices.SECURITY_UPDATES_CACHE` など）。Tojimari が実行しない限り、このルールに当たらない
  - 標準出力・標準エラー出力への書き込みは対象外

## R6. `subprocess` は `shell=False` で、引数を配列で渡す

- 対象: `subprocess` を使うところ（R1 により `runner.py` の中だけ。今は `run_command`）
- 禁止すること:
  - `shell=True` にする
  - コマンドを 1 本の文字列で渡す
  - `os.system`、`os.popen` など、シェルを通す実行の仕方を使う
- 例外: なし

## R7. 標準ライブラリ以外を import しない（1.1 の時点）

- 対象: `tojimari/` のすべてのモジュール
- 禁止すること:
  - 標準ライブラリにないパッケージを import する（例: `tabulate`、`requests`）。`try: import ...` で、あれば使う形も含む
- 例外:
  - `tojimari` 自身のモジュールの import はよい

## R8. 外部コマンド由来の文字列を出力に入れるときは `display` の関数を通す

- 対象: 外部コマンドや OS から得た文字列（パッケージ名、版、リポジトリ名、パス、標準エラー出力など）を、表、メッセージ、エラー文に入れるところ。今は `check.py`（`CheckError` の文）と `table.py`
- 禁止すること:
  - 外部コマンド由来の文字列を、`display` の関数（`replace_controls`、`replace_controls_deep`、`replace_and_clip`）を通さずに出力に入れる
  - 例: `CommandError.stderr_tail` をそのまま `CheckError` のメッセージに足す
- 例外:
  - `jsonout.py` は `json.dumps` が C0 を `\u` の形にし、残りの DEL と C1 を自分で `\u` の形にしているので、`display` を通さなくてよい
  - Tojimari が自分で持っている文言（`notices` の定数、`command_reason` の文など、外部コマンド由来の文字列を含まないもの）は対象外。なお `command_reason` は標準エラー出力を入れない作り

## R9. セキュリティを保証すると読める文言を出力に書かない

- 対象: 出力に出るすべての文言（表、JSON、注意の文言、エラー文）。主に `notices.py`、`table.py`、`check.py`
- 禁止すること:
  - 「安全です」「問題はありません」「守られています」など、セキュリティを担保する・保証すると読める文言を足す
  - `notices.NOT_A_GUARANTEE` を出さないようにする、または弱める
- 例外:
  - 保証しないことをはっきり書く否定の文はよい（`NOT_A_GUARANTEE` の「安全であることを示すものではありません」、「『更新なし』という意味ではありません」など）

## R10. `tojimari/` の各モジュールに、対応する `tests/test_<名前>.py` がある

- 対象: `tojimari/` の `.py` のファイルと `tests/`
- 禁止すること:
  - `tojimari/<名前>.py` を足して、`tests/test_<名前>.py` を足さない
  - 対応する `tests/test_<名前>.py` を消す
  - `tojimari/` のモジュールの名前を変えて、テストのファイルの名前を合わせない
- 例外:
  - `__init__.py`（docstring だけ）と `__main__.py`（起動の入口だけ）は、対応するテストのファイルが無くてよい
  - モジュールに対応しないテストのファイル（`tests/test_guard.py`、`tests/recorded.py`）があるのはよい
