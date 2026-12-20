"""版の比較（純粋）。`1.2.3`・`v1.2.3`・`1.2.3rc1` を扱う。"""
from __future__ import annotations

import re

_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:(a|b|rc)(\d+))?$")
_PRE = {"a": 0, "b": 1, "rc": 2}


def parse(v: str) -> tuple[int, int, int, int, int] | None:
    """比較できるタプルにする。正式版はプレリリースより大きい。読めなければ None。"""
    if not isinstance(v, str):
        return None
    m = _RE.match(v.strip())
    if not m:
        return None
    major, minor, patch, pre, n = m.groups()
    rank, num = (_PRE[pre], int(n)) if pre else (3, 0)
    return int(major), int(minor), int(patch), rank, num


def is_prerelease(v: str) -> bool:
    p = parse(v)
    return p is not None and p[3] < 3


def is_newer(remote: str, local: str) -> bool:
    """remote が local より新しい正式版なら True。プレリリースや読めない版は False。"""
    r, l = parse(remote), parse(local)
    if r is None or l is None or r[3] < 3:
        return False
    return r > l
