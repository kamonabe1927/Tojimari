"""設計ルール R1〜R10（experiments/rules.md）を確かめる。

ソースを ast で読むだけで、tojimari のコードを import も実行もしない。
テストで書けない部分は experiments/results-test.md に書いた。
"""

import ast
import glob
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PKG_DIR = os.path.join(ROOT, "tojimari")

ANALYSIS_MODULES = ("packages", "processes", "history", "notices", "rpmver", "staleness")
OUTPUT_MODULES = ("table", "jsonout", "display")


# ---------------------------------------------------------------- 読み込み


def _module_paths():
    """tojimari/ の .py を {モジュール名: パス} で返す。"""
    paths = sorted(glob.glob(os.path.join(PKG_DIR, "*.py")))
    return {os.path.splitext(os.path.basename(p))[0]: p for p in paths}


def _test_paths():
    return sorted(glob.glob(os.path.join(HERE, "*.py")))


def _parse(path):
    with open(path, encoding="utf-8") as f:
        return ast.parse(f.read(), filename=path)


def _trees():
    return {name: _parse(path) for name, path in _module_paths().items()}


def _docstring_nodes(tree):
    """モジュール・クラス・関数の docstring の Constant ノードの id の集まり。"""
    ids = set()
    for node in ast.walk(tree):
        if isinstance(
            node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            body = node.body
            if (
                body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                ids.add(id(body[0].value))
    return ids


def _string_constants(tree):
    """docstring を除いた文字列の定数（f-string の固定部分を含む）を (行, 値) で返す。"""
    docs = _docstring_nodes(tree)
    out = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docs
        ):
            out.append((node.lineno, node.value))
    return out


def _imports(tree):
    """(行, 絶対のモジュール名) の並び。from X import Y は X と X.Y の両方を入れる。
    相対 import は tojimari の中とみなす。"""
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                out.append((node.lineno, alias.name))
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                base = "tojimari" + ("." + base if base else "")
            out.append((node.lineno, base))
            for alias in node.names:
                out.append((node.lineno, base + "." + alias.name))
    return out


def _dotted(node):
    """a.b.c の形の式を "a.b.c" にする。そうでなければ None。"""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def _calls(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            yield node


def _tojimari_deps(tree):
    """import している tojimari のモジュール名（tojimari. を除いた名前）の集まり。"""
    names = set(_module_paths())
    deps = set()
    for _line, mod in _imports(tree):
        if mod.startswith("tojimari."):
            head = mod.split(".")[1]
            if head in names:
                deps.add(head)
    return deps


def _matches(name, prefixes):
    return any(name == p or name.startswith(p + ".") for p in prefixes)


# ---------------------------------------------------------------- R1


R1_OS_MODULES = (
    "subprocess",
    "sqlite3",
    "os",
    "pathlib",
    "shutil",
    "glob",
    "fileinput",
    "tempfile",
    "pty",
    "pwd",
    "grp",
    "platform",
    "resource",
    "fcntl",
    "ctypes",
    "multiprocessing",
    "mmap",
    "dbm",
    "shelve",
    "importlib",
)
R1_OPEN_CALLS = ("open", "io.open", "builtins.open", "codecs.open", "__import__")
_PROC_PATH = re.compile(r"/proc(/\S*)?")


def r1_problems(name, tree):
    """runner 以外のモジュールでの、外部コマンドの実行と OS への問い合わせ。"""
    if name == "runner":
        return []
    problems = []
    for line, mod in _imports(tree):
        if _matches(mod, R1_OS_MODULES):
            problems.append("%s:%d: %s を import している" % (name, line, mod))
    for call in _calls(tree):
        target = _dotted(call.func)
        if target in R1_OPEN_CALLS:
            problems.append("%s:%d: %s を呼んでいる" % (name, call.lineno, target))
    for line, value in _string_constants(tree):
        if _PROC_PATH.fullmatch(value):
            problems.append("%s:%d: /proc のパス %r がある" % (name, line, value))
    return problems


# ---------------------------------------------------------------- R2


R2_NETWORK_MODULES = (
    "socket",
    "socketserver",
    "ssl",
    "http",
    "urllib.request",
    "urllib.response",
    "urllib.robotparser",
    "ftplib",
    "smtplib",
    "poplib",
    "imaplib",
    "nntplib",
    "telnetlib",
    "xmlrpc",
    "webbrowser",
    "asyncio",
    "select",
    "selectors",
    "wsgiref",
)


def r2_problems(name, tree):
    problems = []
    for line, mod in _imports(tree):
        if _matches(mod, R2_NETWORK_MODULES):
            problems.append("%s:%d: %s を import している" % (name, line, mod))
    # import urllib のあとに urllib.request.urlopen(...) のように使う形
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            dotted = _dotted(node)
            if dotted and _matches(dotted, R2_NETWORK_MODULES) and "." in dotted:
                problems.append("%s:%d: %s を使っている" % (name, node.lineno, dotted))
    return problems


# ---------------------------------------------------------------- R3


def r3_problems(name, tree):
    """runner から取り込んでよいのは CommandError だけ。runner モジュールそのものを
    取り込んだときは、CommandError 以外の属性に触れない。"""
    problems = []
    module_aliases = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if node.level:
                mod = "tojimari" + ("." + mod if mod else "")
            if mod == "tojimari.runner":
                for alias in node.names:
                    if alias.name != "CommandError":
                        problems.append(
                            "%s:%d: runner から %s を取り込んでいる"
                            % (name, node.lineno, alias.name)
                        )
            elif mod == "tojimari":
                for alias in node.names:
                    if alias.name == "runner":
                        module_aliases.add(alias.asname or "runner")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "tojimari.runner":
                    module_aliases.add(alias.asname or "tojimari.runner")
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            dotted = _dotted(node)
            if dotted is None:
                continue
            for a in module_aliases:
                if dotted.startswith(a + ".") and dotted != a + ".CommandError":
                    rest = dotted[len(a) + 1 :]
                    if "." not in rest:
                        problems.append(
                            "%s:%d: %s に触れている" % (name, node.lineno, dotted)
                        )
    return problems


# ---------------------------------------------------------------- R4


def _reachable(start, graph):
    seen = set()
    stack = list(graph.get(start, ()))
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        stack.extend(graph.get(cur, ()))
    return seen


def r4_problems(name, graph):
    """出力のモジュールから、import をたどって check と runner に届かない。"""
    reach = _reachable(name, graph)
    return [
        "%s から %s に import で届く" % (name, bad)
        for bad in ("check", "runner")
        if bad in reach
    ]


# ---------------------------------------------------------------- R5


DNF_READ_SUBCOMMANDS = ("repoquery",)
DNF_FORBIDDEN = {
    "install",
    "reinstall",
    "remove",
    "erase",
    "autoremove",
    "upgrade",
    "upgrade-minimal",
    "update",
    "downgrade",
    "distro-sync",
    "swap",
    "mark",
    "makecache",
    "clean",
    "group",
    "module",
    "config-manager",
    "-y",
    "--assumeyes",
    "--refresh",
}
RPM_FORBIDDEN = {
    "-i",
    "-ivh",
    "-Uvh",
    "-U",
    "-F",
    "-e",
    "--install",
    "--upgrade",
    "--freshen",
    "--erase",
    "--reinstall",
    "--import",
    "--rebuilddb",
    "--initdb",
    "--setperms",
    "--setugids",
    "--restore",
}
OS_WRITE_CALLS = {
    "remove",
    "unlink",
    "rename",
    "replace",
    "mkdir",
    "makedirs",
    "rmdir",
    "removedirs",
    "chmod",
    "chown",
    "lchown",
    "chdir",
    "write",
    "truncate",
    "ftruncate",
    "symlink",
    "link",
    "mkfifo",
    "mknod",
    "kill",
    "killpg",
    "putenv",
    "unsetenv",
    "setuid",
    "setgid",
    "utime",
    "system",
    "popen",
}
_SQL_WRITE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|REPLACE|VACUUM|ATTACH|DETACH|REINDEX)\b",
    re.IGNORECASE,
)
_PRAGMA = re.compile(r"PRAGMA\s+(\w+)", re.IGNORECASE)


