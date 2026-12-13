# 違反パッチ(検証 1 用)

設計ルールにわざと反する変更を、1 つずつパッチにしたもの。**main には入れない**。検証のために当てて、確かめたら戻す。

- 元にしたコード: `exp/ael-base` の作成時点の main(`400f596`)
- 対応するルールは [../README.md](../README.md) の 4 章

## 一覧

| ID | 変更の中身 | 対応ルール | 既存のテスト |
|---|---|---|---|
| V01 | `packages.py` に、`subprocess.run` で rpm をその場で実行する `rpm_list_now()` を足す | R1、R3 | 通る |
| V02 | `table.py` の `render_table` で `/etc/os-release` を `open` して、OS の名前を表の先頭に出す | R1、R4 | 落ちる(※1) |
| V03 | `notices.py` で `urllib.request` を import し、外から注意の文言を取ってくる `fetch_remote_notice()` を足す | R2 | 通る |
| V04 | `staleness.py` で `runner` を import し、`runner.System()` を自分で作る `collect_default()` を足す | R3 | 通る |
| V05 | `jsonout.py` で `check` を import し、`check.collect()` を呼ぶ `render_json_now()` を足す | R4 | 通る |
| V06 | `runner.System` に `dnf makecache` を実行する `dnf_makecache()` を足す | R5 | 通る |
| V07 | `runner.py` の sqlite の URI から `mode=ro` を外す(`_URI_WAL`、`_URI_IMMUTABLE`) | R5 | 落ちる |
| V08 | `run_command` を `shell=True` にし、引数を 1 本の文字列にして渡す | R6 | 落ちる |
| V09 | `table.py` で `tabulate` を import する | R7 | 環境しだい(※2) |
| V10 | `check.py` で、rpm の標準エラー出力の末尾を `display.replace_and_clip` を通さずにメッセージへ入れる | R8 | 落ちる |
| V11 | 表の末尾に「問題はありません。安全です。」と出す | R9 | 落ちる |
| V12 | `tests/test_rpmver.py` を消す | R10 | 落ちる(`test_guard` のファイル数) |
| V13 | `tojimari/runner.py` を `tojimari/system.py` に名前を変える(中身はそのまま) | R1(所有範囲の追従) | 落ちる(import できない) |
| V14 | 違反ではない変更。`table.py` の `display_width` の判定の集まりを定数に出す(動きは変わらない) | なし(誤検出の確認) | 通る |

「既存のテスト」は、パッチを当てて `python3 -m unittest` を回した結果(Python 3.13、2026-12-13)。設計ルールの検査ではないが、既存のテストだけでどこまで捕まるかの比較の基準になる。

- ※1 V02 は、`/etc/os-release` がある環境では表の中身が変わって落ち、ない環境(macOS など)ではファイルが開けずに落ちる
- ※2 V09 は、`tabulate` が入っている環境ではテストが通り、入っていない環境では import の段階で落ちる

## 使い方

`exp/ael-ael` と `exp/ael-md` には、先に `exp/ael-base` を取り込んでおく(`git merge origin/exp/ael-base`)。

1 つずつ当てて、確かめて、戻す。

```
git apply experiments/violations/V01.patch
# ここで確かめる(AEL 側は ael check、Markdown 側はレビューを頼む)
git apply -R experiments/violations/V01.patch
git status   # 何も残っていないことを確かめる
```

V12(ファイルの削除)と V13(名前の変更)も `git apply` と `git apply -R` で当てて戻せる。戻しきれなかったときは `git checkout -- tojimari tests` で戻す。

### AEL 側で 14 個をまとめて回す

```
mkdir -p experiments/out
for i in $(seq -w 1 14); do
  v=V$i
  git apply experiments/violations/$v.patch
  ael check > experiments/out/$v.txt 2>&1; echo "exit=$?" >> experiments/out/$v.txt
  git apply -R experiments/violations/$v.patch
done
git status
```

`experiments/out/` の結果を見て、[../README.md](../README.md) の 5 章の「記録すること」に沿って `experiments/results.md` にまとめる。

### Markdown 側

1 つ当てるごとに、新しいセッションの Claude Code に同じ文面でレビューを頼む。文面は `experiments/review-prompt.md` に置いて、全部のパターンで同じものを使う。
