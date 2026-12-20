"""多言語: JSON ロケール、フォールバック、実行時切替。"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from .. import paths

log = logging.getLogger("wiip.i18n")
MAX_BYTES = 256 * 1024
FALLBACK = "en"


def flatten(d: dict, prefix: str = "") -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in d.items():
        if k == "meta" and not prefix:
            continue
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, key + "."))
        elif isinstance(v, str):
            out[key] = v
    return out


def load_locale(path: Path) -> tuple[dict, dict[str, str]] | None:
    try:
        if path.stat().st_size > MAX_BYTES:
            return None
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
        meta = raw.get("meta", {})
        if not isinstance(meta, dict) or not isinstance(meta.get("code"), str):
            return None
        return meta, flatten(raw)
    except (OSError, ValueError, AttributeError):
        return None


# Windows の LANGID（下位 10 bit が主言語）→ 内蔵ロケール。
# 参照: Microsoft「Language Identifier Constants and Strings」
_PRIMARY = {0x11: "ja", 0x09: "en", 0x0A: "es", 0x07: "de", 0x0C: "fr", 0x12: "ko", 0x16: "pt-BR"}
# 中国語は副言語で分ける: 簡体字（中国 0x0804・シンガポール 0x1004）だけ zh-CN。繁体字（台湾・香港・マカオ）は英語にする
_SIMPLIFIED_CHINESE = {0x0804, 0x1004}


def language_for_langid(langid: int) -> str:
    if langid in _SIMPLIFIED_CHINESE:
        return "zh-CN"
    return _PRIMARY.get(langid & 0x3FF, FALLBACK)


def system_language() -> str:
    try:
        from ..platform import registry
        return language_for_langid(registry.ui_langid())
    except Exception:
        return FALLBACK


class I18n(QObject):
    language_changed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._tables: dict[str, dict[str, str]] = {}
        self._meta: dict[str, dict] = {}
        self.code = FALLBACK
        self.reload()

    def reload(self) -> None:
        self._tables.clear(); self._meta.clear()
        for base in (paths.resource_dir() / "locales", paths.sub("locales")):
            for f in sorted(base.glob("*.json")):
                r = load_locale(f)
                if r:
                    self._meta[r[0]["code"]] = {**r[0], "builtin": base.name == "locales" and base.parent.name == "resources"}
                    self._tables[r[0]["code"]] = r[1]

    def available(self) -> list[dict]:
        return [{"code": c, "name": m.get("name", c), "machine_translated": bool(m.get("machine_translated"))}
                for c, m in self._meta.items()]

    def set_language(self, code: str) -> None:
        if code == "system":
            code = system_language()
        if code not in self._tables:
            code = FALLBACK
        if code != self.code:
            self.code = code
            self.language_changed.emit(code)

    def t(self, key: str, **params) -> str:
        s = self._tables.get(self.code, {}).get(key) or self._tables.get(FALLBACK, {}).get(key) or key
        if params:
            class _D(dict):
                def __missing__(self, k):
                    return "{" + k + "}"
            try:
                return s.format_map(_D(params))
            except (ValueError, IndexError, KeyError, AttributeError):
                return s
        return s

    def missing_count(self, code: str) -> int:
        return len(set(self._tables.get(FALLBACK, {})) - set(self._tables.get(code, {})))
