"""IPC クライアント（CLI 用。Qt 非依存）。"""
from __future__ import annotations

from multiprocessing.connection import AuthenticationError, Client

from . import protocol
from .common import load_key, pipe_address


class NotRunning(Exception):
    """常駐プロセスに繋がらない。"""


def request(cmd: str, args: dict | None = None) -> dict:
    """応答の dict（{"ok": ...}）を返す。繋がらなければ NotRunning。"""
    key = load_key(create=False)
    if key is None:
        raise NotRunning("no key")
    try:
        conn = Client(pipe_address(), family="AF_PIPE", authkey=key)
    except (FileNotFoundError, AuthenticationError, OSError) as e:
        raise NotRunning(str(e)) from e
    try:
        conn.send_bytes(protocol.encode_request(cmd, args))
        return protocol.decode_response(conn.recv_bytes(protocol.MAX_BYTES * 16))
    except (OSError, EOFError) as e:
        raise NotRunning(str(e)) from e
    finally:
        conn.close()


def is_running() -> bool:
    try:
        return bool(request("ping").get("ok"))
    except NotRunning:
        return False
