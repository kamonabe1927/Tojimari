# 設計ルール R1〜R10(AST テスト方式の検証用)

AEL と Markdown の比較検証の 3 つ目の方式として、設計ルールを `tests/` の中のテスト(Python の `ast` でソースを読んで確かめるもの)で書く。このファイルは、テストを書く人に渡すルールの文面だけを置く。違反のパターンや、ほかの方式の結果はここに置かない。

- 元にしたもの: `exp/ael-base` の `experiments/README.md` の 4 章(AEL 側、Markdown 側に渡したものと同じ文面)
- 対象のコード: main の `400f596`

| ID | ルール | 種類 | 根拠 |
|---|---|---|---|
| R1 | 外部コマンドの実行と OS への問い合わせ(`subprocess`、`sqlite3`、ファイルの `open`、`/proc` の読み取り)は `runner.py` だけで行う | 依存の禁止 | `runner.py` の docstring |
| R2 | 通信につながるモジュール(`socket`、`http`、`urllib.request`、`ssl` など)をどこからも import しない | 依存の禁止 | マニフェスト 3「外部へ情報を送る機能を足さない」 |
| R3 | 解析のモジュール(`packages`、`processes`、`history`、`notices`、`rpmver`、`staleness`)は `runner` の関数を呼ばない。`CommandError` を参照するのはよい | 層の境界 | 今のコードの作り |
| R4 | 出力のモジュール(`table`、`jsonout`、`display`)は `check` と `runner` を呼ばない。受け取ったレポートを整形するだけ | 層の境界 | 今のコードの作り |
| R5 | 読み取りだけを行う。書き込み系のコマンド(`dnf install/remove/upgrade/makecache`、`rpm -i/-e` など)を実行しない。sqlite は `mode=ro` で開く | 経路の制約 | spec-1.1「VM の設定は一切変更しない」 |
| R6 | `subprocess` は `shell=False` で、引数を配列で渡す | 書き方の制約 | `runner.run_command` の作り |
| R7 | 標準ライブラリ以外を import しない(1.1 の時点) | 依存の禁止 | マニフェスト 4 |
| R8 | 外部コマンド由来の文字列を出力に入れるときは `display` の関数を通す | 意味の制約 | `check.py` の `CheckError` の docstring |
| R9 | セキュリティを保証すると読める文言を出力に書かない(`notices.NOT_A_GUARANTEE` の考え方) | 意味の制約 | マニフェスト 3 |
| R10 | `tojimari/` の各モジュールに、対応する `tests/test_<名前>.py` がある | テスト紐づけ | 今のリポジトリの作り |