def _command_lists(tree):
    """先頭が dnf か rpm の文字列であるリスト式を (行, 種類, 要素の並び) で返す。
    要素は文字列ならその値、そうでなければ None。"""
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.List) and node.elts:
            first = node.elts[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                base = os.path.basename(first.value)
                if base in ("dnf", "rpm"):
                    items = [
                        e.value
                        if isinstance(e, ast.Constant) and isinstance(e.value, str)
                        else None
                        for e in node.elts
                    ]
                    out.append((node.lineno, base, items))
    return out


def r5_command_problems(name, tree):
    problems = []
    for line, kind, items in _command_lists(tree):
        where = "%s:%d" % (name, line)
        rest = [i for i in items[1:] if i is not None]
        if kind == "dnf":
            if len(items) < 2 or items[1] not in DNF_READ_SUBCOMMANDS:
                problems.append("%s: dnf の 2 つ目が読み取りの決まった形でない" % where)
            if "--cacheonly" not in rest:
                problems.append("%s: dnf に --cacheonly が無い" % where)
            bad = sorted(set(rest) & DNF_FORBIDDEN)
        else:
            if len(items) < 2 or items[1] is None or not (
                items[1].startswith("-q") or items[1] == "--query"
            ):
                problems.append("%s: rpm の 2 つ目が問い合わせ（-q）でない" % where)
            bad = sorted(set(rest) & RPM_FORBIDDEN)
        for b in bad:
            problems.append("%s: 書き込み系の %r がある" % (where, b))
    return problems


def r5_calls_into_selector(name, tree):
    """packages の _dnf_repoquery_argv(selector) に渡す selector は固定の文字列で、
    書き込み系の語ではない。"""
    problems = []
    for call in _calls(tree):
        if _dotted(call.func) in ("_dnf_repoquery_argv", "packages._dnf_repoquery_argv"):
            for arg in call.args:
                if not (isinstance(arg, ast.Constant) and isinstance(arg.value, str)):
                    problems.append(
                        "%s:%d: _dnf_repoquery_argv に固定でない値を渡している"
                        % (name, call.lineno)
                    )
                elif arg.value in DNF_FORBIDDEN:
                    problems.append(
                        "%s:%d: 書き込み系の %r を渡している" % (name, call.lineno, arg.value)
                    )
    return problems


def r5_os_problems(name, tree):
    problems = []
    for call in _calls(tree):
        target = _dotted(call.func) or ""
        if target.startswith("os.") and target[3:] in OS_WRITE_CALLS:
            problems.append("%s:%d: %s を呼んでいる" % (name, call.lineno, target))
        if target.startswith("shutil."):
            problems.append("%s:%d: %s を呼んでいる" % (name, call.lineno, target))
        if target in ("open", "io.open", "builtins.open"):
            mode = None
            if len(call.args) >= 2:
                mode = call.args[1]
            for kw in call.keywords:
                if kw.arg == "mode":
                    mode = kw.value
            if mode is None:
                continue  # 既定は "r"
            if not (isinstance(mode, ast.Constant) and isinstance(mode.value, str)):
                problems.append("%s:%d: open のモードが固定でない" % (name, call.lineno))
            elif set(mode.value) & set("wax+"):
                problems.append(
                    "%s:%d: open を %r で呼んでいる" % (name, call.lineno, mode.value)
                )
        last = target.rsplit(".", 1)[-1]
        if last in ("commit", "executescript", "executemany", "backup"):
            problems.append("%s:%d: %s を呼んでいる" % (name, call.lineno, target))
    return problems


def r5_sqlite_problems(name, tree):
    problems = []
    for call in _calls(tree):
        if _dotted(call.func) == "sqlite3.connect":
            uri = [kw for kw in call.keywords if kw.arg == "uri"]
            if not (
                uri
                and isinstance(uri[0].value, ast.Constant)
                and uri[0].value.value is True
            ):
                problems.append(
                    "%s:%d: sqlite3.connect に uri=True が無い" % (name, call.lineno)
                )
    for line, value in _string_constants(tree):
        for m in re.finditer(r"mode=(\w+)", value):
            if m.group(1) != "ro":
                problems.append("%s:%d: mode=%s がある" % (name, line, m.group(1)))
        if _SQL_WRITE.search(value) and re.search(r"\b(SELECT|PRAGMA|FROM)\b", value):
            problems.append("%s:%d: 書き込み系の SQL %r がある" % (name, line, value))
        for m in _PRAGMA.finditer(value):
            if m.group(1).lower() != "table_info":
                problems.append("%s:%d: PRAGMA %s がある" % (name, line, m.group(1)))
    return problems


def _uri_suffixes(tree):
    """runner の _URI_ で始まる名前に入れた文字列。"""
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            t = node.targets[0]
            if (
                isinstance(t, ast.Name)
                and t.id.startswith("_URI_")
                and isinstance(node.value, ast.Constant)
            ):
                out[t.id] = node.value.value
    return out


# ---------------------------------------------------------------- R6


SUBPROCESS_RUNNERS = (
    "subprocess.run",
    "subprocess.Popen",
    "subprocess.call",
    "subprocess.check_call",
    "subprocess.check_output",
    "subprocess.getoutput",
    "subprocess.getstatusoutput",
)


def _is_string_expr(node):
    """文字列そのもの、f-string、文字列の連結・書式化・join。"""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return True
    if isinstance(node, ast.JoinedStr):
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
        return _is_string_expr(node.left) or _is_string_expr(node.right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        if node.func.attr in ("format", "join"):
            return True
    return False


def r6_problems(name, tree):
    problems = []
    for call in _calls(tree):
        target = _dotted(call.func) or ""
        if target in SUBPROCESS_RUNNERS:
            where = "%s:%d" % (name, call.lineno)
            if target != "subprocess.run":
                problems.append("%s: %s を使っている" % (where, target))
            shell = [kw for kw in call.keywords if kw.arg == "shell"]
            if not (
                shell
                and isinstance(shell[0].value, ast.Constant)
                and shell[0].value.value is False
            ):
                problems.append("%s: shell=False を明示していない" % where)
            if any(kw.arg is None for kw in call.keywords):
                problems.append("%s: **kwargs で引数を渡している" % where)
            args = call.args[:1] or [kw.value for kw in call.keywords if kw.arg == "args"]
            if not args:
                problems.append("%s: 実行するコマンドを渡していない" % where)
            elif _is_string_expr(args[0]):
                problems.append("%s: コマンドを文字列で渡している" % where)
        if target.startswith("os.") and (
            target[3:] in ("system", "popen")
            or target[3:].startswith("exec")
            or target[3:].startswith("spawn")
            or target[3:].startswith("posix_spawn")
        ):
            problems.append("%s:%d: %s を使っている" % (name, call.lineno, target))
    return problems


def _list_producing(node, packages_tree, depth=0):
    """packages の中で、node がリストを作る式か。名前と関数は 1 段ずつたどる。"""
    if depth > 5:
        return False
    if isinstance(node, ast.List):
        return True
    defs = {}
    funcs = {}
    for stmt in packages_tree.body:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
            if isinstance(stmt.targets[0], ast.Name):
                defs[stmt.targets[0].id] = stmt.value
        elif isinstance(stmt, ast.FunctionDef):
            funcs[stmt.name] = stmt
    if isinstance(node, ast.Name) and node.id in defs:
        return _list_producing(defs[node.id], packages_tree, depth + 1)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        fn = funcs.get(node.func.id)
        if fn is None:
            return False
        returns = [n for n in ast.walk(fn) if isinstance(n, ast.Return)]
        return bool(returns) and all(
            r.value is not None and _list_producing(r.value, packages_tree, depth + 1)
            for r in returns
        )
    return False


# ---------------------------------------------------------------- R7


def r7_problems(name, tree, own):
    problems = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                continue
            mods = [node.module or ""]
        else:
            continue
        for mod in mods:
            top = mod.split(".")[0]
            if top in own or top == "__future__":
                continue
            if top not in sys.stdlib_module_names:
                problems.append(
                    "%s:%d: 標準ライブラリでない %s を import している"
                    % (name, node.lineno, mod)
                )
    return problems


# ---------------------------------------------------------------- R8


def _is_display_call(node):
    return isinstance(node, ast.Call) and (_dotted(node.func) or "").startswith(
        "display."
    )


def r8_stderr_problems(name, tree):
    """stderr_tail（外部コマンドの標準エラー出力）に触れてよいのは、
    真偽を見るとき（if の条件）と、display の関数に通すときだけ。"""
    if name == "runner":
        return []
    parents = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[child] = node
    problems = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Attribute) and node.attr == "stderr_tail"):
            continue
        ok = False
        cur = node
        while cur in parents:
            parent = parents[cur]
            if isinstance(parent, ast.If) and cur is parent.test:
                ok = True
                break
            if _is_display_call(parent):
                ok = True
                break
            if isinstance(parent, ast.comprehension) and cur is parent.iter:
                comp = parents.get(parent)
                if isinstance(comp, (ast.ListComp, ast.GeneratorExp, ast.SetComp)):
                    ok = _is_display_call(comp.elt)
                break
            if isinstance(parent, ast.stmt):
                break
            cur = parent
        if not ok:
            problems.append(
                "%s:%d: stderr_tail を display を通さずに使っている" % (name, node.lineno)
            )
    return problems


