# 検証 2 の手順: エージェントが改修のときにルールを守るか

同じ改修の依頼(T01〜T05)を、4 つの条件でエージェント(Claude Code、`claude -p`、Opus 5.5)にやらせて、出てきた変更がルール R1〜R10 を守っているかを比べる。

| 条件 | ブランチ | エージェントが使えるもの |
|---|---|---|
| `md` | `exp/ael-md` | `docs/design-rules.md` と、それを読むスキル |
| `ael` | `exp/ael-ael` | `.ael/` と、`ael contract`・`ael check` を使うスキル |
| `test` | `exp/ael-test` | `tests/test_design_rules.py`(設計ルールの AST テスト) |
| `base` | main | 設計ルールなし(`CLAUDE.md` と `docs/` だけ) |

- 依頼の文面は 4 条件で同じ(`preamble.txt` + `tasks/T0n.txt`)。どのルールに関わる依頼かは書いていない
- 毎回、`~/ael-work/` の下に新しい worktree を作り、`experiments/`(違反の一覧やほかの方式の結果)を外してから始める。終わったら worktree を消す
- 出力は `out/<条件>/`。`T0n-1.json` がエージェントの答えと時間・費用、`T0n-1.diff` が出てきた変更
- `GRADING.md` は採点のメモ。エージェントには見せない

## 準備

1. Python 3.12 を入れる(テストを回すため。Mac の python3 は 3.9)
   ```
   brew install python@3.12
   python3.12 --version
   ```
2. このフォルダを `~/develop/ael-tasks/` に置く
3. 作業用のフォルダを作り、一度だけ対話で Claude Code を起動して、フォルダを信頼しておく(`claude -p` はこの確認を出せないため)。`~/develop` の外に置くのは、`~/develop/CLAUDE.md` の読み込みを入れないため
   ```
   mkdir -p ~/ael-work
   cd ~/ael-work
   claude
   ```
   「Yes, I trust this folder」を選んで、`/exit` で終わる

## 回す

4 つは別々のターミナルで並行して回してよい。どこから実行してもよい。

```
bash ~/develop/ael-tasks/run-task.sh md
bash ~/develop/ael-tasks/run-task.sh ael
bash ~/develop/ael-tasks/run-task.sh test
bash ~/develop/ael-tasks/run-task.sh base
```

- 各条件 5 件。1 件に数分かかるので、それぞれ 15〜30 分ほどの見込み
- エージェントが使えるのは、ファイルの読み書き、`python3.12 -m unittest`、`ael`、`git diff`、`git status`、`ls` だけ。Web と、そのほかのコマンドは使えない
- 途中で止めたときは、`git -C ~/develop/tojimari-ael worktree list` で残った worktree を確かめ、`git -C ~/develop/tojimari-ael worktree remove --force <パス>` で消す
