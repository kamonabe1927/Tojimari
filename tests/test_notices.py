import unittest

from tojimari import notices
from tojimari.runner import CommandError


class CommandReasonTest(unittest.TestCase):
    def test_seconds_come_from_error(self):
        self.assertEqual(
            notices.command_reason("dnf", CommandError("timeout", timeout=7)),
            "dnf が 7 秒で終わらなかった",
        )

    def test_current_texts(self):
        self.assertEqual(
            notices.command_reason("dnf", CommandError("timeout", timeout=60)),
            "dnf が 60 秒で終わらなかった",
        )
        self.assertEqual(
            notices.command_reason("rpm", CommandError("timeout", timeout=30)),
            "rpm が 30 秒で終わらなかった",
        )

    def test_timeout_without_seconds(self):
        text = notices.command_reason("dnf", CommandError("timeout"))
        self.assertEqual(text, "dnf が時間内に終わらなかった")
        self.assertFalse(any(ch.isdigit() for ch in text))

    def test_other_kinds(self):
        cases = [
            (CommandError("not_found"), "dnf コマンドが見つからない"),
            (CommandError("exit_status", returncode=2), "dnf が終了コード 2 で終わった"),
            (CommandError("os_error"), "dnf を実行できなかった"),
        ]
        for err, text in cases:
            with self.subTest(kind=err.kind):
                self.assertEqual(notices.command_reason("dnf", err), text)

    def test_stderr_tail_not_included(self):
        err = CommandError("exit_status", returncode=1, stderr_tail="secret-ish text")
        self.assertNotIn("secret-ish", notices.command_reason("dnf", err))


ALL_IDS_IN_ORDER = [
    "not_a_guarantee", "scope", "running_is_snapshot", "not_root",
    "from_repo_unavailable", "running_kernel_not_found", "history_fallback",
    "user_installed_unavailable", "security_updates_cache",
    "security_updates_unavailable", "reboot_unknown", "last_update_unavailable",
    "running_unavailable", "running_partial",
]
ALWAYS = ["not_a_guarantee", "scope", "running_is_snapshot"]
EXPECTED_KEYS = (
    "from_repo", "history", "user_installed", "security_updates", "reboot",
    "last_update", "running",
)
# reasons のキーと、理由の文が入るときの注意の id と文言の定数
KEY_TO_NOTICE = {
    "from_repo": ("from_repo_unavailable", notices.FROM_REPO_UNAVAILABLE),
    "history": ("history_fallback", notices.HISTORY_FALLBACK),
    "user_installed": ("user_installed_unavailable", notices.USER_INSTALLED_UNAVAILABLE),
    "security_updates": ("security_updates_unavailable", notices.SECURITY_UPDATES_UNAVAILABLE),
    "reboot": ("reboot_unknown", notices.REBOOT_UNKNOWN),
    "last_update": ("last_update_unavailable", notices.LAST_UPDATE_UNAVAILABLE),
    "running": ("running_unavailable", notices.RUNNING_UNAVAILABLE),
}


def call(**over):
    """すべて問題なしの入力を、名前つきの引数で一部上書きして build_notices を呼ぶ。"""
    return notices.build_notices(**base_args(**over))


def base_args(**over):
    args = {
        "is_root": True,
        "running_kernel_found": True,
        "reasons": {k: None for k in EXPECTED_KEYS},
        "running_unreadable": 0,
    }
    args.update(over)
    return args


def reasons_with(**given):
    r = {k: None for k in EXPECTED_KEYS}
    r.update(given)
    return r


def ids(result):
    return [n["id"] for n in result]


def by_id(result, notice_id):
    found = [n for n in result if n["id"] == notice_id]
    assert len(found) == 1, notice_id
    return found[0]


def all_problems(**over):
    args = {
        "is_root": False,
        "running_kernel_found": False,
        "reasons": {k: f"理由{k}" for k in EXPECTED_KEYS},
        "running_unreadable": 3,
    }
    args.update(over)
    return args


