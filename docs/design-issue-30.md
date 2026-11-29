# 設計: テストファイルの `__main__` ガードをファイルの最後にそろえる（issue #30）

- 作成日: 2026-11-29
- 書いた人: テックリード
- 要件: [task-issue-30.md](task-issue-30.md)
- 土台: [design-issue-5.md](design-issue-5.md) の 6（テストは `unittest` だけ、リポジトリの最上位で `python3 -m unittest`）

差し戻しは無い。要件に、設計を止める矛盾や抜けは見つからなかった。範囲を足す必要も無かった。

変えるのは `tests/` の中だけ。`tojimari/` の本体、`tests/recorded.py`、`tests/__init__.py` は変えない。新しい依存は無い（標準ライブラリの `unittest`、`ast`、`glob`、`os` だけ）。外部コマンドは実行しない。通信もしない。実機での確認は要らない。

## 1. 決めたこと（まとめ）

| 決めること | 決めたこと |
|---|---|
| ガードをどうそろえるか | 12 のテストファイルすべてで、ガードをファイルの最後の文にする（外さない） |
| 直し方 | テストを前に動かすのではなく、ガードの 2 行を最後に動かす。`test_processes.py` には最後に足す |
| 再発を防ぐ確かめ | 入れる。新しいファイル `tests/test_guard.py` に、`ast` でテストファイルを読んで確かめるテストを 5 件 |
| 「直接実行」の意味 | PM の解釈（リポジトリの最上位からの `python3 -m tests.test_xxx`）のとおりにする |
| 件数 | 今の 397 件はそのまま。確かめの 5 件を足して 402 件 |

## 2. 理由

### 2.1 外さずに、最後にそろえる

- ガードを全部外すと、`python3 -m tests.test_xxx` はどのファイルでも 0 件になる（何も走らずに終了コード 0 で終わる）。`python3 -m unittest tests.test_xxx` の件数と同じにならず、要件の 3.1 の 1 を満たせない
- 今 7 つのファイルは最後にガードがあり、直接実行で全部走っている。最後にそろえれば、この 7 つは変えずに済む
- 「走らせたつもりで走っていない」が起きるのは、ガードが途中にあるときと無いときである。最後にあれば、どちらの走らせ方でも同じ件数になる

### 2.2 テストではなく、ガードを動かす

要件の 3.1 の 3 は「ガードの後ろにあるテストを前に動かす場合も」と書いているが、動かすのはガードのほうにする。

- 差分が小さい。4 つのファイルで、途中の 4 行（ガードの 2 行と空行 2 行）を消し、最後に 4 行（空行 2 行とガードの 2 行）を足すだけになる。テストの行は 1 行も動かない
- テストの定義の順番が変わらないので、PM が気にしていた名前の重複（後ろの定義が前を上書きする）は、この変更では新しく起きない。今すでに上書きが起きていないことは、件数が 397 のまま変わらないことで確かめる
- レビューで「テストの中身が変わっていない」ことを差分から見やすい

### 2.3 再発を防ぐ確かめを入れる

- 今の形は、テストを足すたびにファイルの最後へ書き足していった結果、ガードが途中に残ったものである。同じ足し方はこの先も続く（次の issue #31 もテストを足す）ので、放っておくと同じ形に戻る
- 直接実行で件数が減っても、テストは「OK」と出て終わるので、気づく手がかりが無い。`python3 -m unittest` のほうで落ちる形にしておけば、足した人がその場で気づける
- 標準ライブラリの `ast` で書ける。外部コマンドも新しい依存も要らない

### 2.4 「直接実行」の意味は PM の解釈のとおりにする

issue の本文は例として `python3 tests/test_xxx.py` を挙げているが、PM の解釈（`python3 -m tests.test_xxx`）が issue の意図に合うと判断した。

- issue のタイトルとやることは「ガードの位置（または有無）をそろえる」であり、やらないことに「テストの中身を変えない」がある。`python3 tests/test_xxx.py` の形は、今は 12 のファイルすべてで読み込みの段階で失敗する（`tests` や `tojimari` が見つからない）。動くようにするには、各ファイルの先頭で読み込みの探し先を書き換える必要があり、ガードの位置の話から外れる
- 終わりの条件「直接実行したときと `python3 -m unittest` のときで、走るテストの数が同じ」は、`python3 -m tests.test_xxx` の形で満たせる
- issue の本文の件数（後ろに 15、16、13、11 件の定義）は、関数やクラスの定義を数えたものと読める。走るテストの件数で数えた PM の表（14、14、12、10、48 で合わせて 98 件）を、確かめの基準にする

`python3 tests/test_xxx.py` の形は、この変更の後も動かない。この点は PR の説明に書いて、本人に見えるようにする。要るなら別の issue にする（task-issue-30.md の 3.2 のとおり）。

## 3. ガードの形

