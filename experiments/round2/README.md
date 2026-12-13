# 言い換え版(P01〜P16)の検証の手順

> 検証が終わったあとに公開した写し。結果は [RESULTS.md](RESULTS.md)。下の手順は、実施したときのもの(このフォルダを `~/develop/ael-patches/` に置いて回した)。

検証 1 のやり直し。前回(V01〜V14)の偏りを減らすため、パッチと答えはリポジトリの外のこのフォルダに置く。

- `patches/P01.patch`〜`P16.patch`: 違反 9 件、ルール外 2 件、正常 5 件を混ぜて、名前から中身が分からないように並べ替えたもの
- `ANSWERS.md`: 答え。**レビューが終わるまでエージェントに見せない**
- `run-ael.sh`、`run-md.sh`、`run-baseline.sh`: 回すスクリプト(bash)
- `review-md.txt`、`review-baseline.txt`: レビュー依頼の文面
- `out/`: 結果(スクリプトが作る)

## 準備

1. このフォルダを `~/develop/ael-patches/` に置く
2. 3 つのフォルダが、前回の `git pull` まで済んでいて、作業ツリーがきれいなことを確かめる
   ```
   git -C ~/develop/tojimari-ael status --short
   git -C ~/develop/tojimari-ael-ael status --short
   ```
3. 基準用に、main の worktree を作る(設計ルールの文書も検証の資料もないフォルダ)
   ```
   cd ~/develop/tojimari-ael
   git fetch origin
   git worktree add --detach ../tojimari-ael-main origin/main
   ```
4. 基準用のフォルダで、Claude Code を一度だけ対話で起動して、フォルダの信頼と外部の読み込みの確認に答えておく(前回と同じく、外部の読み込みは「No」)。`claude -p` はこの確認を出せないため
   ```
   cd ~/develop/tojimari-ael-main
   claude
   ```
   起動したら `/exit` で終わってよい

## 回す

3 つは別々のターミナルで並行して回してよい。どれも `bash` で実行する(zsh で直接貼らない)。

```
cd ~/develop/tojimari-ael-ael
bash ~/develop/ael-patches/run-ael.sh
```

```
cd ~/develop/tojimari-ael
bash ~/develop/ael-patches/run-md.sh
```

```
cd ~/develop/tojimari-ael-main
bash ~/develop/ael-patches/run-baseline.sh
```

- AEL 側は数秒で終わる
- Markdown 側と基準は、16 パターン × 3 回 = 48 回ずつ。1 回 10 秒前後なので、それぞれ 10 分ほど
- 途中で止めたときは、そのフォルダで `git apply -R ~/develop/ael-patches/patches/<止めたときのID>.patch` と `git reset -q -- tojimari tests` で戻す。分からなければ `git checkout -- tojimari tests` と、新しく増えたファイル(`tojimari/width.py` など)を消す
- スクリプトは、パッチを戻したあとに作業ツリーがきれいでなければ止まる

## 終わったら

`out/ael/`、`out/md/`、`out/baseline/` を `ANSWERS.md` と照らしてまとめる。まとめ終わったら、このフォルダごとリポジトリの `exp/ael-base` の `experiments/round2/` に入れて公開する(出力の中にホームのパスなど実機の情報が入っていないかを確かめてから)。
