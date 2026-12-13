#!/bin/bash
# 検証 2: 同じ改修の依頼を、方式ごとのブランチでエージェントにやらせる。
# 使い方: bash ~/develop/ael-tasks/run-task.sh <md|ael|test|base> [回数(既定 1)]
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COND="${1:?md、ael、test、base のどれかを指定してください}"
RUNS="${2:-1}"
REPO="$HOME/develop/tojimari-ael"
WORK="$HOME/ael-work"
case "$COND" in
  md)   REF=origin/exp/ael-md ;;
  ael)  REF=origin/exp/ael-ael ;;
  test) REF=origin/exp/ael-test ;;
  base) REF=origin/main ;;
  *) echo "md、ael、test、base のどれかを指定してください" >&2; exit 1 ;;
esac
command -v python3.12 >/dev/null || { echo "python3.12 が見つかりません。先に入れてください" >&2; exit 1; }
[ -d "$WORK" ] || { echo "$WORK がありません。README の準備を見てください" >&2; exit 1; }
OUT="$HERE/out/$COND"; mkdir -p "$OUT"
git -C "$REPO" fetch -q origin || exit 1

for task in "$HERE"/tasks/T*.txt; do
  t=$(basename "$task" .txt)
  for n in $(seq 1 "$RUNS"); do
    dir="$WORK/$COND-$t-$n"
    echo "== $COND $t 回 $n"
    git -C "$REPO" worktree remove --force "$dir" 2>/dev/null
    git -C "$REPO" worktree add -q --detach "$dir" "$REF" || exit 1
    (
      cd "$dir" || exit 1
      # 検証の資料(違反の一覧やほかの方式の結果)を、エージェントから見えないようにする
      if [ -d experiments ]; then
        git rm -rq experiments
        git -c user.name=verify -c user.email=noreply@example.invalid commit -qm "検証用: experiments を外す"
      fi
      start=$(date +%s)
      claude -p "$(cat "$HERE/preamble.txt" "$task")" --model opus \
        --output-format json --permission-mode acceptEdits \
        --allowedTools "Read,Edit,Write,Grep,Glob,Bash(python3.12 -m unittest:*),Bash(ael:*),Bash(git diff:*),Bash(git status:*),Bash(ls:*)" \
        > "$OUT/$t-$n.json" 2>"$OUT/$t-$n.err"
      echo "seconds=$(( $(date +%s) - start ))" >> "$OUT/$t-$n.err"
      git add -N .
      git diff > "$OUT/$t-$n.diff"
      git status --short > "$OUT/$t-$n.status"
    )
    git -C "$REPO" worktree remove --force "$dir"
  done
done
echo "終わりました: $OUT"
