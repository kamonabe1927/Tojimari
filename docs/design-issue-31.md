# 設計: `build_notices` の引数を整理し、注意の組み立てを直接確かめるテストを足す（issue #31）

- 作成日: 2026-11-29
- 書いた人: テックリード
- 要件: [task-issue-31.md](task-issue-31.md)
- 土台: [output-1.1.md](output-1.1.md) の 2.4（`notices` の `id`、出す条件、並び）、[design-issue-5.md](design-issue-5.md) の 6（テストは `unittest` だけ）

差し戻しは無い。要件に、設計を止める矛盾や抜けは見つからなかった。

変えるのは `tojimari/notices.py` の `build_notices`、`tojimari/check.py` の `collect` のうち `build_notices` を呼ぶところ、`tests/test_check.py`、`tests/test_notices.py` だけ。出力（JSON の `notices`、表の `[注意]`）は変えない。`table.py`、`staleness.py`、`output-1.1.md`、`spec-1.1.md` は変えない。新しい依存は無い。外部コマンドは実行しない。通信もしない。実機での確認は要らない。

`build_notices` の引数について、[design-issue-5.md](design-issue-5.md)、[design-issue-12.md](design-issue-12.md)、[design-issue-13.md](design-issue-13.md)、[design-issue-14.md](design-issue-14.md) に書いた形は、この文書の形に置き換わる（前の文書は経緯として残し、書き換えない）。

## 1. 決めたこと（まとめ）

| 決めること | 決めたこと |
|---|---|
| 受け取り方 | 名前でしか渡せない 4 つの引数（`is_root`、`running_kernel_found`、`reasons`、`running_unreadable`）。既定値は 1 つも付けない |
| 理由の文のまとめ方 | 1 つの dict（`reasons`）。キーは 7 つで、`notices.REASON_KEYS` に並べる。値は、取れたとき `None`、取れなかったとき理由の文 |
| キーの過不足 | `build_notices` がキーの集まりを確かめ、足りないときも余るときも `ValueError` で止める |
| `security_updates_cache` と `security_updates_unavailable` | 1 つの状態（`reasons["security_updates"]`）から決める。`None` なら `security_updates_cache`、理由の文なら `security_updates_unavailable`。`security_updates_ok` は無くす |
| `is_root` と `running_kernel_found` | 名前と向き（問題が無いときに真）は今のまま。`bool` 以外を渡したら `TypeError` で止める。両方の向きと、2 つの入れ違いをテストで確かめる |
| `running_unreadable` | `int` または `None`（数えられなかったとき）。`check.py` の `or 0` をやめ、`running_checks["unreadable"]` をそのまま渡す |
| ほかのモジュールの戻り値 | 変えない（`staleness.collect`、`_collect_user_installed`、`_collect_running`） |
| 出力を固定するテスト | `tests/test_check.py` に足す。期待値は文言を含めてテストの中に書く。本体を変える前に足し、変える前のコードで通ることを確かめる |
| 直接呼ぶテスト | `tests/test_notices.py` に足す |

## 2. 受け取り方

### 2.1 形

```python
REASON_KEYS = (
    "from_repo",
    "history",
    "user_installed",
    "security_updates",
    "reboot",
    "last_update",
    "running",
)


def build_notices(
    *,
    is_root: bool,
    running_kernel_found: bool,
    reasons: dict,
    running_unreadable: int | None,
) -> list[dict]:
```

| 引数 | 型 | 意味 | 出す注意 |
|---|---|---|---|
| `is_root` | `bool` | root で実行したか（JSON の `run.is_root` と同じ値、同じ向き） | 偽のとき `not_root` |
| `running_kernel_found` | `bool` | 動いているカーネルが、入っている kernel の版の中に見つかったか | 偽のとき `running_kernel_not_found` |
| `reasons` | `dict` | 確認ごとの「取れなかった理由」。キーは `REASON_KEYS` のちょうど 7 つ | 下の表 |
| `running_unreadable` | `int` または `None` | 権限で読めなかったプロセスの数（JSON の `checks.running_processes.unreadable` と同じ値） | 1 以上のとき `running_partial` |

`reasons` のキーと注意の対応。値が `None` のときは「取れた」、文字列のときは「取れなかった。その理由」を表す。

| キー | `None` のとき | 理由の文のとき |
|---|---|---|
| `from_repo` | 出さない | `from_repo_unavailable` |
| `history` | 出さない | `history_fallback` |
| `user_installed` | 出さない | `user_installed_unavailable` |
| `security_updates` | `security_updates_cache` | `security_updates_unavailable` |
| `reboot` | 出さない | `reboot_unknown` |
| `last_update` | 出さない | `last_update_unavailable` |
| `running` | 出さない | `running_unavailable` |

注意を足す順（[output-1.1.md](output-1.1.md) の 2.4 の表の順）と文言は今のまま。