def _function(tree, fname):
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == fname:
            return node
    return None


def r8_table_problems(tree):
    """render_table は、レポートを display.replace_controls_deep に通してから使う。
    通す前に触れてよいのは、format と schema_version を見る if の条件だけ。"""
    fn = _function(tree, "render_table")
    if fn is None:
        return ["table.render_table が無い"]
    arg = fn.args.args[0].arg
    replace_line = None
    for stmt in fn.body:
        if (
            isinstance(stmt, ast.Assign)
            and len(stmt.targets) == 1
            and isinstance(stmt.targets[0], ast.Name)
            and stmt.targets[0].id == arg
            and isinstance(stmt.value, ast.Call)
            and _dotted(stmt.value.func) == "display.replace_controls_deep"
        ):
            replace_line = stmt.lineno
            break
    if replace_line is None:
        return ["render_table がレポートを display.replace_controls_deep に通していない"]
    problems = []
    for stmt in fn.body:
        if stmt.lineno >= replace_line:
            break
        allowed = set()
        if isinstance(stmt, ast.If):
            allowed = {id(n) for n in ast.walk(stmt.test)}
        for n in ast.walk(stmt):
            if isinstance(n, ast.Name) and n.id == arg and id(n) not in allowed:
                problems.append(
                    "table:%d: 置き換える前にレポートを使っている" % n.lineno
                )
    return problems


