# 設計: `--json` の出力で DEL と C1 の制御文字をエスケープした形で出す（issue #29）

- 作成日: 2026-11-29
- 書いた人: テックリード
- 要件: [task-issue-29.md](task-issue-29.md)
- 土台: [output-1.1.md](output-1.1.md) の 1.1・2.5・3.2、[design-issue-16.md](design-issue-16.md) の 2.1 と 7（この issue のもとになった気づき）

差し戻しは無い。要件に、設計を止める矛盾や抜けは見つからなかった。範囲を足す必要も無かった。

変えるのは JSON の文字の書き表し方だけ。JSON として読み直した値、項目名、構造、`schema_version`、表、標準エラー出力、終了コードは変えない。新しい依存は無い（標準ライブラリの `json` と `re` だけ）。
この変更は「DEL と C1 が端末にそのままの文字で届かないように、エスケープした形で出す」もので、これで安全になるとは書かない。

## 1. 全体の形

```
tojimari/jsonout.py   … JSON の文字列を作る関数はここだけ（新しく作る。標準ライブラリだけを import する）
  └─ render_json(report) -> str
       json.dumps(report, ensure_ascii=False, indent=2) の結果の中の
       DEL・C1 を \u と 16 進 4 桁に置き換え、末尾に改行を 1 つ付けて返す
            └─ cli.main は、--json のとき render_json(report) を標準出力に書く
                （表の render_table(report) と同じ並びになる）

tojimari/display.py   … 変えない（表と標準エラー出力の \x の形）
```

## 2. 決めたこと

### 2.1 置き換えの方法: `json.dumps` の結果を後から置き換える

`json.dumps(report, ensure_ascii=False, indent=2)` の結果の文字列に対して、U+007F〜U+009F の 1 文字ごとに、`\u` と 16 進の小文字 4 桁（例 `\u007f`、`\u009b`）に置き換える。

```python
"""check のレポートを JSON の文字列にする。何も実行しない。"""

import json
import re

_DEL_C1 = re.compile("[\x7f-\x9f]")


def _escape(match) -> str:
    return f"\\u{ord(match.group()):04x}"


def render_json(report) -> str:
    """JSON の文字列（末尾に改行 1 つ）を返す。DEL と C1 は `\\u` と 16 進 4 桁の形にする。"""
    text = json.dumps(report, ensure_ascii=False, indent=2)
    return _DEL_C1.sub(_escape, text) + "\n"
```

この方法で、読み直した値がずれない理由は次のとおり。

1. DEL・C1 は文字列リテラルの中にしか出ない。`json.dumps` が文字列リテラルの外に書くのは、構造の記号（`{` `}` `[` `]` `,` `:`）、字下げの空白と改行、数、`true`・`false`・`null`（と `NaN`・`Infinity`）だけで、どれも ASCII の U+0020〜U+007E と改行である。そのため、結果の中の DEL・C1 は、キーか値の文字列リテラルの中の文字に限られる
2. 文字列リテラルの中の生の文字 c と、`\u00XX`（XX は c の符号位置）は、JSON として同じ 1 文字を表す。置き換えても、読み直した値は同じになる
3. 置き換える生の DEL・C1 が、エスケープの途中に当たることは無い。`json.dumps` は、値の中の逆斜線を必ず `\\` と出す。結果の中の逆斜線は、`\\`、`\"`、`\n`、`\u001b` のような、`json.dumps` が作った完結したエスケープの一部だけで、逆斜線の直後に生の DEL・C1 が「エスケープされる側の文字」として来ることは無い
   - 値が「逆斜線と DEL」の 2 文字のとき: `json.dumps` は `\\` と生の DEL を出す。置き換えると `\\\u007f` になり、読み直すと逆斜線と DEL の 2 文字に戻る
   - 値にもとから `\u007f` という 6 文字の並び（逆斜線と文字）があるとき: `json.dumps` は `\\u007f` と出す。ここに生の DEL は無いので、置き換えは何もしない。読み直すと、もとの 6 文字に戻る（DEL にはならない）