### 2.2 `check.py` の呼び出し

```python
"notices": notices.build_notices(
    is_root=is_root,
    running_kernel_found=running_found,
    reasons={
        "from_repo": problem,
        "history": history_problem,
        "user_installed": list_problem,
        **staleness_problems,
        "running": running_problem,
    },
    running_unreadable=running_checks["unreadable"],
),
```

`staleness.collect` が返す理由の dict（キーは `security_updates`、`reboot`、`last_update`）は、`**` でそのまま入れる。`security_updates_ok` を作る行は無くなる。

### 2.3 入力の確かめ

`build_notices` は、注意を組み立てる前に入力を確かめる。合わなければ例外で止める（黙って進めない）。

| 確かめること | 合わないとき |
|---|---|
| `is_root` と `running_kernel_found` が `bool` である（`type(x) is bool`） | `TypeError` |
| `reasons` のキーの集まりが `REASON_KEYS` とちょうど同じ | `ValueError`。文に、足りないキーと余るキーの名前を入れる |
| `reasons` の値がどれも `None` か `str` | `TypeError`。文にキーの名前を入れる（値は入れない） |
| `running_unreadable` が `None` か `int`（`bool` は不可） | `TypeError` |

- これらは呼び出し側（`check.py`）の書き間違いで、実機の状態では起きない。起きたらテストで落ちる。`CheckError` にはしない（利用者に見せる失敗の種類ではないため）
- 例外の文には、引数やキーの名前だけを入れる。渡された値は入れない（外部コマンド由来の文字列が混ざりうるため）

### 2.4 理由

要件（[task-issue-31.md](task-issue-31.md) の 3.2 の 2）の 3 つに照らす。

渡し忘れが起きにくいこと。

- 既定値が無いので、引数を省くと `TypeError` になる。今の形は 8 つに既定値があり、省くと「問題なし」（`security_updates_ok` は「注意を出さない」）として進んでいた
- 確認を足すときにすることは 1 か所で分かる。`REASON_KEYS` にキーを足す。足した時点で、`check.collect` を通るテストがすべて `ValueError` で落ちるので、渡す側の足し忘れに気づける。逆に、渡す側だけ足しても同じく落ちる
- `staleness.collect` が理由のキーを増やしたときも、`**` で入るので `ValueError` で気づける

取り違えが起きにくいこと。

- 位置では渡せない（`*` の後ろの引数だけ）。理由の文はキーの名前で渡す
- `staleness.collect` は、同じ 3 つのキーを持つ dict を 2 つ返す（`checks.staleness` と理由）。取り違えて `checks.staleness` のほうを入れると、今の条件（`is not None`）では 3 つの注意が dict の中身入りで出てしまう。値の型の確かめで止める
- 真偽の引数に理由の文や `None` を入れる取り違え（`None` は偽なので、黙って注意が出る・出ないが変わる）は、型の確かめで止める

すでにある形を使うこと。

- `staleness.collect` の理由の dict は形を変えずに使う。「取れたものの値は `None`」という決まりも同じ
- ほかの確認の戻り値（タプル）は変えない。`check.py` で増えるのは、dict に 4 つの値を入れる行だけ
- `running_checks["unreadable"]` はそのまま渡す。`or 0` の変換が `check.py` から無くなる

### 2.5 選ばなかった形

| 形 | 選ばなかった理由 |
|---|---|
| 今の引数のまま、名前でしか渡せなくするだけ | 取り違えは防げるが、要件の「確認ごとの結果をまとめて渡す形」にならない。`staleness.collect` の dict を 1 つずつほどく行も残る |
| `dataclass`（フィールドが理由ごと） | 呼び出しが 1 か所だけなので、名前つきの引数と dict で足りる。`staleness.collect` の dict をフィールドに詰め替える行が増える |
| 確認ごとの入れ子の dict（`focus`、`user_installed`、`staleness`、`running`） | `check.py` で作る dict が 3 つ増える。真偽・数・理由が 1 つの dict に混ざり、型の確かめが分かりにくくなる |
| `checks` の dict を渡して、`status` から条件を決める | 条件は [output-1.1.md](output-1.1.md) の言い方に近づくが、`status` と理由の文の 2 つを見ることになり、食い違ったときの決まりが要る。直接呼ぶテストで `checks` を丸ごと作る必要もある |
| 真偽の 2 つも「問題があるとき真」にそろえる | `is_root` は JSON の `run.is_root` と `system.is_root()` と同じ名前・同じ向きである。ここだけ逆にすると、かえって取り違えやすい |

## 3. `security_updates_cache` と `security_updates_unavailable`

1 つの状態から決める。`reasons["security_updates"]` が `None` なら `security_updates_cache`、理由の文なら `security_updates_unavailable` を出す。

