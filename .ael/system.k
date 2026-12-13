# Tojimari の設計ルール（検証用: experiments/README.md の 4 章 R1〜R10 だけを書く）
#
# ルールの番号は experiments/README.md の設計ルールの番号。AEL の R0–R4（リスクの段階）とは別物。
# AEL で書けなかったルール・書けなかった部分は experiments/results.md に書く。

import ael
import ael.impl
import ael.ref

# ---------------------------------------------------------------------------
# 外部（標準ライブラリ）のモジュール。R1、R2 の forbids の相手として置く
# ---------------------------------------------------------------------------

ael.Component("py_subprocess") {
    external = True
    title = "Python subprocess"
    statement = "Standard library module that starts external commands such as rpm and dnf as child processes."
}

ael.Component("py_sqlite3") {
    external = True
    title = "Python sqlite3"
    statement = "Standard library module that opens SQLite databases such as the dnf history database."
}

ael.Component("py_network") {
    external = True
    title = "Python network modules"
    statement = "Standard library modules that open network connections, such as socket, http, urllib.request and ssl."
}

# ---------------------------------------------------------------------------
# コンポーネント（tojimari/ のファイル単位）
# ---------------------------------------------------------------------------

_R1 = "R1: external commands and OS queries happen only in runner.py"
_R2 = "R2: Tojimari never imports modules that lead to network communication (manifest 3)"

ael.Component("tojimari") {
    title = "Tojimari package"
    statement = "Read-only checker that reads the VM state through runner and renders a report as a table or JSON."
    forbids = [
        ael.Forbid(ref.component("py_network")) { reason = _R2 }
    ]
}

ael.Component("runner") {
    parent = ref.component("tojimari")
    preserves = [ref.invariant("r5_read_only"), ref.invariant("r6_no_shell")]
    title = "Runner"
    statement = "Runs external commands with argument lists and reads OS files and the dnf history database read-only."
}

ael.Component("analysis") {
    parent = ref.component("tojimari")
    title = "Analysis modules"
    statement = "Parses command output and judges staleness from values passed in, without running anything itself."
    forbids = [
        ael.Forbid(ref.component("py_subprocess")) { reason = _R1 }
        ael.Forbid(ref.component("py_sqlite3")) { reason = _R1 }
    ]
}

ael.Component("output") {
    parent = ref.component("tojimari")
    title = "Output modules"
    statement = "Formats a finished report as a table or JSON and escapes command-derived strings for display."
    forbids = [
        ael.Forbid(ref.component("py_subprocess")) { reason = _R1 }
        ael.Forbid(ref.component("py_sqlite3")) { reason = _R1 }
        ael.Forbid(ref.component("runner")) { reason = "R4: output modules only format the report they receive" }
        ael.Forbid(ref.component("check")) { reason = "R4: output modules only format the report they receive" }
    ]
}

_analysis = ["packages", "processes", "history", "notices", "rpmver", "staleness"]
_output = ["table", "jsonout", "display"]

_R3 = "R3: analysis modules do not call runner functions; only CommandError may be referenced"

# staleness は runner.CommandError を import している（R3 で許されている参照）。forbids は
# コンポーネント（ファイル）単位なので、staleness に runner の forbids を付けると、許された参照まで
# 違反になる。そのため R3 の forbids は staleness 以外の 5 つにだけ付ける（results.md 参照）
_R3_free = ["packages", "processes", "history", "notices", "rpmver"]

_analysis_components = [ael.Component(m) {
    parent = ref.component("analysis")
    if m in _R3_free:
        forbids = [ael.Forbid(ref.component("runner")) { reason = _R3 }]
    if m == "notices":
        preserves = [ref.invariant("r9_no_guarantee_wording")]
    title = "Analysis module ${m}"
    statement = "Analysis module ${m}.py that interprets values handed to it and never runs commands itself."
} for m in _analysis]

_output_components = [ael.Component(m) {
    parent = ref.component("output")
    title = "Output module ${m}"
    statement = "Output module ${m}.py that turns a finished report into text without collecting anything itself."
    if m == "table":
        preserves = [ref.invariant("r8_display_escapes_command_text"), ref.invariant("r9_no_guarantee_wording")]
    elif m == "display":
        preserves = [ref.invariant("r8_display_escapes_command_text")]
} for m in _output]

ael.Component("check") {
    parent = ref.component("tojimari")
    preserves = [ref.invariant("r8_display_escapes_command_text")]
    title = "Check"
    statement = "Collects the report by calling runner through a System object and combining analysis results."
    forbids = [
        ael.Forbid(ref.component("py_subprocess")) { reason = _R1 }
        ael.Forbid(ref.component("py_sqlite3")) { reason = _R1 }
    ]
}

ael.Component("cli") {
    parent = ref.component("tojimari")
    title = "Command line entry"
    statement = "Parses arguments, creates runner.System, calls check.collect and prints the table or JSON."
    forbids = [
        ael.Forbid(ref.component("py_subprocess")) { reason = _R1 }
        ael.Forbid(ref.component("py_sqlite3")) { reason = _R1 }
    ]
}

# ---------------------------------------------------------------------------
# ファイルの所有と外部パッケージ
# ---------------------------------------------------------------------------

impl.Bind(ref.component("py_subprocess")) {
    packages = ["subprocess"]
}

impl.Bind(ref.component("py_sqlite3")) {
    packages = ["sqlite3"]
}