4. 置き換えた後の形（`\`、`u`、16 進の数字）は ASCII だけなので、置き換えた結果に新しい DEL・C1 は生まれない。1 回の `sub` で終わる
5. DEL・C1 が無い入力では、正規表現が 1 つも当たらず、`json.dumps` の結果がそのまま返る。要件 3.1 の 8（1 文字も変わらない）はこれで満たす
6. C0、改行やタブの短い形、日本語、U+00A0 以上の文字、U+202E・U+2028・U+2029 には、正規表現の範囲（U+007F〜U+009F）が当たらない。`json.dumps` が出した形のまま残る
7. キーと値を分けない。結果の文字列の全体にかけるので、キーの文字列リテラルにも同じ決まりがかかる（要件 3.1 の 5）
8. 16 進の小文字は、`json.dumps` が C0 に使う形（`\u001b`）と同じ（要件 3.1 の 2）

クラウド実行環境の Python 3.11 で、上の 3 の 2 つの場合、U+007F〜U+009F の 33 文字すべて、記録出力（`tests/recorded.py`）での「変更の前と同じ」を、リポジトリを変えずに試して確かめた。

### 2.2 置き場所: 新しいモジュール `tojimari/jsonout.py`

`render_json(report)` を、新しい `tojimari/jsonout.py` に置く。`cli.py` は呼ぶだけにする。

- `cli.py` は「引数、出し分け、終了コード」の役で、表は `table.render_table(report)` を呼ぶだけになっている。JSON も `jsonout.render_json(report)` を呼ぶだけにすると、出し分けの 2 つの枝が同じ形にそろう
- 関数にして外から呼べるようにすると、テストで好きな入力を渡せる。レポートのキーは Tojimari が決めた ASCII だけなので、「キーに DEL・C1 が入ったとき」（要件 3.1 の 5）は、`cli.main` を通すテストでは起こせない。関数を直に呼ぶテストが要る
- `display.py` には置かない。`display.py` は表と標準エラー出力のための `\x` と 16 進 2 桁の形で、JSON の `\u` と 16 進 4 桁とは書き表し方が違う。同じモジュールに並べると、取り違えて呼ぶ間違いが起こりやすい。また、この issue は `display.py` を変えないと決めている（要件の 4）
- `jsonout.py` は、ほかの `tojimari` のモジュールを import しない（`json` と `re` だけ）。`display.py` の関数も使わない
- 末尾の改行 1 つも `render_json` が付ける。`render_table` が末尾の改行まで含めて返すのと同じにするため

### 2.3 変えないこと

- `json.dumps` の引数（`ensure_ascii=False`、`indent=2`）は変えない。キーの並び、字下げ、末尾の改行 1 つは今のまま
- `schema_version` は 1 のまま。読み直した値が同じで、`output-1.1.md` の 2.5 の「意味や型を変えるとき」に当たらない
- 対象は DEL と C1 だけ。U+202E、U+2028、U+2029 などは置き換えない（`output-1.1.md` の 3.2 の「C0、DEL、C1 だけ」と同じ範囲。C0 は `json.dumps` がもとからエスケープしている）
- 表（`table.py`）、標準エラー出力（`check.py`）、`display.py`、`runner.py`、`notices.py` は変えない

## 3. 却下した案

| 案 | 却下した理由 |
|---|---|
| `ensure_ascii=True` にする | 日本語が `\uXXXX` になり、人が JSON を目で見たときに読めなくなる。DEL・C1 を含まない出力も変わり、要件 3.1 の 4 と 8 に反する（要件の 4 で禁止） |
| `json.JSONEncoder` を継承して、文字列のエスケープを差し替える | 文字列を 1 つずつエスケープする関数（`encode_basestring`）は、`JSONEncoder` の公開された差し替え口ではない。差し替えるには `iterencode` の中身を写して書き直すか、`json.encoder` のモジュールの変数を書き換えることになる。標準ライブラリの内部の作りに頼り、Python の版が変わると動きが変わりうる。`default()` は、文字列には呼ばれないので使えない |
| `json.dumps` の前に、レポートの中の文字列を書き換える（`display.replace_controls_deep` のような形） | 値そのものが変わる。`"\\u007f"` という文字の並びを値に入れると、`json.dumps` が逆斜線を `\\` にするので、読み直した値が「逆斜線と u007f」の 6 文字になり、DEL に戻らない。要件 3.1 の 6 に反する |
| `cli.py` の中に置き換えを直に書く | 動きは同じにできるが、キーに DEL・C1 が入った場合などを、`cli.main` を通さずに確かめる口が無くなる。`cli.py` の役（出し分け）に、文字の書き表し方の決まりが混ざる |
| `display.py` に関数を足す | 2.2 のとおり。書き表し方が違うものを同じ所に置かない。この issue は `display.py` を変えない |
| 自前で JSON を組み立てる | `json.dumps` と同じ形（字下げ、数の書き方、C0 の形）を保つ理由が無くなり、確かめる量が増える |

## 4. エラーと権限不足のときの振る舞い

- 変わらない。`render_json` は外部コマンドを呼ばず、ファイルも読まない。root でなくても同じ動きをする
- 終了コード 1 のとき（`CheckError`）は、今と同じく JSON を出さない。`render_json` は呼ばれない
- `render_json` が新しく出しうる例外は無い（`json.dumps` が出すものは今と同じ。`re.sub` は文字列に対して失敗しない）

## 5. テストの方針

rpm と dnf は実行しない。入力は、テストの中で作った dict と、`tests/recorded.py` の記録出力（`FakeSystem`）だけを使う。実機の生の情報は入れない。
制御文字は、テストのソースに生で書かず、`"\x7f"`、`"\u202e"` のようなエスケープで書く（ファイルの中身に生の制御文字を入れない）。

### 5.1 `tests/test_jsonout.py`（新しく作る。`jsonout.render_json` を直に呼ぶ）

| テスト | 入力 | 確かめること |
|---|---|---|
| DEL・C1 を含む値 | `{"a": "x\x7f\x80\x9b\x9fy"}` | 出力が `'{\n  "a": "x\\u007f\\u0080\\u009b\\u009fy"\n}\n'` と等しい。出力に U+007F〜U+009F の文字が 1 つも無い。`json.loads` した値が入力と等しい |
| 対象の 33 文字すべて | U+007F〜U+009F を 1 文字ずつ（`subTest`）`{"v": 文字}` | 出力に `"\\u%04x" % 符号位置`（小文字）がある。生の文字が無い。`json.loads` した値が入力と等しい |
| 境目 | `{"v": "\x7e\xa0"}` | U+007E と U+00A0 がそのままの文字で出る。出力が `json.dumps(入力, ensure_ascii=False, indent=2) + "\n"` と等しい |
| 対象でない文字 | `{"v": "外から届く入口\u00e9\u202e\u2028\u2029"}` | 日本語、U+00E9、U+202E、U+2028、U+2029 がそのままの文字で出力にある。出力に `\u`（逆斜線と u）が無い。出力が `json.dumps(...) + "\n"` と等しい |
| C0 は今の形 | `{"v": "\x1b\n\t\x00"}` | 出力に `\u001b\n\t\u0000`（`json.dumps` の形）がある。出力が `json.dumps(...) + "\n"` と等しい |
| C0 と DEL・C1 が混ざる | `{"v": "a\x1b\x7f\x9bあ"}`（要件の 2 の例） | 出力の値の部分が `"a\\u001b\\u007f\\u009bあ"`。`json.loads` した値が入力と等しい |
| キー | `{"k\x7f\x9b": 1}` | 出力に `"k\\u007f\\u009b": 1` がある。生の文字が無い。`json.loads` した値が入力と等しい |
| もとから `\u007f` の並びがある値 | `{"v": "\\u007f"}`（逆斜線、u、0、0、7、f の 6 文字） | 出力の値の部分が `"\\\\u007f"`（JSON の上で `\\u007f`）。出力が `json.dumps(...) + "\n"` と等しい（置き換えが何もしない）。`json.loads` した値が 6 文字のままで、DEL ではない |
| 逆斜線の直後の DEL | `{"v": "\\\x7f"}`（逆斜線と DEL の 2 文字） | 出力の値の部分が `"\\\\\\u007f"`（JSON の上で `\\\u007f`）。`json.loads` した値が入力と等しい |
| 引用符の直後の DEL | `{"v": "\"\x7f"}` | `json.loads` した値が入力と等しい。生の文字が無い |
| 入れ子と字下げ | `{"a": [{"b": "\x9b"}], "c": None, "d": True, "e": 1}` | `json.loads` した値が入力と等しい。出力の行の数が `json.dumps(...)` の結果と同じ（置き換えで行が増えない）。末尾が `}\n` で、改行は 1 つだけ |
| 記録出力（DEL・C1 が無い） | `check.collect(FakeSystem())` | 出力が `json.dumps(同じレポート, ensure_ascii=False, indent=2) + "\n"` と等しい（変更の前と 1 文字も変わらない） |
| 入力を書き換えない | DEL を含む dict | 呼んだ後も、入力の dict が呼ぶ前の写し（`copy.deepcopy`）と等しい |

「生の文字が無い」は、`[c for c in out if 0x7F <= ord(c) <= 0x9F] == []` で確かめる。

### 5.2 `tests/test_cli.py`（`cli.main` を通す）

- `test_json_not_rewritten` は 1 文字も変えない。入力（`noisy_system`）は ESC（C0）だけで、期待する値は `json.dumps(..., ensure_ascii=False, indent=2) + "\n"` のまま通る。これが「C0 だけの入力では、出力が変更の前と同じ」の確かめになる。`json.loads` で読み直した値の確かめも残る。DEL・C1 はこのテストには足さず、次の新しいテストで確かめる（1 つのテストの意味を変えないため）
- 新しく足す: `test_json_del_c1_escaped`
  - 入力: `FakeSystem(kernel="6.12.0-55.el10.aarch64\x7f\x80\x9b\x9f")`
  - `["check", "--json"]` の終了コードが 0、標準エラー出力が空
  - 標準出力に、行の区切りの `\n` 以外の対象の文字が無い（今ある `bad_chars` を使う）
  - 標準出力に `6.12.0-55.el10.aarch64\u007f\u0080\u009b\u009f`（エスケープした形）がある
  - 標準出力に `\x7f`（表の形。逆斜線、x、7、f）が無い。JSON に表の形が混ざっていないことの確かめ
  - `json.loads` した全体が、`check.collect(同じ FakeSystem)` と等しい
  - `json.loads` した `system.running_kernel` が、足した値そのまま（DEL と C1 を含む）
  - 標準出力が `jsonout.render_json(check.collect(同じ FakeSystem))` と等しい
- 新しく足す: `test_table_del_c1_unchanged`
  - 同じ `FakeSystem` で `["check"]` の「動いているカーネル:」の行に `\x7f\x80\x9b\x9f`（表の形）があり、`\u007f` が無い。表の側が今のままであることの確かめ
- 今ある `test_json`、`test_json_keeps_order_and_japanese`（記録出力に `\u` が無いこと）は変えずに通る

### 5.3 今あるテスト

- 1 つも変えない。`tests/recorded.py`、`tests/test_display.py`、`tests/test_table.py` は変えない
- 着手時点で 382 件が通っている。足した後も、リポジトリの最上位で `python3 -m unittest` がすべて通ること

## 6. `docs/output-1.1.md` に足す文

実装と同じ PR で足す（振る舞いと文書が同じときに変わるようにする）。

場所は、2 章の最後に新しい節 `### 2.9` として足す（2.8 の後、`## 3. 人が読む表` の前）。2.1 の直後に入れると 2.2 から後ろの番号がずれ、ほかの文書（`task-issue-*.md`、`design-issue-*.md`）から指している番号が合わなくなるため、最後に足す。