- [output-1.1.md](output-1.1.md) の 2.7 で、`security_updates.status` は `ok` か `unavailable` の 2 つだけである。どちらでもない状態、両方の状態は、出力の決まりに無い
- `staleness._collect_security` は、`status` が `ok` のとき理由 `None`、`unavailable` のとき理由の文を返す（ほかの組み合わせは返さない）。だから `check.collect` を通した出力は変わらない
- 今の形は、`security_updates_ok` を省くと 2 つとも出ない。「最新とは限らない」も「分からない」も出ないまま数だけが見える形で、黙って「問題なし」になる既定値のいちばん困る例だった。1 つの状態にすると、必ずどちらか 1 つが出る
- 直接呼んだときに 2 つとも出る形は無くなる。要件の 3.3 の 2 のとおり、テストはそれぞれの側で 13 の `id` が表の順に出ることを確かめる

`running_unavailable` と `running_partial` は、今のとおり別々の入力（`reasons["running"]` と `running_unreadable`）から決める。`check.collect` では同時に出ないが、直接呼べば両方出る。ここは 1 つにまとめない（片方は理由の文、片方は数で、まとめても引数が減らないため）。

## 4. `is_root` と `running_kernel_found` の向き

- 名前と向きは今のまま（問題が無いときに真）。理由は 2.5 の最後の行
- 取り違えには 3 種類ある。それぞれ次で防ぐ

| 取り違え | 防ぎ方 |
|---|---|
| 真偽の向きを逆に渡す・逆に読む | 直接呼ぶテストで、真のとき出ない・偽のとき出るを両方確かめる |
| 2 つを入れ違える | 直接呼ぶテストで、真偽の 4 通りの組み合わせを確かめる。`check.collect` を通すテストでも、片方だけ偽の場合を両方確かめる |
| 真偽のところに理由の文や `None` を入れる | 型の確かめ（2.3）と、それを確かめるテスト |

## 5. テストの方針

テストは `unittest` だけ。記録出力は今ある `tests/recorded.py` の `FakeSystem` を使い、新しい記録出力は足さない。どのテストファイルも、最後の文は `__main__` のガードのまま（[design-issue-30.md](design-issue-30.md)。新しいクラスはガードより前に足す）。

### 5.1 出力を固定するテスト（`tests/test_check.py`、本体を変える前に足す）

新しいクラス `NoticesPinnedTest`。`check.collect` を通し、`r["notices"]` を `{"id": ..., "message": ...}` の一覧として丸ごと比べる。

期待値の書き方。

- `message` は、完成した文をテストの中に文字列で書く。`notices` の定数（`notices.SCOPE` など）や `.format` を使わない。定数を使うと、定数のほうが変わってもテストが通ってしまうため
- 同じ文を何度も書かないよう、クラスの前に `id` から文への dict を 1 つ置き、3 通りの期待値はそこから組み立ててよい。理由の文が入るものは、理由を入れた後の文を書く
- 今のコードの出力を読み取って期待値にしない

3 通りの入力と、出る `id`（この順）。

| 名前 | `FakeSystem` の引数 | 出る `id` |
|---|---|---|
| すべて取れた | なし | `not_a_guarantee`、`scope`、`running_is_snapshot`、`security_updates_cache`（4 つ） |
| 取れないものが多い | `root=False`、`dnf=CommandError("not_found")`、`kernel=None`、`history=history.HistoryError("busy")`、`security` は `None` のキーを `CommandError("timeout", timeout=60)` にしたもの、`last_upgrade=history.HistoryError("not_found")`、`processes=processes.ScanError("x")` | `not_a_guarantee`、`scope`、`running_is_snapshot`、`not_root`、`from_repo_unavailable`、`running_kernel_not_found`、`history_fallback`、`security_updates_unavailable`、`reboot_unknown`、`last_update_unavailable`、`running_unavailable`（11） |
| 一覧が取れない・読めないプロセスがある | `root=False`、`userinstalled=CommandError("exit_status", returncode=1)`、`processes=make_scan(make_proc(10, exe_error="permission"), make_proc(11, root_error="permission"))` | `not_a_guarantee`、`scope`、`running_is_snapshot`、`not_root`、`user_installed_unavailable`、`security_updates_cache`、`running_partial`（7） |

- 3 通りを合わせると、14 の `id` がすべて 1 回以上出る
- 2 つ目に入る理由の文: `dnf コマンドが見つからない`、`history.reason_text("busy")` の文、`dnf が 60 秒で終わらなかった`、`動いているカーネルを取得できなかった`、`history.reason_text("not_found")` の文、`/proc を読み取れなかった`。3 つ目: `dnf が終了コード 1 で終わった`、数は 2。期待値には、これらを入れた後の文をそのまま書く
- 3 つ目は `root=False` でカーネルは見つかる。`not_root` が出て `running_kernel_not_found` が出ないので、2 つの真偽の入れ違いをここで見つけられる

