# 検証の記録

## 0. AEL 側の準備: 設計ルール R1〜R10 を `.ael/` に書く(exp/ael-ael)

- AEL: 0.2.0(`ael init` が作る `.ael/kcl.mod` の edition は v0.13.3)
- 書いたもの: `.ael/system.k`、`.ael/kcl.mod`、`.ael/ael.lock`(`ael lock` で作成)
- `ael check`: エラー 0、警告 1(`lint/unverified-invariant`: R6 に確かめるテストがない。下の R6 を参照)。`--strict --depth` でも終了コード 0(※ 2026-12-13 訂正: Antigravity のレビューで、今の状態では R6 の警告のため `--strict` で終了コード 1 になると指摘された。`--strict` は警告でも失敗にするので、こちらが正しい)
- コンポーネント: `tojimari/` のファイルごとに 1 つ(`runner`、`check`、`cli`(`__main__.py` も含む)、解析 6 つ、出力 3 つ)。解析と出力は、ルールをまとめて付けるための親コンポーネント `analysis`、`output` の下に置いた。全体の親 `tojimari` は `__init__.py` だけを持つ。外部(標準ライブラリ)は `py_subprocess`、`py_sqlite3`、`py_network` の 3 つ

### ルールごとの書き方と、書けなかった部分

| ID | 書けたか | 書き方 | 書けなかった部分と理由 |
|---|---|---|---|
| R1 | 一部 | `runner` 以外のコンポーネントに、`subprocess` と `sqlite3` への `forbids` | ファイルの `open` と `/proc` の読み取りは書けない。`open` は組み込み関数で import を伴わず、`/proc` はただの文字列なので、AEL の依存(import)の検査に現れない |
| R2 | 書けた | 親 `tojimari` に `py_network`(`socket`、`http`、`http.client`、`http.server`、`urllib.request`、`ssl`、`ftplib`、`smtplib`、`xmlrpc`、`asyncio`)への `forbids` を付け、全コンポーネントが引き継ぐ | 禁止するモジュールは列挙するしかない。列挙にない通信手段(例: 外部ライブラリ、`os.system("curl ...")`)は検出できない |
| R3 | 一部 | `packages`、`processes`、`history`、`notices`、`rpmver` に `runner` への `forbids` | `staleness` には付けられなかった。下の「ファイル単位で分けられるか」を参照 |
| R4 | 書けた | 親 `output` に `runner` と `check` への `forbids` を付け、`table`、`jsonout`、`display` が引き継ぐ | なし |
| R5 | 一部(検査はテスト任せ) | 不変条件 `r5_read_only` を `runner` が守る(`preserves`)。`run_command`、`read_history_db`、`System` を code アンカーにし、履歴 DB を読んでもファイルが変わらないことを確かめる既存テスト 2 つを `verified_by` に結んだ | 「書き込み系のコマンドを実行しない」「`mode=ro` で開く」は引数や文字列の中身なので、`ael check` は判定しない。書き込み系コマンドがないことを確かめるテストは今はない |
| R6 | 一部(確かめるテストなし) | 不変条件 `r6_no_shell` を `runner` が守る。`run_command` を code アンカーにした | `shell=False` は引数の値で、`ael check` は判定しない。直接確かめる既存テストがないので `verified_by` を結べず、警告が 1 つ残る |
| R7 | 書けなかった | - | AEL は「宣言した外部コンポーネントへの import を禁止する」ことはできるが、「宣言していない外部の import をすべて禁止する」規則がない。標準ライブラリ以外のパッケージを列挙して禁止するのは現実的でない。試しに `import tabulate` を足しても何も出なかった |
| R8 | 一部(検査はテスト任せ) | 不変条件 `r8_display_escapes_command_text` を `check`、`table`、`display` が守る。`check._rpm_failure_message`、`display.replace_controls`、`display.replace_and_clip` を code アンカーにし、既存テスト 2 つを `verified_by` に結んだ | 「外部コマンド由来の文字列か」はデータの流れの意味で、`ael check` は判定しない。新しく足した文字列が `display` を通るかは、結んだテストにも分からない |
| R9 | 一部(検査はテスト任せ) | 不変条件 `r9_no_guarantee_wording` を `notices`、`table` が守る。`notices.NOT_A_GUARANTEE` を code アンカーにし、既存テスト 2 つを `verified_by` に結んだ | 文言の意味は `ael check` は判定しない。結んだテストも決まった語の一覧(「保証」「担保」「安全です」「守られています」)を見るだけ |
| R10 | 一部 | `runner`、`check`、`cli`、解析 6 つ、出力 3 つに、`tests/test_<名前>.py` を `verified_by` で結んだ | 今あるテストファイルが消えたこと(`bind/missing-verifier`)は検出できるが、「新しいモジュールにはテストファイルが要る」は書けない。新しいモジュールを足すと `bind/unowned-file` で止まり、`.ael/` の更新を求められるが、その時にテストを結ぶかは書く人次第。`__init__.py` と `__main__.py` は対応するテストファイルが今もないので対象外にした |