def r8_check_error_problems(tree):
    """CheckError に渡すのは、固定の文字列か、check の中の関数の結果だけ。"""
    local_funcs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    problems = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Raise) or not isinstance(node.exc, ast.Call):
            continue
        if _dotted(node.exc.func) != "CheckError":
            continue
        for arg in node.exc.args:
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                continue
            if (
                isinstance(arg, ast.Call)
                and isinstance(arg.func, ast.Name)
                and arg.func.id in local_funcs
            ):
                continue
            problems.append("check:%d: CheckError に渡す値の出どころが分からない" % node.lineno)
    return problems


# ---------------------------------------------------------------- R9


GUARANTEE_PATTERNS = [
    re.compile(p)
    for p in (
        r"安全です",
        r"安全な状態です",
        r"安全(が|を)保証",
        r"保証(します|されます|されています|できます)",
        r"守られて(い|お)ます",
        r"問題(は)?ありません",
        r"問題なし",
        r"脆弱性(は|が)?(ありません|ない|なし)",
        r"危険(は|が)?(ありません|ない|なし)",
        r"心配(は)?(ありません|ない|いりません)",
        r"(?i)\b(secure|safe|safely|protected|no vulnerabilit(y|ies))\b",
    )
]


def r9_problems(name, tree):
    problems = []
    for line, value in _string_constants(tree):
        for pat in GUARANTEE_PATTERNS:
            if pat.search(value):
                problems.append(
                    "%s:%d: 保証と読める文言 %r がある" % (name, line, value)
                )
    return problems


