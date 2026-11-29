"""表示の注意の文言と、出す条件。"""

NOT_A_GUARANTEE = "この表示は確認の補助であり、安全であることを示すものではありません。"
SCOPE = (
    "表示対象は dnf（rpm）で入れたものと重点リストだけです。"
    "パッケージ管理の外で個別にビルド・配置したもの、"
    "pip などの言語ごとのパッケージ管理で入れたもの、"
    "Docker コンテナの中身は表示しません。"
    "表示されないことを「入っていない」と扱わないでください。"
)
RUNNING_IS_SNAPSHOT = (
    "「今動いている」はその瞬間の様子です。"
    "印がないことを「使っていない」と扱わないでください。"
    "Docker コンテナの中で動いているものには印を付けません。"
    "印は実行ファイルのパスで付けるため、"
    "更新した後に再起動していないプロセスは、新しい版の印として出ます。"
)
NOT_ROOT = (
    "root なしで実行したため、見えた範囲だけを表示しています。"
    "sudo を付けて実行することを勧めます。"
)
FROM_REPO_UNAVAILABLE = (
    "入れた元のリポジトリを取得できませんでした（理由: {reason}）。"
    "入れた元は表示していません。"
)
RUNNING_KERNEL_NOT_FOUND = (
    "動いているカーネルが、rpm の記録にある kernel の版の中に見つかりませんでした。"
)
HISTORY_FALLBACK = (
    "dnf 履歴を読み取れなかったため（理由: {reason}）、"
    "入れた元のリポジトリが anaconda かどうかによる代わりの判定を使いました。"
    "精度が落ちており、インストール後に更新した OS 標準のパッケージが"
    "「後から入れたもの」に混ざることがあります。"
)
USER_INSTALLED_UNAVAILABLE = (
    "後から入れたものの一覧を取得できなかったため、確認できませんでした（理由: {reason}）。"
    "「後から入れたものは無い」という意味ではありません。"
)
SECURITY_UPDATES_CACHE = (
    "セキュリティ更新の数は、dnf が手元に持っているリポジトリ情報"
    "（最後に取得した時点のもの）にもとづいており、最新とは限りません。"
    "Tojimari はリポジトリ情報を取り直しません。"
    "最新にするには、先に sudo dnf makecache を実行してください。"
)
SECURITY_UPDATES_UNAVAILABLE = (
    "リポジトリ情報を確認できなかったため（理由: {reason}）、"
    "セキュリティ更新があるかどうかは分かりません。"
    "「更新なし」という意味ではありません。"
    "dnf が手元にリポジトリ情報を持っていないときは、"
    "sudo dnf makecache を実行した後に確かめ直せます。"
)
REBOOT_UNKNOWN = (
    "再起動待ちかどうかを確認できませんでした（理由: {reason}）。"
    "「再起動待ちではない」という意味ではありません。"
)
LAST_UPDATE_UNAVAILABLE = (
    "dnf 履歴から最後に更新した日を確認できませんでした（理由: {reason}）。"
)
RUNNING_UNAVAILABLE = (
    "動いているプロセスを確認できなかったため（理由: {reason}）、"
    "今動いているかの印を付けていません。"
    "「どれも動いていない」という意味ではありません。"
)
RUNNING_PARTIAL = (
    "{count} 個のプロセスは、権限が無くて実行ファイルかルートディレクトリを"
    "読めなかったため、印のもとにしていません。"
    "印の無い版の中にも、動いているものがありえます。"
)


def command_reason(tool: str, err) -> str:
    """外部コマンドの失敗を、注意に入れる理由の文にする。標準エラー出力は入れない。"""
    if err.kind == "not_found":
        return f"{tool} コマンドが見つからない"
    if err.kind == "timeout":
        if err.timeout is None:
            return f"{tool} が時間内に終わらなかった"
        return f"{tool} が {err.timeout} 秒で終わらなかった"
    if err.kind == "exit_status":
        return f"{tool} が終了コード {err.returncode} で終わった"
    return f"{tool} を実行できなかった"


REASON_KEYS = (
    "from_repo",
    "history",
    "user_installed",
    "security_updates",
    "reboot",
    "last_update",
    "running",
)