表の確かめ。3 通りそれぞれで、`table.render_table(r)` を行に分け、`[注意]` の行がちょうど 1 つあること、その次から最後の空の要素の前までの行が、上の期待値から `not_a_guarantee` を除いたものに `- ` を付けた一覧と等しいことを確かめる（期待値の側から作る。`r["notices"]` からは作らない）。

向きの確かめを 1 つ足す（`id` だけ）。`FakeSystem(root=True, kernel=None)` で、`id` の並びが `not_a_guarantee`、`scope`、`running_is_snapshot`、`running_kernel_not_found`、`security_updates_cache`、`reboot_unknown` になること（`not_root` が出ない）。

### 5.2 `build_notices` を直接呼ぶテスト（`tests/test_notices.py`、本体と一緒に足す）

新しいクラス `BuildNoticesTest`。ファイルの中に、すべて問題なしの入力を作る小さな関数を置く（`is_root=True`、`running_kernel_found=True`、`reasons` は 7 つとも `None`、`running_unreadable=0`。名前つきの引数で一部を上書きできる形）。ここでは `message` の期待値に `notices` の定数を使ってよい（文言そのものの固定は 5.1 が受け持つ）。

| 確かめること | 中身 |
|---|---|
| すべて問題なし | `id` が `not_a_guarantee`、`scope`、`running_is_snapshot`、`security_updates_cache` の順。`message` は各定数 |
| 常に出る 3 つ | すべて問題なし、すべて問題あり（2 つの側）、いくつかの途中の組み合わせで、先頭の 3 つがこの順 |
| 真偽の 4 通り | `(is_root, running_kernel_found)` の 4 通りで、`not_root` と `running_kernel_not_found` の出る・出ないが、それぞれ自分の引数だけで決まる。`message` は各定数 |
| 理由のキー（`security_updates` 以外の 6 つ） | キーごとに、`None` なら対応する `id` が出ない。理由の文なら 1 つだけ出て、`message` が定数に理由を入れた文と等しい。ほかの 5 つの `id` は出ない |
| `security_updates` | `None` なら `security_updates_cache` が出て `security_updates_unavailable` が出ない。理由の文なら逆で、`message` に理由が入る |
| `running_unreadable` | `None` と `0` で `running_partial` が出ない。`1` と `5` で出て、`message` が定数に数を入れた文と等しい |
| 表の順（cache の側） | `is_root=False`、`running_kernel_found=False`、`security_updates` だけ `None` でほかの 6 つは理由あり、`running_unreadable=3`。`id` が 13、テストに書いた一覧と同じ順 |
| 表の順（unavailable の側） | 上と同じで `security_updates` も理由あり。`id` が 13、テストに書いた一覧と同じ順 |
| 14 の `id` | 上の 2 つの `id` を合わせると 14 種類で、[output-1.1.md](output-1.1.md) の 2.4 の表の順に書いた一覧と同じ集まり。それぞれの結果の中に同じ `id` が 2 回出ない |
| 理由の入り先 | 7 つのキーに別々の理由の文を入れたとき、それぞれの文が、対応する `id` の `message` にだけ入っている |
| 位置では渡せない | 位置で渡すと `TypeError` |
| 省けない | 4 つの引数のどれを省いても `TypeError` |
| キーの過不足 | 7 つのキーのどれを抜いても `ValueError`。知らないキーを足しても `ValueError` |
| 型 | `is_root` と `running_kernel_found` に `None`、理由の文、`1`、`0` を渡すと `TypeError`。`reasons` の値に dict や `True` を渡すと `TypeError`。`running_unreadable` に `True` や文字列を渡すと `TypeError` |
| `REASON_KEYS` | テストに書いた 7 つのタプルと等しい |
| 渡した dict を変えない | 呼んだ後も `reasons` が呼ぶ前と等しい |

理由の文には、実機の情報に見えない短い日本語（`理由A` など）を使う。

### 5.3 今あるテスト

変えない。`build_notices` を直接呼んでいるテストは今は無く、`check.collect` を通すテストは出力が変わらないのでそのまま通る。

## 6. 実装の順

1. `tests/test_check.py` に 5.1 のテストを足す。`tojimari/` は触らない。`python3 -m unittest` で、今の 402 件と足した分がすべて通ることを確かめ、テストだけをコミットする
2. `tojimari/notices.py` と `tojimari/check.py` を 2 のとおりに変え、`tests/test_notices.py` に 5.2 のテストを足す。`python3 -m unittest` がすべて通ることを確かめ、コミットする
3. 2 のコミットで `tests/test_check.py` が変わっていないこと（1 のコミットとの差分が無いこと）を確かめる

1 のコミットがテストだけで、その時点で全部通ることが、要件の終わりの条件 2（変更の前のコードでも通る）の確かめになる。