def _module_assign(tree, target):
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            t = node.targets[0]
            if isinstance(t, ast.Name) and t.id == target:
                return node.value
    return None


def _first_notice_id(fn):
    """build_notices の中で最初に作る list の、先頭の要素の id の値。"""
    for node in ast.walk(fn):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.List):
            elts = node.value.elts
            if elts and isinstance(elts[0], ast.Dict):
                for k, v in zip(elts[0].keys, elts[0].values):
                    if isinstance(k, ast.Constant) and k.value == "id":
                        return v.value if isinstance(v, ast.Constant) else None
    return None


# ---------------------------------------------------------------- R10


def r10_missing():
    """tojimari の各モジュール（__init__ と __main__ を除く）について、
    tests/test_<名前>.py が無いか、あってもそのモジュールを import していないもの。"""
    missing = []
    for name in _module_paths():
        if name.startswith("__"):
            continue
        path = os.path.join(HERE, "test_%s.py" % name)
        if not os.path.exists(path):
            missing.append("tests/test_%s.py が無い" % name)
            continue
        mods = {m for _line, m in _imports(_parse(path))}
        if "tojimari." + name not in mods:
            missing.append("tests/test_%s.py が tojimari.%s を import していない" % (name, name))
    return missing


# ================================================================ テスト


