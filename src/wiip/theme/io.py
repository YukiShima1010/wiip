"""テーマのインポート/エクスポート（信頼しない入力として検証）。"""
from __future__ import annotations

import json
from pathlib import Path

from ..config.migrate import TooNew, migrate
from ..config.schema import Issue
from .model import clean_theme

MAX_BYTES = 64 * 1024
MAX_DEPTH = 8


class ImportError_(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code     # i18n キー末尾（error.theme.<code>）


def _depth(v, d=0) -> int:
    if isinstance(v, dict):
        return max([_depth(x, d + 1) for x in v.values()] + [d + 1])
    if isinstance(v, list):
        return max([_depth(x, d + 1) for x in v] + [d + 1])
    return d


def parse_theme(raw: bytes) -> tuple[dict, list[Issue]]:
    if len(raw) > MAX_BYTES:
        raise ImportError_("too_large")
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError):
        raise ImportError_("invalid_json") from None
    if not isinstance(data, dict) or _depth(data) > MAX_DEPTH:
        raise ImportError_("invalid_structure")
    try:
        data, _ = migrate(data, "theme")
    except TooNew:
        raise ImportError_("too_new") from None
    return clean_theme(data)


def read_theme_file(path: Path) -> tuple[dict, list[Issue]]:
    try:
        with open(path, "rb") as f:
            raw = f.read(MAX_BYTES + 1)
    except OSError:
        raise ImportError_("unreadable") from None
    return parse_theme(raw)


def write_theme_file(theme: dict, path: Path) -> None:
    path.write_text(json.dumps(theme, indent=2, ensure_ascii=False), encoding="utf-8")
