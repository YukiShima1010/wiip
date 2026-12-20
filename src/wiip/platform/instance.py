"""単一インスタンス（名前付きミューテックス）。"""
from __future__ import annotations

import ctypes
import hashlib
import os

from . import win32 as W

_handle = None


def user_hash() -> str:
    return hashlib.sha256((os.environ.get("USERDOMAIN", "") + "\\" + os.environ.get("USERNAME", "")).encode()).hexdigest()[:12]


def tag() -> str:
    """ユーザー + データフォルダごとの識別子（ミューテックス名・パイプ名に使う）。"""
    from .. import paths
    return hashlib.sha256((user_hash() + str(paths.data_dir())).encode()).hexdigest()[:12]


def acquire() -> bool:
    """最初のインスタンスなら True。"""
    global _handle
    _handle = W.kernel32.CreateMutexW(None, True, f"Local\\wiip-{tag()}")
    return ctypes.get_last_error() != 183      # ERROR_ALREADY_EXISTS