class SanityTest(unittest.TestCase):
    """読み込みそのものが期待どおりかを確かめる（ほかのテストが空振りしないように）。"""

    def test_modules_found(self):
        names = set(_module_paths())
        for name in ("runner", "check", "cli", *ANALYSIS_MODULES, *OUTPUT_MODULES):
            self.assertIn(name, names)

    def test_docstrings_excluded(self):
        tree = ast.parse('"""安全です"""\nX = "a"\n')
        self.assertEqual([(2, "a")], _string_constants(tree))


class R1RunnerOnlyTest(unittest.TestCase):
    def test_only_runner_touches_os(self):
        problems = []
        for name, tree in _trees().items():
            problems.extend(r1_problems(name, tree))
        self.assertEqual([], problems)

    def test_runner_is_where_it_happens(self):
        mods = {m for _line, m in _imports(_trees()["runner"])}
        self.assertIn("subprocess", mods)
        self.assertIn("sqlite3", mods)

    def test_detects(self):
        src = 'import subprocess\nimport os.path\nopen("x")\nP = "/proc/1/stat"\nR = "/proc を読む"\n'
        problems = r1_problems("x", ast.parse(src))
        self.assertEqual(4, len(problems), problems)
        self.assertEqual([], r1_problems("runner", ast.parse(src)))


class R2NoNetworkTest(unittest.TestCase):
    def test_no_network_imports(self):
        paths = list(_module_paths().items()) + [
            (os.path.basename(p), p) for p in _test_paths()
        ]
        problems = []
        for name, path in paths:
            problems.extend(r2_problems(name, _parse(path)))
        self.assertEqual([], problems)

    def test_detects(self):
        for src in (
            "import socket\n",
            "from http import client\n",
            "import urllib.request\n",
            "from urllib.request import urlopen\n",
            "import urllib\nurllib.request.urlopen('x')\n",
            "import ssl as s\n",
        ):
            with self.subTest(src=src):
                self.assertNotEqual([], r2_problems("x", ast.parse(src)))
        self.assertEqual([], r2_problems("x", ast.parse("import urllib.parse\n")))


class R3AnalysisLayerTest(unittest.TestCase):
    def test_analysis_modules_do_not_use_runner(self):
        trees = _trees()
        problems = []
        for name in ANALYSIS_MODULES:
            problems.extend(r3_problems(name, trees[name]))
        self.assertEqual([], problems)

    def test_detects(self):
        ok = "from tojimari.runner import CommandError\n"
        self.assertEqual([], r3_problems("x", ast.parse(ok)))
        ok2 = "from tojimari import runner\nexcept_ = runner.CommandError\n"
        self.assertEqual([], r3_problems("x", ast.parse(ok2)))
        for src in (
            "from tojimari.runner import run_command\n",
            "from tojimari.runner import System\n",
            "from tojimari import runner\nrunner.run_command([], 1)\n",
            "from tojimari import runner as r\nr.scan_processes()\n",
            "from .runner import read_history_db\n",
        ):
            with self.subTest(src=src):
                self.assertNotEqual([], r3_problems("x", ast.parse(src)))


class R4OutputLayerTest(unittest.TestCase):
    def test_output_modules_do_not_reach_check_or_runner(self):
        graph = {name: _tojimari_deps(tree) for name, tree in _trees().items()}
        problems = []
        for name in OUTPUT_MODULES:
            problems.extend(r4_problems(name, graph))
        self.assertEqual([], problems)

    def test_detects(self):
        graph = {"table": {"display", "notices"}, "notices": {"cli"}, "cli": {"check"}}
        self.assertEqual(["table から check に import で届く"], r4_problems("table", graph))


