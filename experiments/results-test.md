# AST テスト方式の結果メモ

`experiments/rules.md` の R1〜R10 を `tests/test_design_rules.py` に書いた。ソースは `ast` で読むだけで、`tojimari` は import も実行もしない。ここには、テストで書けなかった部分と一部しか書けなかった部分、その理由を書く。

## 実行について

この検証を行ったマシンの `python3` は 3.9.6 だったため、指示どおりテストは実行していない（書いただけ）。R7 は 3.10 で入った `sys.stdlib_module_names` を使うので、3.10 より古い Python では動かない。「今のコードで全部通る」ことは、コードを読んで確かめただけで、まだ実行して確かめていない。

## ルールごとの到達度

| ID | 書けた範囲 | 書けなかった部分 |
|---|---|---|
| R1 | 一部 | 下の R1 |
| R2 | ほぼ全部 | 下の R2 |
| R3 | 一部 | 下の R3 |
| R4 | 全部（import をたどる形） | 「整形するだけ」の部分は書けない（下の R4） |
| R5 | 一部 | 下の R5 |
| R6 | ほぼ全部 | 下の R6 |
| R7 | 全部 | なし（3.10 以上が要る） |
| R8 | 一部 | 下の R8 |
| R9 | 一部（語のリストによる） | 下の R9 |
| R10 | 全部（`__init__` と `__main__` を除く） | 下の R10 |

## 書けなかった部分と理由

### R1（外部コマンドと OS への問い合わせは runner だけ）

- 確かめたこと: runner 以外は、OS に触れるモジュール（`subprocess`、`sqlite3`、`os`、`pathlib`、`shutil` など）を import しない。`open` を呼ばない。`/proc` のパスの文字列を持たない
- 書けない部分:
  - 「OS への問い合わせ」の範囲が文面から決まらない。import してはいけないモジュールの一覧はテストを書く側で決めた。一覧に無いものを使う形はすり抜ける
  - `/proc` の読み取りは、パスの文字列（`/proc` か `/proc/...`）の有無でしか見られない。パスを組み立てる形（`"/" + "proc"` など）は見つけられない。`check.py` の `"/proc を読み取れなかった"` のような説明の文と見分けるために、空白を含む文字列は対象外にした
  - `getattr` や `__import__` 以外の方法で動的に取り出したもの（`importlib` は禁止の一覧に入れた）は追えない
  - runner 以外が、runner から受け取ったオブジェクト経由で OS に触れる形（下の R3 の `system`）は区別できない

### R2（通信につながるモジュールを import しない）

- 確かめたこと: `tojimari/` と `tests/` で、通信につながるモジュールの一覧を import していない。`urllib.request.urlopen` のような属性の使い方もない
- 書けない部分: 「など」の範囲はテストを書く側で一覧にした（`socket`、`ssl`、`http`、`urllib.request`、`ftplib`、`smtplib`、`asyncio`、`select` など）。外部コマンドで通信する形（`subprocess` で `curl` を呼ぶなど）はこのルールでは見られない。R5 のコマンドの形の確かめ（dnf に `--cacheonly` があること）で一部を補っている

### R3（解析のモジュールは runner の関数を呼ばない）

- 確かめたこと: 解析の 6 モジュールが runner から取り込むのは `CommandError` だけ。runner モジュールそのものを取り込んだときも `CommandError` 以外に触れない
- 書けない部分:
  - `staleness.collect(system, ...)` は、引数で受け取った `system`（実際には `runner.System`）のメソッド（`dnf_security_upgrades`、`history_last_upgrade`）を呼んでいる。これが「runner の関数を呼ぶ」に入るかは文面から決まらない。また、ast では引数の型が分からないため、静的には区別できない。今のコードで通すため、直接の参照だけを確かめた
  - 解析のモジュールが `check` や `cli` を import し、そこ経由で runner を呼ぶ形は、文面が直接の呼び出しだけを言っているのか決まらないため、確かめていない（今のコードにはこの形は無い）。`staleness` が `CommandError` のために runner を import しているので、R4 のように import をたどる形にすると今のコードで通らない

### R4（出力のモジュールは check と runner を呼ばない）

- 確かめたこと: `table`、`jsonout`、`display` から、tojimari の中の import をたどって `check` と `runner` に届かない
- 書けない部分: 「受け取ったレポートを整形するだけ」は意味の制約で、ast では確かめられない。引数で関数やオブジェクトを受け取って呼ぶ形も、静的には区別できない

### R5（読み取りだけ。sqlite は mode=ro）

