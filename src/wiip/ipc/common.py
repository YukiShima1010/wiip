"""IPC の共通部（パイプ名・認証鍵）。Qt 非依存。"""
from __future__ import annotations

import os
import secrets

from .. import paths
from ..platform import instance


def pipe_address() -> str:
    return rf"\\.\pipe\wiip-{instance.tag()}"


def key_path():
    return paths.data_dir() / "ipc.key"


def load_key(create: bool) -> bytes | None:
    p = key_path()
    try:
        k = p.read_bytes()
        if len(k) >= 16:
            return k
    except OSError:
        pass
    if not create:
        return None
    k = secrets.token_bytes(32)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_bytes(k)
    os.replace(tmp, p)
    return k