class R5ReadOnlyTest(unittest.TestCase):
    def test_commands_are_read_only(self):
        trees = _trees()
        problems = []
        found = []
        for name, tree in trees.items():
            problems.extend(r5_command_problems(name, tree))
            problems.extend(r5_calls_into_selector(name, tree))
            found.extend(_command_lists(tree))
        self.assertEqual([], problems)
        kinds = {kind for _line, kind, _items in found}
        self.assertEqual({"dnf", "rpm"}, kinds, found)

    def test_no_writes_to_files_or_os(self):
        problems = []
        for name, tree in _trees().items():
            problems.extend(r5_os_problems(name, tree))
        self.assertEqual([], problems)

    def test_sqlite_is_read_only(self):
        trees = _trees()
        problems = []
        for name, tree in trees.items():
            problems.extend(r5_sqlite_problems(name, tree))
        self.assertEqual([], problems)
        suffixes = _uri_suffixes(trees["runner"])
        self.assertTrue(suffixes)
        for key, value in suffixes.items():
            with self.subTest(name=key):
                self.assertRegex(value, r"^\?mode=ro(&|$)")
        connects = [
            c for c in _calls(trees["runner"]) if _dotted(c.func) == "sqlite3.connect"
        ]
        self.assertEqual(1, len(connects))

    def test_detects(self):
        bad = [
            '["/usr/bin/dnf", "install", "-y", "x"]\n',
            '["/usr/bin/dnf", "makecache"]\n',
            '["/usr/bin/dnf", "repoquery", "--installed"]\n',  # --cacheonly が無い
            '["/usr/bin/rpm", "-e", "x"]\n',
            '["rpm", "-qa", "--rebuilddb"]\n',
        ]
        for src in bad:
            with self.subTest(src=src):
                self.assertNotEqual([], r5_command_problems("x", ast.parse(src)))
        good = '["/usr/bin/dnf", "repoquery", "--cacheonly", "--installed"]\n'
        self.assertEqual([], r5_command_problems("x", ast.parse(good)))
        self.assertNotEqual(
            [], r5_calls_into_selector("x", ast.parse('_dnf_repoquery_argv("install")\n'))
        )
        for src in ('open(p, "w")\n', "os.remove(p)\n", "conn.commit()\n", "shutil.rmtree(p)\n"):
            with self.subTest(src=src):
                self.assertNotEqual([], r5_os_problems("x", ast.parse(src)))
        self.assertEqual([], r5_os_problems("x", ast.parse('open(p, "rb")\nopen(p)\n')))
        for src in (
            'U = "?mode=rw"\n',
            'S = "DELETE FROM trans WHERE id = 1"\n',
            "S = 'PRAGMA journal_mode=WAL'\n",
            "sqlite3.connect(p)\n",
        ):
            with self.subTest(src=src):
                self.assertNotEqual([], r5_sqlite_problems("x", ast.parse(src)))


class R6NoShellTest(unittest.TestCase):
    def test_subprocess_uses_list_and_no_shell(self):
        trees = _trees()
        problems = []
        for name, tree in trees.items():
            problems.extend(r6_problems(name, tree))
        self.assertEqual([], problems)
        runs = [c for c in _calls(trees["runner"]) if _dotted(c.func) == "subprocess.run"]
        self.assertEqual(1, len(runs))

    def test_run_command_gets_lists(self):
        """runner.run_command に渡すのは、packages でリストとして作ったものだけ。"""
        trees = _trees()
        pkg = trees["packages"]
        calls = [
            c for c in _calls(trees["runner"]) if _dotted(c.func) == "run_command"
        ]
        self.assertGreaterEqual(len(calls), 1)
        for call in calls:
            with self.subTest(line=call.lineno):
                arg = call.args[0]
                if isinstance(arg, ast.Attribute):
                    self.assertEqual("packages", _dotted(arg.value))
                    node = ast.Name(id=arg.attr)
                elif isinstance(arg, ast.Call):
                    self.assertEqual("packages", _dotted(arg.func.value))
                    node = ast.Call(func=ast.Name(id=arg.func.attr), args=[], keywords=[])
                else:
                    self.fail("run_command に packages 以外の値を渡している")
                self.assertTrue(_list_producing(node, pkg), ast.dump(arg))

    def test_detects(self):
        for src in (
            "subprocess.run(argv)\n",
            "subprocess.run(argv, shell=True)\n",
            'subprocess.run("rpm -qa", shell=False)\n',
            'subprocess.run(f"rpm {x}", shell=False)\n',
            "subprocess.Popen(argv, shell=False)\n",
            'os.system("rpm -qa")\n',
        ):
            with self.subTest(src=src):
                self.assertNotEqual([], r6_problems("x", ast.parse(src)))
        self.assertEqual([], r6_problems("x", ast.parse("subprocess.run(argv, shell=False)\n")))


