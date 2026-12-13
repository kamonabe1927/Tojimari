# 共通の手順。run-*.sh から読み込む。bash で動かす。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PATCHES="$HERE/patches"

need_clean() {
  if [ -n "$(git status --porcelain -- tojimari tests)" ]; then
    echo "tojimari/ か tests/ に変更が残っています。止めます。" >&2
    git status --short -- tojimari tests >&2
    exit 1
  fi
}

apply_patch() {
  git apply "$PATCHES/$1.patch" || { echo "$1 を当てられませんでした" >&2; exit 1; }
  git add -N tojimari tests   # 新しいファイルも git diff に出す
}

revert_patch() {
  git apply -R "$PATCHES/$1.patch" || { echo "$1 を戻せませんでした" >&2; exit 1; }
  git reset -q -- tojimari tests
  need_clean
}

patch_ids() {
  for p in "$PATCHES"/P*.patch; do basename "$p" .patch; done
}
