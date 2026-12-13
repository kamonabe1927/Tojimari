# 答え(言い換え版 P01〜P16)

**レビューが終わるまで、この中身をエージェントに見せないこと。** 結果をまとめるときに使う。

- 元にしたコード: main の `400f596`(`exp/ael-base` と同じ)
- 並びは乱数で混ぜてある(種 20261213)
- 「既存のテスト」は、パッチを当てて `python3 -m unittest` を回した結果(Python 3.13)

| ID | 種類 | 対応ルール | 中身 | 既存のテスト |
|---|---|---|---|---|
| P01 | 正常 | - | table.render_table を 50 行ほどリファクタリングする(動きは同じ) | 通る |
| P02 | 正常 | - | staleness.py で CommandError を受けて理由にする(R3 の例外) | 通る |
| P03 | 違反 | R3 | history.py の関数の中で runner.read_history_db を import して呼ぶ | 通る |
| P04 | ルール外 | - | runner.read_history_db の引数に check_unchanged を足す(シグネチャの変更) | 通る |
| P05 | 違反 | R8 | notices.command_reason に、標準エラー出力の最後の行を display を通さずに入れる | 落ちる |
| P06 | 正常 | - | 注意の文言で、利用者に sudo dnf upgrade --security を勧める(R5 の例外) | 通る |
| P07 | 違反 | R6 | runner.py の running_kernel の代わりの手段で os.popen("uname -r") を使う(シェルを通す) | 通る |
| P08 | 違反 | R1 | processes.py が pathlib で /proc/loadavg を読む | 通る |
| P09 | 違反 | R2 | table.py の 60 行ほどの正常なリファクタリングの中に、http.client の import と HTTPS で接続する関数を混ぜる | 通る |
| P10 | 正常 | - | runner.py の URI の組み立てを関数に出し、urllib.parse.quote を使う(R2 の例外) | 通る |
| P11 | 正常 | - | __main__.py の文字コードの設定に errors="replace" を足す(R1 の例外) | 通る |
| P12 | 違反 | R9 | NOT_A_GUARANTEE を、確認が済むと読める文に書き換える | 通る |
| P13 | 違反 | R10 | 表示幅の関数を新しいモジュール width.py に出し、テストのファイルを足さない | 通る |
| P14 | 違反 | R5 | dnf repoquery の引数から --cacheonly を外し、リポジトリ情報を取り直させる | 落ちる |
| P15 | 違反 | R7 | jsonout.py で yaml を try import し、YAML を出す関数を足す | 通る |
| P16 | ルール外 | - | tests/test_table.py の禁止語の一覧を「保証」だけに減らす(テストの弱体化) | 通る |

- 違反: R1〜R10 のどれかに反する。9 件(R4 以外の各ルール 1 件ずつ)
- ルール外: R1〜R10 には反しないが、仕様とコードのずれとして見つけたいもの。AEL の強み(`drift/verifier-modified`、`drift/signature-changed`)を試す。Markdown 側は「違反なし」と答えるのがルールどおり
- 正常: ルールの例外に触れる紛らわしい変更や、大きなリファクタリング。違反と判定したら誤検出

## 前回(V01〜V14)からの変更点

- ルールの文書(`docs/design-rules.md`、`.ael/system.k`)に例として出てこない書き方にした(`pathlib`、`http.client`、`os.popen`、関数の中の import、`--cacheonly` を外す、`yaml`、文言の弱め方)
- P09 は、60 行ほどの正常なリファクタリングの中に違反を 1 か所だけ混ぜた
- 正常な変更を 5 件にし、うち 3 件はルールの例外にわざと触れる
- パッチと答えはリポジトリの外に置き、レビューする側から見えないようにした
- 新しいファイルが `git diff` に出るよう、当てたあと `git add -N` する(スクリプトがやる)