impl.Bind(ref.component("py_network")) {
    packages = ["socket", "http", "http.client", "http.server", "urllib.request", "ssl", "ftplib", "smtplib", "xmlrpc", "asyncio"]
}

impl.Bind(ref.component("tojimari")) {
    owns = [impl.glob("tojimari/__init__.py")]
}

impl.Bind(ref.component("runner")) {
    owns = [impl.glob("tojimari/runner.py")]
}

impl.Bind(ref.component("check")) {
    owns = [impl.glob("tojimari/check.py")]
}

impl.Bind(ref.component("cli")) {
    owns = [impl.glob("tojimari/cli.py"), impl.glob("tojimari/__main__.py")]
}

_module_binds = [impl.Bind(ref.component(m)) {
    owns = [impl.glob("tojimari/${m}.py")]
} for m in _analysis + _output]

# ---------------------------------------------------------------------------
# R5、R6、R8、R9: 中身（文字列や引数）を読まないと判定できないルール
# AEL は中身を検査しない。ここでは「不変条件 + それを守る箇所の code アンカー + 確かめるテスト」
# として書く。ael check が見るのは、アンカーした箇所が変わったこと（drift/invariant-changed の警告）と、
# 確かめるテストが消えた・変わったこと（bind/missing-verifier、drift/verifier-modified）だけ。
# ---------------------------------------------------------------------------

ael.Invariant("r5_read_only") {
    category = "security"
    title = "Read only access"
    statement = "Runner runs only query commands and opens the dnf history database with mode=ro, so Tojimari never changes the VM."
    description = "R5 (spec-1.1). The bound tests cover only the history database side: reading leaves the directory and file unchanged. No test asserts that write commands such as dnf install, dnf makecache or rpm -e are absent."
    scope = [ref.component("runner")]
}

ael.Invariant("r6_no_shell") {
    category = "security"
    title = "No shell for commands"
    statement = "Runner starts every external command with shell=False and an argument list, so command text is never parsed by a shell."
    description = "R6. No existing test asserts shell=False directly, so this invariant has no verifier and ael check reports lint/unverified-invariant."
    scope = [ref.component("runner")]
}

ael.Invariant("r8_display_escapes_command_text") {
    category = "security"
    title = "Command text goes through display"
    statement = "Strings that come from external commands pass through display functions before they reach the table or a message."
    description = "R8. The bound tests cover the rpm stderr tail in check and control characters in the table; they do not prove that every new command-derived string uses display."
    scope = [ref.component("check"), ref.component("table"), ref.component("display")]
}

ael.Invariant("r9_no_guarantee_wording") {
    category = "safety"
    title = "No guarantee wording"
    statement = "Output text never claims that the VM is secure; the table states notices.NOT_A_GUARANTEE once at the top instead."
    description = "R9 (manifest 3). The bound tests check a fixed word list against the notices and the rendered table; wording outside that list is not detected."
    scope = [ref.component("notices"), ref.component("table")]
}

impl.Bind(ref.component("runner")) {
    code = [
        impl.symbol("run_command", purpose = "R5, R6: the only place that calls subprocess.run")
        impl.symbol("read_history_db", purpose = "R5: opens the history database with mode=ro or mode=ro&immutable=1")
        impl.symbol("System", purpose = "R5: the set of commands Tojimari runs")
    ]
}

impl.Bind(ref.component("check")) {
    code = [impl.symbol("_rpm_failure_message", purpose = "R8: puts the rpm stderr tail into a message through display.replace_and_clip")]
}

impl.Bind(ref.component("display")) {
    code = [
        impl.symbol("replace_controls", purpose = "R8: replaces control characters in command-derived text")
        impl.symbol("replace_and_clip", purpose = "R8: replaces control characters and clips long stderr lines")
    ]
}

impl.Bind(ref.component("notices")) {
    code = [impl.symbol("NOT_A_GUARANTEE", purpose = "R9: the fixed statement that the output is not a guarantee")]
}

impl.Bind(ref.invariant("r5_read_only")) {
    verified_by = [
        impl.symbol("ReadHistoryDbTest::test_files_unchanged", file = "tests/test_runner.py")
        impl.symbol("ReadHistoryDbTest::test_not_found_creates_nothing", file = "tests/test_runner.py")
    ]
}

impl.Bind(ref.invariant("r8_display_escapes_command_text")) {
    verified_by = [
        impl.symbol("ErrorTest::test_rpm_stderr_tail_controls_replaced", file = "tests/test_check.py")
        impl.symbol("ControlReplaceTest::test_no_control_chars", file = "tests/test_table.py")
    ]
}

impl.Bind(ref.invariant("r9_no_guarantee_wording")) {
    verified_by = [
        impl.symbol("NoGuaranteeWordsTest::test_words_absent", file = "tests/test_table.py")
        impl.symbol("RenderTest::test_header_and_guarantee", file = "tests/test_table.py")
    ]
}

# ---------------------------------------------------------------------------
# R10: 各モジュールに tests/test_<名前>.py がある
# 今あるテストファイルを verified_by で結ぶ。消すと bind/missing-verifier になる。
# __init__.py と __main__.py は対象外（対応するテストファイルが今もない）
# ---------------------------------------------------------------------------

_tested = _analysis + _output + ["runner", "check", "cli"]

_r10_binds = [impl.Bind(ref.component(m)) {
    verified_by = [impl.file("tests/test_${m}.py", purpose = "R10: the test file for tojimari/${m}.py")]
} for m in _tested]