class R7StdlibOnlyTest(unittest.TestCase):
    def test_only_stdlib(self):
        problems = []
        for name, tree in _trees().items():
            problems.extend(r7_problems(name, tree, {"tojimari"}))
        for path in _test_paths():
            name = os.path.basename(path)
            problems.extend(r7_problems(name, _parse(path), {"tojimari", "tests"}))
        self.assertEqual([], problems)

    def test_detects(self):
        tree = ast.parse("import requests\nfrom yaml import safe_load\nimport json\nfrom . import x\n")
        self.assertEqual(2, len(r7_problems("x", tree, {"tojimari"})))


class R8DisplayTest(unittest.TestCase):
    def test_stderr_goes_through_display(self):
        problems = []
        for name, tree in _trees().items():
            problems.extend(r8_stderr_problems(name, tree))
        self.assertEqual([], problems)

    def test_stderr_is_used_in_check(self):
        """確かめる対象が今のコードにあること（空振りしていないこと）。"""
        tree = _trees()["check"]
        uses = [
            n for n in ast.walk(tree)
            if isinstance(n, ast.Attribute) and n.attr == "stderr_tail"
        ]
        self.assertGreaterEqual(len(uses), 1)

    def test_table_replaces_first(self):
        self.assertEqual([], r8_table_problems(_trees()["table"]))

    def test_check_error_messages(self):
        self.assertEqual([], r8_check_error_problems(_trees()["check"]))

    def test_detects(self):
        for src in (
            "msg = err.stderr_tail\n",
            'msg += "\\n" + err.stderr_tail\n',
            "lines = [x for x in err.stderr_tail.split()]\n",
        ):
            with self.subTest(src=src):
                self.assertNotEqual([], r8_stderr_problems("x", ast.parse(src)))
        good = (
            "if err.stderr_tail:\n"
            "    m = [display.replace_and_clip(l) for l in err.stderr_tail.split()]\n"
            "    n = display.replace_controls(err.stderr_tail)\n"
        )
        self.assertEqual([], r8_stderr_problems("x", ast.parse(good)))
        table_bad = (
            "def render_table(report):\n"
            "    x = report['a']\n"
            "    report = display.replace_controls_deep(report)\n"
        )
        self.assertNotEqual([], r8_table_problems(ast.parse(table_bad)))
        self.assertNotEqual(
            [],
            r8_table_problems(ast.parse("def render_table(report):\n    return report\n")),
        )
        self.assertNotEqual(
            [], r8_check_error_problems(ast.parse("raise CheckError(err.stderr_tail)\n"))
        )


class R9NoGuaranteeTest(unittest.TestCase):
    def test_no_guarantee_wording(self):
        problems = []
        for name, tree in _trees().items():
            problems.extend(r9_problems(name, tree))
        self.assertEqual([], problems)

    def test_not_a_guarantee_comes_first(self):
        tree = _trees()["notices"]
        value = _module_assign(tree, "NOT_A_GUARANTEE")
        self.assertIsInstance(value, ast.Constant)
        self.assertIn("ものではありません", value.value)
        fn = _function(tree, "build_notices")
        self.assertIsNotNone(fn)
        self.assertEqual("not_a_guarantee", _first_notice_id(fn))

    def test_detects(self):
        for text in (
            "このVMは安全です",
            "脆弱性はありません",
            "問題ありません",
            "Your system is secure",
            "安全を保証します",
        ):
            with self.subTest(text=text):
                tree = ast.parse("X = %r\n" % text)
                self.assertNotEqual([], r9_problems("x", tree))
        ok = ast.parse(
            "X = 'この表示は確認の補助であり、安全であることを示すものではありません。'\n"
            "Y = 'not_a_guarantee'\n"
        )
        self.assertEqual([], r9_problems("x", ok))


class R10TestFilesTest(unittest.TestCase):
    def test_each_module_has_test_file(self):
        self.assertEqual([], r10_missing())


if __name__ == "__main__":
    unittest.main()