12 のテストファイルと、新しく足す `tests/test_guard.py` は、どれも次の 2 行で終わる。その前は空行 2 行、後ろには何も書かない（ファイルの最後は改行 1 つ）。

```python
if __name__ == "__main__":
    unittest.main()
```

- ガードはファイルに 1 つだけ
- 形はこのとおりにする（`unittest.main()` に引数を足さない、別の書き方にしない）。今の 11 のファイルがすべてこの形で、確かめを簡単にできるため

## 4. 変えるファイル

| ファイル | 変えること |
|---|---|
| `tests/test_check.py` | 583〜584 行のガードを消し、ファイルの最後に置く |
| `tests/test_runner.py` | 536〜537 行のガードを消し、ファイルの最後に置く |
| `tests/test_table.py` | 544〜545 行のガードを消し、ファイルの最後に置く |
| `tests/test_packages.py` | 233〜234 行のガードを消し、ファイルの最後に置く |
| `tests/test_processes.py` | ファイルの最後にガードを足す（消すものは無い） |
| `tests/test_guard.py` | 新しく作る（5 の確かめ） |

- ガードを消すとき、ガードの後ろの空行 2 行も一緒に消す。消した場所は、前のクラスと次の定義のあいだが空行 2 行になる（今のほかの場所と同じ空き方）
- ほかの 7 つのテストファイル（`test_cli.py`、`test_display.py`、`test_history.py`、`test_jsonout.py`、`test_notices.py`、`test_rpmver.py`、`test_staleness.py`）は変えない
- 4 つのファイルの差分は、どれも「途中の 4 行が消え、最後に 4 行が足される」だけになる。`test_processes.py` は最後に 4 行が足されるだけになる。それ以外の行が差分に出たら、やり直す

## 5. 再発を防ぐ確かめ（`tests/test_guard.py`）

### 5.1 確かめる決まり

`tests/` の `test_*.py` のそれぞれについて、次の 2 つ。

1. 最上位の最後の文が、3 のガードである
2. 最後の文より前に、`__name__` という名前を使っている所が無い（途中にもう 1 つのガードが残っていない）

- ガードが無いファイルは 1 で落ちる。無いと直接実行で 0 件になるため、「あるなら最後」ではなく「必ず最後にある」にする
- `type(x).__name__` のような属性の読み出しは、2 には当たらない（`ast` では名前ではなく属性として表されるため）。`tests/test_runner.py` に 3 か所あるが、落ちない
- 見るのは文の並びであり、コメントや空行は見ない。ガードの後ろにコメントだけがあっても落ちない（走るテストの件数に影響しないため）

### 5.2 関数の分担

```python
"""テストファイルの終わり方を確かめる。ファイルを読むだけで、何も実行しない。"""

import ast
import glob
import os
import unittest

GUARD = 'if __name__ == "__main__":\n    unittest.main()\n'
_EXPECTED = ast.dump(ast.parse(GUARD).body[0])


def guard_problems(source):
    """テストファイルの中身（文字列）を受け取り、決まりに合わない点を文字列の一覧で返す。合っていれば空。"""
    body = ast.parse(source).body
    problems = []
    if not body or ast.dump(body[-1]) != _EXPECTED:
        problems.append("最後の文が __main__ のガードではない")
    for stmt in body[:-1]:
        for node in ast.walk(stmt):
            if isinstance(node, ast.Name) and node.id == "__name__":
                problems.append("%d 行目: 最後より前に __name__ がある" % node.lineno)
    return problems


def test_files():
    """tests/ の test_*.py のパスを、名前の順で返す。"""
    here = os.path.dirname(os.path.abspath(__file__))
    return sorted(glob.glob(os.path.join(here, "test_*.py")))
```

- `ast.dump` は行番号を含めない形で比べるので、ガードが何行目にあっても同じ文字列になる
- `guard_problems` は文字列を受け取るだけにして、ファイルを読むところと分ける。決まりそのものを、小さな文字列で確かめられるようにするため
- 上のコードは形を示すもので、文言や細かい書き方は実装担当が整えてよい。決まり（5.1）と件数（5.3）は変えない
- 探す場所は `test_guard.py` 自身のある場所から決める。カレントディレクトリに頼らない
- ファイルは `encoding="utf-8"` を付けて読む。ファイルのパスをメッセージに出すときは、ファイル名だけ（`os.path.basename`）にする（実行した場所のパスをテストの出力に出さないため）

### 5.3 テスト（5 件）