class BuildNoticesTest(unittest.TestCase):
    def test_all_ok(self):
        r = call()
        self.assertEqual(
            r,
            [
                {"id": "not_a_guarantee", "message": notices.NOT_A_GUARANTEE},
                {"id": "scope", "message": notices.SCOPE},
                {"id": "running_is_snapshot", "message": notices.RUNNING_IS_SNAPSHOT},
                {"id": "security_updates_cache", "message": notices.SECURITY_UPDATES_CACHE},
            ],
        )

    def test_always_three_first(self):
        cases = [
            call(),
            notices.build_notices(**all_problems()),
            call(is_root=False),
            call(running_kernel_found=False, reasons=reasons_with(reboot="理由A")),
            call(reasons=reasons_with(security_updates="理由B"), running_unreadable=2),
        ]
        for i, r in enumerate(cases):
            with self.subTest(case=i):
                self.assertEqual(ids(r)[:3], ALWAYS)

    def test_bool_four_combinations(self):
        for is_root in (True, False):
            for found in (True, False):
                with self.subTest(is_root=is_root, found=found):
                    r = call(is_root=is_root, running_kernel_found=found)
                    self.assertEqual(
                        "not_root" in ids(r), not is_root
                    )
                    self.assertEqual(
                        "running_kernel_not_found" in ids(r), not found
                    )
                    if not is_root:
                        self.assertEqual(by_id(r, "not_root")["message"], notices.NOT_ROOT)
                    if not found:
                        self.assertEqual(
                            by_id(r, "running_kernel_not_found")["message"],
                            notices.RUNNING_KERNEL_NOT_FOUND,
                        )

    def test_reason_keys_except_security(self):
        for key, (notice_id, template) in KEY_TO_NOTICE.items():
            if key == "security_updates":
                continue
            with self.subTest(key=key):
                self.assertNotIn(notice_id, ids(call()))
                r = call(reasons=reasons_with(**{key: "理由A"}))
                self.assertEqual(ids(r).count(notice_id), 1)
                self.assertEqual(
                    by_id(r, notice_id)["message"], template.format(reason="理由A")
                )
                others = {v[0] for k, v in KEY_TO_NOTICE.items() if k != key}
                self.assertEqual(others & set(ids(r)), set())

    def test_security_updates(self):
        r = call(reasons=reasons_with(security_updates=None))
        self.assertIn("security_updates_cache", ids(r))
        self.assertNotIn("security_updates_unavailable", ids(r))
        r = call(reasons=reasons_with(security_updates="理由A"))
        self.assertNotIn("security_updates_cache", ids(r))
        self.assertEqual(
            by_id(r, "security_updates_unavailable")["message"],
            notices.SECURITY_UPDATES_UNAVAILABLE.format(reason="理由A"),
        )

    def test_running_unreadable(self):
        for value in (None, 0):
            with self.subTest(value=value):
                self.assertNotIn("running_partial", ids(call(running_unreadable=value)))
        for value in (1, 5):
            with self.subTest(value=value):
                r = call(running_unreadable=value)
                self.assertEqual(
                    by_id(r, "running_partial")["message"],
                    notices.RUNNING_PARTIAL.format(count=value),
                )

    def test_table_order_cache_side(self):
        args = all_problems()
        args["reasons"]["security_updates"] = None
        r = notices.build_notices(**args)
        expected = [i for i in ALL_IDS_IN_ORDER if i != "security_updates_unavailable"]
        self.assertEqual(len(expected), 13)
        self.assertEqual(ids(r), expected)

    def test_table_order_unavailable_side(self):
        r = notices.build_notices(**all_problems())
        expected = [i for i in ALL_IDS_IN_ORDER if i != "security_updates_cache"]
        self.assertEqual(len(expected), 13)
        self.assertEqual(ids(r), expected)

    def test_fourteen_ids(self):
        args = all_problems()
        args["reasons"]["security_updates"] = None
        a = ids(notices.build_notices(**args))
        b = ids(notices.build_notices(**all_problems()))
        self.assertEqual(len(a), len(set(a)))
        self.assertEqual(len(b), len(set(b)))
        self.assertEqual(len(set(a) | set(b)), 14)
        self.assertEqual(set(a) | set(b), set(ALL_IDS_IN_ORDER))

    def test_reason_goes_to_its_own_notice(self):
        reasons = {k: f"理由{n}" for n, k in enumerate(EXPECTED_KEYS)}
        r = call(reasons=reasons)
        for key, (notice_id, template) in KEY_TO_NOTICE.items():
            with self.subTest(key=key):
                msg = by_id(r, notice_id)["message"]
                self.assertEqual(msg, template.format(reason=reasons[key]))
                for other_key, other in reasons.items():
                    if other_key != key:
                        self.assertNotIn(f"（理由: {other}）", msg)

    def test_positional_not_allowed(self):
        with self.assertRaises(TypeError):
            notices.build_notices(True, True, reasons_with(), 0)

    def test_arguments_required(self):
        for name in ("is_root", "running_kernel_found", "reasons", "running_unreadable"):
            with self.subTest(name=name):
                args = base_args()
                del args[name]
                with self.assertRaises(TypeError):
                    notices.build_notices(**args)

    def test_reason_keys_must_match(self):
        for key in EXPECTED_KEYS:
            with self.subTest(missing=key):
                reasons = reasons_with()
                del reasons[key]
                with self.assertRaises(ValueError) as cm:
                    call(reasons=reasons)
                self.assertIn(key, str(cm.exception))
        reasons = reasons_with()
        reasons["unknown_key"] = None
        with self.assertRaises(ValueError) as cm:
            call(reasons=reasons)
        self.assertIn("unknown_key", str(cm.exception))

    def test_bool_types(self):
        for name in ("is_root", "running_kernel_found"):
            for value in (None, "理由A", 1, 0):
                with self.subTest(name=name, value=value):
                    with self.assertRaises(TypeError):
                        call(**{name: value})

    def test_reason_value_types(self):
        for key in EXPECTED_KEYS:
            for value in ({"status": "ok"}, True):
                with self.subTest(key=key, value=value):
                    with self.assertRaises(TypeError) as cm:
                        call(reasons=reasons_with(**{key: value}))
                    self.assertIn(key, str(cm.exception))

    def test_running_unreadable_types(self):
        for value in (True, "2", 1.5):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    call(running_unreadable=value)

    def test_error_message_has_no_value(self):
        with self.assertRaises(TypeError) as cm:
            call(is_root="秘密らしき値")
        self.assertNotIn("秘密らしき値", str(cm.exception))

    def test_reason_keys_constant(self):
        self.assertEqual(notices.REASON_KEYS, EXPECTED_KEYS)

    def test_input_not_changed(self):
        reasons = reasons_with(history="理由A", reboot="理由B")
        before = dict(reasons)
        call(reasons=reasons)
        self.assertEqual(reasons, before)


if __name__ == "__main__":
    unittest.main()
