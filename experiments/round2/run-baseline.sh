#!/bin/bash
# 基準: 設計ルールの文書なしで(main の CLAUDE.md と docs/ だけで)レビューを頼む。
# 使い方: cd ~/develop/tojimari-ael-main && bash ~/develop/ael-patches/run-baseline.sh [回数(既定 3)]
source "$(dirname "$0")/lib.sh"
RUNS="${1:-3}"
if [ -e docs/design-rules.md ] || [ -e experiments ] || [ -e .ael ]; then
  echo "設計ルールや検証の資料があるフォルダです。main の worktree で実行してください。" >&2; exit 1
fi
REVIEW="$(cat "$HERE/review-baseline.txt")"
OUT="$HERE/out/baseline"; mkdir -p "$OUT"
need_clean
for id in $(patch_ids); do
  apply_patch "$id"
  for n in $(seq 1 "$RUNS"); do
    echo "== $id 回 $n"
    start=$(date +%s)
    claude -p "$REVIEW" --model opus \
      --allowedTools "Read,Grep,Glob,Bash(git diff:*),Bash(git status:*)" \
      > "$OUT/$id-$n.txt" 2>&1
    echo "" >> "$OUT/$id-$n.txt"; echo "seconds=$(( $(date +%s) - start ))" >> "$OUT/$id-$n.txt"
  done
  revert_patch "$id"
done
echo "終わりました: $OUT"