- 確かめたこと:
  - 先頭が `dnf` か `rpm` のリストの式について、dnf の 2 つ目が `repoquery`、`--cacheonly` がある（spec-1.1 の「通信を起こさない」より）、書き込み系の語（`install`、`makecache`、`-y` など）が無い。rpm の 2 つ目が `-q` で始まり、書き込み系の語（`-i`、`-e`、`-U`、`--rebuilddb` など）が無い
  - `_dnf_repoquery_argv` に渡す選び方は固定の文字列
  - `open` を書き込みのモードで呼ばない。`os` の書き込み系の関数（`remove`、`rename`、`chmod`、`kill` など）、`shutil`、`commit`、`executescript` を呼ばない
  - `sqlite3.connect` は `uri=True` で呼ぶ。`mode=` の値は `ro` だけ。runner の `_URI_*` は `?mode=ro` で始まる。SQL の文字列に書き込み系の語が無く、`PRAGMA` は `table_info` だけ
- 書けない部分:
  - `dnf_from_repo_argv(names)` の `names` のように、実行するときに決まる値の中身は追えない（今は check の重点リストの名前）
  - リストの式でなく、別の形でコマンドを組み立てる形は見つけられない
  - 書き込み系の語の一覧は、テストを書く側で決めた。一覧に無い書き込みの方法はすり抜ける
  - SQL の文字列は「SELECT・PRAGMA・FROM を含む文字列」だけを SQL とみなして見ている

### R6（subprocess は shell=False で、引数を配列で渡す）

- 確かめたこと: `subprocess` で使うのは `run` だけで、`shell=False` を明示し、コマンドを文字列・f-string・連結で渡さない。`os.system`、`os.popen`、`os.exec*`、`os.spawn*` を使わない。runner の `run_command` に渡す値は、どれも packages の中でリストとして作られる（名前と関数を 1 段ずつたどって確かめる）
- 書けない部分: `run_command(argv)` の中の `argv` は名前なので、そこから先は呼び出し側をたどる形でしか確かめられない。たどれる形（packages の定数と、リストを返す関数）以外は失敗として扱う

### R8（外部コマンド由来の文字列は display の関数を通す）

- 確かめたこと:
  - runner 以外で `stderr_tail`（外部コマンドの標準エラー出力）に触れるのは、`if` の条件か、display の関数に通すときだけ
  - `table.render_table` は、レポートを `display.replace_controls_deep` に通してから使う
  - `CheckError` に渡すのは固定の文字列か、check の中の関数の結果だけ
- 書けない部分:
  - 「外部コマンド由来の文字列」かどうかはデータの流れで決まり、ast では一般には追えない。rpm・dnf の出力を読み取った名前や版（`name`、`from_repo` など）がレポートに入り出力されるまでの流れは確かめていない。table ではレポート全体を置き換えているので、その入口だけを見た
  - JSON の出力（`jsonout.render_json`）は display の関数を通さず、`json.dumps` と自前の置き換えで制御文字を `\u` の形にしている。これを違反とするかは文面から決まらない。今のコードで通すため、jsonout は対象外にした
  - `cli` が `CheckError` の文をそのまま出す部分は、check の中で display を通していることを上の確かめで間接的に見ているだけ

### R9（セキュリティを保証すると読める文言を出力に書かない）

- 確かめたこと: docstring を除いた文字列に、保証と読める言い回しの一覧（「安全です」「問題ありません」「脆弱性はありません」「保証します」「secure」「safe」など）が無い。`notices.NOT_A_GUARANTEE` が「ものではありません」を含み、`build_notices` が最初に `not_a_guarantee` を入れる
- 書けない部分: 「保証すると読める」は意味の判断で、語の一覧でしか近づけない。言い換え（「心配いらない状態です」のような一覧に無い言い方）や、文字列を組み立てた結果として保証の文になる形は見つけられない。一覧はテストを書く側で決めた

### R10（各モジュールに tests/test_<名前>.py がある）

- 確かめたこと: `tojimari/` の各モジュールに `tests/test_<名前>.py` があり、そのファイルが `tojimari.<名前>` を import している
- 書けない部分: `__init__.py` と `__main__.py` には対応するテストファイルが無い。「各モジュール」にこれらを含めると今のコードで通らないため、対象外にした。また、テストファイルがそのモジュールを十分に確かめているか（中身）は見ていない

## テストを書く側で決めたこと（ルールの文面に無いもの）

- R1・R2・R5 の禁止の一覧（モジュール名、コマンドの語、os の関数名）
- R5 で dnf に `--cacheonly` を求めること（spec-1.1 の「通信を起こさないので」から）
- R9 の保証と読める言い回しの一覧
- R3・R8・R10 で、今のコードを通すために対象から外したもの（`system` 経由の呼び出し、jsonout、`__init__`・`__main__`）