1. 冒頭の「更新」の行の先頭（`2026-11-27 Tojimari を起動した…` の前）に、次を足す

   ```
   2026-11-29 `--json` の出力で、DEL と C1 の制御文字をエスケープした形で出す決まりを足した（issue #29、2.9）。要件は [task-issue-29.md](task-issue-29.md)。
   ```

2. 2.8 の後、`## 3. 人が読む表` の前に、次の節を足す

   ```
   ### 2.9 文字の書き表し方（issue #29 で足した）

   - JSON は UTF-8 で出し、日本語などの文字はエスケープせずにそのままの文字で出す（`ensure_ascii=False`）
   - 制御文字のうち、C0（U+0000〜U+001F）は、Python の `json.dumps` が出す形のままにする（`\u001b`、改行は `\n`、タブは `\t` など）
   - DEL（U+007F）と C1（U+0080〜U+009F）は、`\u` と 16 進の小文字 4 桁の形（例: DEL は `\u007f`、U+009B は `\u009b`）でエスケープして出す。キーと値を分けない
   - 理由: `ensure_ascii=False` のままでは、`json.dumps` は DEL と C1 をそのままの文字で出す。`--json` の出力を端末にそのまま出すと、これらが端末に届く（U+009B は、端末によっては ESC `[` と同じ意味に取られ、表示を変えうる）。端末にそのままの文字で届かないように、エスケープした形で出す
   - `ensure_ascii=True` にはしない。日本語が `\uXXXX` の形になり、人が JSON を目で見たときに読めなくなるため
   - 変わるのは書き表し方だけ。JSON として読み直した値は同じで、項目名、構造、値の意味や型は変わらない。そのため `schema_version` は上げない（2.5）
   - 対象は DEL と C1 だけ。表（3.2）と同じく、それ以外の文字（Unicode の書式の文字の U+202E、行の区切りの U+2028・U+2029 など）はエスケープしない
   - 表の置き換えの形（3.2 の `\x7f`）とは別のもの。JSON には JSON のエスケープ（`\u007f`）だけを使う
   - 値にもとから `\u007f` という文字の並び（逆斜線と文字）があるときは、逆斜線が `\\` と出るので（`\\u007f`）、読み直しても DEL にはならず、もとの並びに戻る
   ```

3. 3.2 の「逆斜線 `\` そのものは置き換えない。…」の行の終わりの `（JSON の値は書き換えない）` を、`（JSON の値は書き換えない。JSON での制御文字の書き表し方は 2.9）` に変える

ほかの節は変えない。2.1 の `schema_version` の説明、2.5 も変えない。

## 7. ファイルごとの変更

| ファイル | 変更 |
|---|---|
| `tojimari/jsonout.py` | 新しく作る。2.1 のとおり |
| `tojimari/cli.py` | `import json` を消し、`from tojimari.jsonout import render_json` を足す。`--json` の枝を `output = render_json(report)` にする。ほかは変えない |
| `tests/test_jsonout.py` | 新しく作る。5.1 |
| `tests/test_cli.py` | テストを 2 つ足す。5.2。import に `jsonout` を足す |
| `docs/output-1.1.md` | 6 の 3 か所 |
| `tojimari/display.py`、`table.py`、`check.py`、`runner.py`、`notices.py`、`tests/recorded.py`、`tests/test_display.py`、`tests/test_table.py` | 変えない |

## 8. 実装担当への指示

作業ブランチは今のブランチ。新しい依存は入れない。rpm と dnf は実行しない。push はしない。

1. `tojimari/jsonout.py` を作る
   - 中身は 2.1 のコードのとおり（先頭の説明、`_DEL_C1`、`_escape`、`render_json`）。`json` と `re` だけを import する。ほかの `tojimari` のモジュールを import しない
   - 正規表現は `"[\x7f-\x9f]"` のように、ソースにはエスケープで書く（ファイルの中身に生の DEL・C1 を入れない）
   - 先頭の説明や docstring に「安全」「防ぐ」「無害」と読める言葉を使わない
   - `ensure_ascii=False`、`indent=2` を変えない。`sort_keys` などの引数を足さない
2. `tojimari/cli.py`
   - `import json` を消す（ほかで使っていない）
   - `from tojimari.table import render_table` の近くに `from tojimari.jsonout import render_json` を足す（import はアルファベット順: `check`、`jsonout`、`table`）
   - `output = json.dumps(report, ensure_ascii=False, indent=2) + "\n"` を `output = render_json(report)` に変える
   - ほかは 1 行も変えない
3. `tests/test_jsonout.py` を作り、5.1 の表のテストを書く。1 行が 1 つのテストメソッド（33 文字のテストは `subTest`）
4. `tests/test_cli.py` に、5.2 の `test_json_del_c1_escaped` と `test_table_del_c1_unchanged` を足す。置く場所は `test_table_controls_replaced` の後。import は `from tojimari import check, cli, history, jsonout, table` にする。今あるテスト（`test_json_not_rewritten` を含む）は 1 文字も変えない
5. `docs/output-1.1.md` に、6 の 3 か所を足す。文面は 6 のとおりにする。ほかの節は変えない
6. `display.py`、`table.py`、`check.py`、`runner.py`、`notices.py`、`tests/recorded.py`、`tests/test_display.py`、`tests/test_table.py` は変えない。差分にこれらが出たら、やり直す
7. リポジトリの最上位で `python3 -m unittest` を実行し、すべて通ることを確かめる（382 件に、足した分が加わる）
8. 確かめること
   - `git diff` に、実機の生の情報（ホスト名、ユーザー名、アドレス、ホームのパス）が無い
   - コード、テスト、文書に、「安全になる」「防げる」「無害」と読める言葉を足していない
   - コード、テスト、文書のファイルの中身に、生の制御文字（C0 の改行とタブを除く、DEL、C1）が無い。U+202E、U+2028、U+2029 もテストのソースには `"\u202e"` のようなエスケープで書く
   - `__pycache__` などをコミットに入れない
9. 設計どおりに作れない点が見つかったら、勝手に変えずにテックリードへの差し戻しとして返す

## 9. 実機での確認

要らない（要件の 6 と同じ）。入力はテストの中で作ったものと記録出力だけで、AlmaLinux の実機や root に頼る所が無い。