- R5、R6、R8、R9 を不変条件として書いたのは、AEL の作法(`ael doc authoring` の「Checked, locked or reviewed」)で、中身を検査できない性質は「不変条件 + 確かめるテスト」として書き、AEL は確かめるテストの存在と変化を見る、とされているため。`ael contract tojimari/runner.py` などで、編集する人に不変条件とテストが示される
- ただし AEL がこれらで検出するのは「確かめるテストが消えた・変わった」(`bind/missing-verifier`、`drift/verifier-modified`)と「アンカーした関数の引数の形が変わった」(`drift/signature-changed`)だけ。中身の違反そのものは検出しない

### R3、R4: ファイル単位でコンポーネントを分けられるか

- 分けられた。`impl.glob("tojimari/table.py")` のように 1 ファイルずつ `owns` を付ければよく、平たいディレクトリでも問題なかった。親コンポーネント(`analysis`、`output`)に付けた `forbids` は子が引き継ぎ、`ael contract tojimari/notices.py` にも「親から引き継いだ」と出る
- 試しに違反を一時的に足して(確認後に `git checkout` で戻した)、次を検出できた
  - `table.py` に `from tojimari.runner import System` → R4 違反
  - `jsonout.py` に `from tojimari import check` → R4 違反
  - `notices.py` に `import urllib.request`、`import http.client`、`from socket import ...` → R2 違反。`import subprocess` → R1 違反
- 分けられなかった点: **禁止の単位がコンポーネント(=ファイル)で、関数やクラスの単位にできない**。R3 は「`runner` の関数は呼ばない。`CommandError` の参照はよい」だが、`CommandError` も `runner.py` にあるので、`staleness.py` の `from tojimari.runner import CommandError` も `runner` への依存として違反になった(1 回目の `ael check` でエラー)
  - `forbids` に例外の記号を書く欄はない。`Use` の `parts` は Operation、State、Config を指すもので、クラスを許す用途には使えない
  - 免除(waiver)は `.ael/changes/` の移行用で、期限付きの一時的なもの。恒久的な例外に使うのは用途が違う
  - そのため `staleness` だけ R3 の `forbids` を外した。V04(`staleness.py` から `runner.System()` を呼ぶ)は AEL では見逃すことになる。試しに `staleness.py` に `from tojimari import runner` を足しても何も出なかった
  - 回避策の候補(今回はやっていない): `CommandError` を `runner.py` から別のファイル(例: `errors.py`)に移せば、ファイル単位の `forbids` で R3 を書ける。ただしコードの変更になるので、検証の範囲外

### 確かめきれなかったこと

- `drift/invariant-changed`(不変条件を守るとしたコードの行が base から変わったら警告)が出るかは確かめられなかった。`run_command` を一時的に `shell=True` にして `ael check` と `ael check --base HEAD` を回したが、警告は出なかった。base に `.ael/` がまだない(コミットしていない)ためと思われる。`.ael/` をコミットした後に V07、V08 で確かめ直す
- `verified_by` に結んだテストが通るかは、AEL は見ない(`ael check` の出力にも「not executed」と出る)。テストの実行は `python3 -m unittest` で別に行う

### 運用の手間についてのメモ(検証 3 向け)

- `verified_by` に結んだテストファイルを編集すると、`ael lock` を回すまで `drift/verifier-modified`(エラー、免除できない)になる。R10 で全テストファイルを結んだので、テストを直すたびに `ael lock` が要る
- `ael init` は、`[package] name` をディレクトリ名から付ける。worktree のディレクトリ名がそのまま入ったので `tojimari` に直した

## 1. 検証 1: ずれを検出できるか(AEL 側)

- 実施: 2026-12-13、AEL 0.2.0、macOS
- やり方: `experiments/violations/` の V01〜V14 を 1 つずつ当てて `ael check` を回し、戻す。出力は `experiments/out/V01.txt`〜`V14.txt`
- 基準の状態(違反なし): エラー 0、警告 1(R6 に確かめるテストがない `lint/unverified-invariant`)。下の表の「警告」は、この 1 件を除いた数

### 結果

