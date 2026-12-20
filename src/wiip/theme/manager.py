"""テーマ管理: 内蔵+ユーザー、適用、OS 追従。"""
from __future__ import annotations

import copy
import logging
import re
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from .. import paths
from .io import ImportError_, read_theme_file, write_theme_file
from .model import Theme, clean_theme

log = logging.getLogger("wiip.theme")
HIGH_CONTRAST_ID = "high-contrast"


class ThemeManager(QObject):
    current_changed = Signal(object)    # Theme
    list_changed = Signal()

    def __init__(self, config, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.config = config
        self._themes: dict[str, Theme] = {}
        self._os_dark = True
        self._os_hc = False
        self._current: Theme | None = None
        self.reload()
        config.changed.connect(self._on_config)

    # ---- 一覧 ----
    def reload(self) -> None:
        self._themes.clear()
        for f in sorted((paths.resource_dir() / "themes").glob("*.json")):
            self._load(f, True)
        for f in sorted(paths.sub("themes").glob("*.json")):
            self._load(f, False)
        self.list_changed.emit()
        self.apply()

    def _load(self, f: Path, builtin: bool) -> None:
        try:
            data, _ = read_theme_file(f)
        except ImportError_ as e:
            log.warning("theme %s skipped: %s", f.name, e.code)
            return
        if data["id"] in self._themes:       # 内蔵優先
            return
        self._themes[data["id"]] = Theme(data, builtin)

    def all(self) -> list[Theme]:
        return list(self._themes.values())

    def get(self, tid: str) -> Theme | None:
        return self._themes.get(tid)

    @property
    def current(self) -> Theme:
        return self._current or next(iter(self._themes.values()))

    # ---- 適用 ----
    def set_os_state(self, dark: bool, high_contrast: bool) -> None:
        self._os_dark, self._os_hc = dark, high_contrast
        self.apply()

    def resolve_id(self) -> str:
        c = self.config
        if c.get("theme.respect_high_contrast") and self._os_hc and HIGH_CONTRAST_ID in self._themes:
            return HIGH_CONTRAST_ID
        if c.get("theme.mode") == "system":
            return c.get("theme.dark_id" if self._os_dark else "theme.light_id")
        return c.get("theme.id")

    def apply(self) -> None:
        t = self._themes.get(self.resolve_id()) or self._themes.get("blue-hawaii") or self._themes.get("frost-dark") or (
            next(iter(self._themes.values()), None))
        if t is None:
            return
        if t is not self._current:
            self._current = t
            self.current_changed.emit(t)

    def _on_config(self, path: str) -> None:
        if path == "" or path.startswith("theme."):
            self.apply()

    # ---- 編集・保存 ----
    def unique_id(self, base: str) -> str:
        base = re.sub(r"[^a-z0-9-]", "-", base.lower()).strip("-") or "custom"
        base = base[:36]
        if base not in self._themes:
            return base
        n = 2
        while f"{base}-{n}" in self._themes:
            n += 1
        return f"{base}-{n}"

    def save_user_theme(self, data: dict) -> Theme:
        data, _ = clean_theme(copy.deepcopy(data))
        existing = self._themes.get(data["id"])
        if existing and existing.builtin:
            data["id"] = self.unique_id(data["id"] + "-copy")
        write_theme_file(data, paths.sub("themes") / f"{data['id']}.json")
        t = Theme(data, False)
        self._themes[data["id"]] = t
        self.list_changed.emit()
        if self._current is not None and self._current.id == data["id"]:
            self._current = None          # 使用中のテーマを書き換えたときだけ再適用（無関係な保存で UI を作り直さない）
        self.apply()
        return t

    def duplicate(self, tid: str) -> Theme | None:
        src = self._themes.get(tid)
        if not src:
            return None
        d = copy.deepcopy(src.data)
        d["id"] = self.unique_id(tid + "-copy")
        d["author"] = ""
        return self.save_user_theme(d)

    def delete(self, tid: str) -> bool:
        t = self._themes.get(tid)
        if not t or t.builtin:
            return False
        try:
            (paths.sub("themes") / f"{tid}.json").unlink()
        except OSError:
            return False
        del self._themes[tid]
        self.list_changed.emit()
        if self._current is not None and self._current.id == tid:
            self._current = None
        self.apply()
        return True

    def export(self, tid: str, dest: Path) -> bool:
        t = self._themes.get(tid)
        if not t:
            return False
        write_theme_file(t.data, dest)
        return True