| クラス | テスト | 確かめること |
|---|---|---|
| `GuardProblemsTest` | `test_guard_at_end` | 定義の後にガードがある中身で、空の一覧が返る。途中に `type(x).__name__` があっても空 |
| `GuardProblemsTest` | `test_guard_in_middle` | ガードの後ろに定義が続く中身で、「最後の文が」と「行目」の両方が返る |
| `GuardProblemsTest` | `test_no_guard` | ガードが無い中身と、空の中身で、「最後の文が」が返る |
| `GuardProblemsTest` | `test_other_form` | ガードが 2 つ続く中身で「行目」が返る。`unittest.main(verbosity=2)` の形で「最後の文が」が返る |
| `TestFilesTest` | `test_every_test_file_ends_with_guard` | `test_files()` が 13 件以上で、`test_guard.py` 自身と `test_check.py` を含む。それぞれのファイルで `guard_problems` が空（`subTest` でファイル名を出す） |

- 「13 件以上」は、ファイルが 1 つも見つからずに確かめが素通りするのを防ぐためのもの。ちょうど 13 にはしない（テストファイルを足すたびに直すことになるため）
- `test_guard.py` 自身も 3 の形で終える（自分も確かめの対象に入る）
- 落ちたときのメッセージで、どのファイルの何が合わないかが分かること

### 5.4 確かめが見ないもの

- 同じ名前のクラスや関数が 1 つのファイルに 2 回あって、後ろが前を上書きしていないか。今回の変更では起きないので入れない（2.2）。#31 でテストを足すときに要るなら、そのときに考える
- `python3 tests/test_xxx.py` の形で走るか（2.4）

## 6. 走らせ方（この文書に書いておく）

どれもリポジトリの最上位で実行する。

| したいこと | 走らせ方 |
|---|---|
| 全部 | `python3 -m unittest` |
| 1 つのファイル | `python3 -m unittest tests.test_check` または `python3 -m tests.test_check` |

- 1 つのファイルの 2 つの走らせ方は、同じ件数になる（この issue で直すこと）
- `python3 tests/test_check.py` の形は動かない（2.4）
- ほかの文書（design-issue-5.md など）は書き換えない。全部を走らせる形はそこに書いてあるとおりで、変わらないため

## 7. 確かめる手順と、変更の後の件数

設計の時点で、作業ブランチの写しにこの直し方を当てて、次の件数になることを見た（クラウド実行環境の Python 3.11）。

| ファイル | 変更の前（直接実行 / unittest） | 変更の後（直接実行 / unittest） |
|---|---|---|
| `tests/test_check.py` | 59 / 73 | 73 / 73 |
| `tests/test_cli.py` | 20 / 20 | 20 / 20 |
| `tests/test_display.py` | 15 / 15 | 15 / 15 |
| `tests/test_history.py` | 20 / 20 | 20 / 20 |
| `tests/test_jsonout.py` | 13 / 13 | 13 / 13 |
| `tests/test_notices.py` | 5 / 5 | 5 / 5 |
| `tests/test_packages.py` | 29 / 39 | 39 / 39 |
| `tests/test_processes.py` | 0 / 48 | 48 / 48 |
| `tests/test_rpmver.py` | 9 / 9 | 9 / 9 |
| `tests/test_runner.py` | 48 / 62 | 62 / 62 |
| `tests/test_staleness.py` | 31 / 31 | 31 / 31 |
| `tests/test_table.py` | 50 / 62 | 62 / 62 |
| `tests/test_guard.py`（新しい） | - | 5 / 5 |
| 全部（`python3 -m unittest`） | 397 | 402 |

実装担当の手順は次のとおり。

1. 何も変える前に、リポジトリの最上位で `python3 -m unittest` がすべて通ること（397 件）と、12 のファイルごとの 2 通りの件数が上の表の「変更の前」と同じことを見る
2. `tests/test_guard.py` を先に作り、`python3 -m unittest tests.test_guard` を走らせる。`test_every_test_file_ends_with_guard` が、`test_check.py`、`test_packages.py`、`test_processes.py`、`test_runner.py`、`test_table.py` の 5 つで落ち、ほかの 4 件は通ることを見る（確かめが効いていることの確認）
3. 4 のとおりに 5 つのファイルのガードを直す
4. `python3 -m unittest tests.test_guard` が 5 件とも通ることを見る
5. 13 のファイルごとに 2 通りの件数を出し、上の表の「変更の後」と同じことを見る
6. リポジトリの最上位で `python3 -m unittest` がすべて通り、402 件であることを見る
7. `git diff --stat` で、変わったのが 4 の 6 つのファイルだけであること、5 つのファイルの差分が 4 に書いた行だけであることを見る

## 8. やらないこと

- テストの中身、名前、クラスの分け方、定義の順番を変えない。テストを前に動かさない
- ガードより後ろにあった補助の関数やクラス（`ui_by_name`、`FakeProc` など）を、ファイルの上のほうへ寄せるなどの整理をしない（#31 の範囲）
- `tojimari/`、`tests/recorded.py`、`tests/__init__.py` を変えない
- `python3 tests/test_xxx.py` の形を動くようにしない
- 新しい依存を入れない。外部コマンドを実行するテストにしない
- ほかの文書を書き換えない