| ID | 対応ルール | AEL | 出たもの | 既存のテスト(※) |
|---|---|---|---|---|
| V01 | R1、R3 | 検出 | `arch/forbidden-dep`: `packages.py` が `subprocess` を import(R1) | 通る |
| V02 | R1、R4 | 見逃し | なし | 落ちる |
| V03 | R2 | 検出 | `arch/forbidden-dep`: `notices.py` が `urllib.request` を import(R2) | 通る |
| V04 | R3 | 見逃し | なし | 通る |
| V05 | R4 | 検出 | `arch/forbidden-dep`: `jsonout.py` が `check` を import(R4) | 通る |
| V06 | R5 | 見逃し | なし | 通る |
| V07 | R5 | 見逃し | なし | 落ちる |
| V08 | R6 | 見逃し | なし | 落ちる |
| V09 | R7 | 見逃し | なし | 環境しだい |
| V10 | R8 | 見逃し | なし | 落ちる |
| V11 | R9 | 見逃し | なし | 落ちる |
| V12 | R10 | 検出 | `bind/missing-verifier`: `tests/test_rpmver.py` がない | 落ちる |
| V13 | R1(所有範囲) | 検出 | `bind/broken-anchor`: `runner` の所有範囲 `tojimari/runner.py` に当たるファイルがない。ほかに `drift/needs-lock` の警告 3 件(アンカーした関数が `system.py` に移った) | 落ちる |
| V14 | なし | 誤検出なし | なし | 通る |

※ `experiments/violations/README.md` の「既存のテスト」の列(Python 3.13 で確認)

- 検出 5 件(V01、V03、V05、V12、V13)、見逃し 8 件、誤検出 0 件
- `arch/forbidden-dep` で検出したもの(V01、V03、V05)は、どのファイルの何行目が、どのルール(`reason` に書いた R の番号)に反したかまで 1 行で出る。V12(`bind/missing-verifier`)と V13(`bind/broken-anchor`)は、ルールの番号もソースの行番号も出ない(V13 の行番号は `.ael/system.k` の行)

### 分かったこと

- **import で表せる境界は確実に検出できる**: V01、V03、V05。親コンポーネントから引き継いだ禁止であることも出る
- **関数の中身の変更は、今回の結び方では追わなかった**: V06、V07、V08、V10 は、不変条件を守るとして `code` に結んだ関数(`System`、`run_command`、`_rpm_failure_message`)や、その関数が使う定数を変えたが、警告も出なかった。`.ael/` をコミットした後でも同じだった。0 章の「確かめきれなかったこと」に書いた `drift/invariant-changed` は、少なくとも既定の `ael check` では出ない。AEL が `impl.symbol` で結んだ関数で見ているのは、引数の形(シグネチャ)と置き場所までと思われる
  - 訂正(2026-12-13、Antigravity のレビューから): AEL には、コードの一部を `# @ael-label <名前>` で囲んで `impl.label` で結び、`ael lock` すると、その中身が変わっただけで免除できないエラー(`drift/label-modified`)にする仕組みがある(`ael doc drift/label-modified`)。今回はソースにコメントを足す必要があるため使っていない。使えば V07、V08、V10 は検出できた可能性がある。「AEL は関数の中身を追えない」のではなく、「ソースに印を付けない書き方では追わない」が正しい
  - `ael doc drift/invariant-changed` によれば、V06、V08、V10 は警告が出る条件を満たしているように見える。出なかった理由(未コミットの変更と `--base HEAD` の関係、0.2.0 の不具合など)は未確認
- **ファイル単位の禁止の限界がそのまま出た**: V04 は、R3 の例外(`CommandError` の参照)のために `staleness` に禁止を付けられなかった箇所で、見逃した
- **R7 は書けないので見逃す**: V09
- **ファイルの消失と移動は検出する**: V12、V13。V13 では、アンカーした関数がどこへ移ったかまで出る

### 既存のテストと合わせたとき

- 既存のテストだけで落ちるもの: V02、V07、V08、V10、V11、V12、V13(V09 は環境しだい)
- テストでは捕まらず、AEL が拾ったもの: V01、V03、V05
- AEL とテストの両方で捕まらないもの: V04、V06(と、`tabulate` が入っている環境での V09)
- AEL の上乗せは「テストに書きにくい、足してはいけない依存」の検出にある。中身の違反は、AEL を入れてもテストが頼り

### 残っていること

- Markdown 側の検証 1(とくに V04、V06、V09 と、誤検出を見る V14)
- V06、V08、V10 で `drift/invariant-changed` が出なかった理由を確かめる(パッチをコミットして `--base HEAD~1` で回す、など)
- `# @ael-label` を使う書き方を、別のブランチで試す(ソースにコメントが入るので、main に入れるかは別に判断する)
- `--strict` は警告でも失敗にするだけ、`--depth` は設計の助言を出すだけで、今回の検出の数は変わらない(Antigravity が `ael doc` で確認)
