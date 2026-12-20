"""IPC のメッセージ形式と URL スキームの解釈（純粋ロジック）。"""
from __future__ import annotations

import json
import re
from urllib.parse import parse_qs, unquote, urlsplit

VERSION = 1
MAX_BYTES = 64 * 1024
COMMANDS = ("ping", "status", "list", "run", "pause", "resume", "show_settings", "show_hello", "reload", "unstash_all", "quit")
LIST_KINDS = ("actions", "keybinds", "windows", "screens")
_ACTION_RE = re.compile(r"^[A-Za-z0-9_:\-]{1,64}$")


class ProtocolError(ValueError):
    pass


def encode_request(cmd: str, args: dict | None = None) -> bytes:
    return json.dumps({"v": VERSION, "cmd": cmd, "args": args or {}}, ensure_ascii=False).encode("utf-8")


def decode_request(data: bytes) -> tuple[str, dict]:
    if len(data) > MAX_BYTES:
        raise ProtocolError("too large")
    try:
        obj = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise ProtocolError("bad json") from e
    if not isinstance(obj, dict) or obj.get("v") != VERSION:
        raise ProtocolError("bad version")
    cmd, args = obj.get("cmd"), obj.get("args", {})
    if cmd not in COMMANDS or not isinstance(args, dict):
        raise ProtocolError("bad command")
    return cmd, args


def ok(result=None) -> bytes:
    return json.dumps({"ok": True, "result": result}, ensure_ascii=False).encode("utf-8")


def err(code: str, message: str = "") -> bytes:
    return json.dumps({"ok": False, "error": {"code": code, "message": message}}, ensure_ascii=False).encode("utf-8")


def decode_response(data: bytes) -> dict:
    obj = json.loads(data.decode("utf-8"))
    if not isinstance(obj, dict) or "ok" not in obj:
        raise ProtocolError("bad response")
    return obj


def parse_url(url: str) -> dict | None:
    """`wiip://run/<action>?screen=<n>` だけを受理する。それ以外は None。"""
    try:
        u = urlsplit(url.strip())
    except ValueError:
        return None
    if u.scheme.lower() != "wiip" or u.netloc.lower() != "run":
        return None
    action = unquote(u.path.lstrip("/"))
    if not _ACTION_RE.match(action):
        return None
    args: dict = {"action": action, "source": "url"}
    q = parse_qs(u.query, keep_blank_values=False)
    extra = set(q) - {"screen"}
    if extra:
        return None
    if "screen" in q:
        try:
            n = int(q["screen"][0])
        except ValueError:
            return None
        if not 0 <= n < 64:
            return None
        args["screen_id"] = n
    return {"cmd": "run", "args": args}
