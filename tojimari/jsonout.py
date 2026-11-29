"""check のレポートを JSON の文字列にする。何も実行しない。"""

import json
import re

_DEL_C1 = re.compile("[\x7f-\x9f]")


def _escape(match) -> str:
    return f"\\u{ord(match.group()):04x}"


def render_json(report) -> str:
    """JSON の文字列（末尾に改行 1 つ）を返す。DEL と C1 は `\\u` と 16 進 4 桁の形にする。"""
    text = json.dumps(report, ensure_ascii=False, indent=2)
    return _DEL_C1.sub(_escape, text) + "\n"