def _check_inputs(is_root, running_kernel_found, reasons, running_unreadable):
    """呼び出し側の書き間違いを、注意を組み立てる前に例外で止める。
    例外の文には引数やキーの名前だけを入れ、渡された値は入れない。"""
    for name, value in (
        ("is_root", is_root),
        ("running_kernel_found", running_kernel_found),
    ):
        if type(value) is not bool:
            raise TypeError(f"{name} は bool で渡してください")
    if not isinstance(reasons, dict):
        raise TypeError("reasons は dict で渡してください")
    missing = [k for k in REASON_KEYS if k not in reasons]
    extra = sorted(str(k) for k in reasons if k not in REASON_KEYS)
    if missing or extra:
        raise ValueError(
            "reasons のキーが合いません"
            f"（足りない: {', '.join(missing) or 'なし'}、"
            f"余る: {', '.join(extra) or 'なし'}）"
        )
    for key in REASON_KEYS:
        value = reasons[key]
        if value is not None and not isinstance(value, str):
            raise TypeError(f"reasons[{key!r}] は None か str で渡してください")
    if running_unreadable is not None and (
        type(running_unreadable) is not int
    ):
        raise TypeError("running_unreadable は int か None で渡してください")


def build_notices(
    *,
    is_root: bool,
    running_kernel_found: bool,
    reasons: dict,
    running_unreadable: int | None,
) -> list[dict]:
    """is_root と running_kernel_found は、問題が無いときに真。
    reasons は REASON_KEYS のちょうど 7 つのキーを持ち、値は取れたとき None、
    取れなかったとき理由の文。"""
    _check_inputs(is_root, running_kernel_found, reasons, running_unreadable)
    notices = [
        {"id": "not_a_guarantee", "message": NOT_A_GUARANTEE},
        {"id": "scope", "message": SCOPE},
        {"id": "running_is_snapshot", "message": RUNNING_IS_SNAPSHOT},
    ]
    if not is_root:
        notices.append({"id": "not_root", "message": NOT_ROOT})
    if reasons["from_repo"] is not None:
        notices.append(
            {
                "id": "from_repo_unavailable",
                "message": FROM_REPO_UNAVAILABLE.format(reason=reasons["from_repo"]),
            }
        )
    if not running_kernel_found:
        notices.append(
            {"id": "running_kernel_not_found", "message": RUNNING_KERNEL_NOT_FOUND}
        )
    if reasons["history"] is not None:
        notices.append(
            {
                "id": "history_fallback",
                "message": HISTORY_FALLBACK.format(reason=reasons["history"]),
            }
        )
    if reasons["user_installed"] is not None:
        notices.append(
            {
                "id": "user_installed_unavailable",
                "message": USER_INSTALLED_UNAVAILABLE.format(
                    reason=reasons["user_installed"]
                ),
            }
        )
    if reasons["security_updates"] is None:
        notices.append(
            {"id": "security_updates_cache", "message": SECURITY_UPDATES_CACHE}
        )
    else:
        notices.append(
            {
                "id": "security_updates_unavailable",
                "message": SECURITY_UPDATES_UNAVAILABLE.format(
                    reason=reasons["security_updates"]
                ),
            }
        )
    if reasons["reboot"] is not None:
        notices.append(
            {
                "id": "reboot_unknown",
                "message": REBOOT_UNKNOWN.format(reason=reasons["reboot"]),
            }
        )
    if reasons["last_update"] is not None:
        notices.append(
            {
                "id": "last_update_unavailable",
                "message": LAST_UPDATE_UNAVAILABLE.format(
                    reason=reasons["last_update"]
                ),
            }
        )
    if reasons["running"] is not None:
        notices.append(
            {
                "id": "running_unavailable",
                "message": RUNNING_UNAVAILABLE.format(reason=reasons["running"]),
            }
        )
    if running_unreadable is not None and running_unreadable >= 1:
        notices.append(
            {
                "id": "running_partial",
                "message": RUNNING_PARTIAL.format(count=running_unreadable),
            }
        )
    return notices
