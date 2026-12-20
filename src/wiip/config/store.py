"""設定ストア: 読込・検証・変更通知・アトミック保存。"""
from __future__ import annotations

import copy
import json
import logging
import os
import time
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal

from .. import paths
from .defaults import CONFIG_SCHEMA
from .migrate import TooNew, backup, migrate
from .schema import defaults, get_path, set_path, validate

log = logging.getLogger("wiip.config")


class ConfigStore(QObject):
    changed = Signal(str)       # 変わったキーのドット区切りパス
    notice = Signal(str)        # ユーザーに通知したい i18n キー

    def __init__(self, path: Path | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.path = path or (paths.data_dir() / "config.json")
        self.data: dict = defaults(CONFIG_SCHEMA)
        self.read_only = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self.save_now)

    def load(self) -> None:
        if not self.path.exists():
            self.data = defaults(CONFIG_SCHEMA)
            self.save_now()
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("root is not an object")
        except (OSError, ValueError) as e:
            log.error("config broken: %s", e)
            try:
                os.replace(self.path, self.path.with_name(f"config.json.broken.{int(time.time())}"))
            except OSError:
                pass
            self.data = defaults(CONFIG_SCHEMA)
            self.notice.emit("notice.config_broken")
            self.save_now()
            return
        try:
            migrated, old = migrate(raw)
            if old < migrated["schema_version"]:
                backup(self.path, old)
        except TooNew:
            migrated, _ = raw, 0
            migrated["schema_version"] = defaults(CONFIG_SCHEMA)["schema_version"]
            self.read_only = True
            self.notice.emit("notice.config_too_new")
        except Exception:  # 移行失敗: 既定値で起動
            log.exception("migration failed")
            migrated = {}
            self.notice.emit("notice.migration_failed")
        self.data, issues = validate(migrated, CONFIG_SCHEMA)
        for i in issues:
            log.info("config issue %s: %s", i.path, i.message)
        if not self.read_only:
            self.save_now()

    def reload(self) -> None:
        """ディスクの config.json を読み直して全体の変更として通知する。"""
        self._timer.stop()
        self.read_only = False
        self.load()
        self.changed.emit("")

    def get(self, path: str) -> Any:
        return copy.deepcopy(get_path(self.data, path))

    def set(self, path: str, value: Any) -> None:
        candidate = copy.deepcopy(self.data)
        set_path(candidate, path, copy.deepcopy(value))
        clean, _ = validate(candidate, CONFIG_SCHEMA)
        new = get_path(clean, path)
        if new == get_path(self.data, path):
            return
        self.data = clean
        self.changed.emit(path)
        self._timer.start()

    def save_now(self) -> None:
        self._timer.stop()
        if self.read_only:
            return
        tmp = self.path.with_name(self.path.name + ".tmp")
        try:
            tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            log.exception("config save failed")

    def export_to(self, file: Path) -> None:
        file.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")

    def import_from(self, file: Path) -> bool:
        try:
            raw = json.loads(file.read_text(encoding="utf-8"))
            migrated, _ = migrate(raw)
        except (OSError, ValueError, TooNew):
            return False
        self.data, _ = validate(migrated, CONFIG_SCHEMA)
        self.changed.emit("")
        self._timer.start()
        return True

    def reset(self) -> None:
        backup(self.path, self.data.get("schema_version", 0))
        self.data = defaults(CONFIG_SCHEMA)
        self.changed.emit("")
        self.save_now()
