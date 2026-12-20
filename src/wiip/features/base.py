"""機能の基底と、ON/OFF を再起動なしで反映する FeatureManager。"""
from __future__ import annotations

import logging

from PySide6.QtCore import QObject, Signal

log = logging.getLogger("wiip.feature")


class Feature(QObject):
    key = ""
    status_changed = Signal(str)

    def __init__(self, config, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.config = config
        self.status = "stopped"          # stopped | running | waiting | failed
        self.status_detail: str | None = None

    def set_status(self, s: str, detail: str | None = None) -> None:
        self.status, self.status_detail = s, detail
        self.status_changed.emit(s)

    def start(self) -> None:
        self.set_status("running")

    def stop(self) -> None:
        self.set_status("stopped")

    def on_config_changed(self, path: str) -> None:
        pass


class FeatureManager(QObject):
    failed = Signal(str)       # feature key

    def __init__(self, config, features: list[Feature], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.config = config
        self.features = {f.key: f for f in features}
        config.changed.connect(self._on_changed)

    def start_all(self) -> None:
        for k in self.features:
            self._sync(k)

    def stop_all(self) -> None:
        for f in self.features.values():
            if f.status in ("running", "waiting"):
                try:
                    f.stop()
                except Exception:
                    log.exception("stop %s", f.key)

    def _sync(self, key: str) -> None:
        f = self.features[key]
        want = bool(self.config.get(f"features.{key}.enabled"))
        active = f.status in ("running", "waiting")
        try:
            if want and not active:
                f.start()
            elif not want and active:
                f.stop()
        except Exception:
            log.exception("feature %s failed", key)
            f.set_status("failed", "error.feature_failed")
            self.failed.emit(key)

    def _on_changed(self, path: str) -> None:
        if path == "":
            for k in self.features:
                self._sync(k)
                self.features[k].on_config_changed("")
            return
        parts = path.split(".")
        if parts[0] == "features" and len(parts) >= 2 and parts[1] in self.features:
            k = parts[1]
            if parts[2:] == ["enabled"]:
                self._sync(k)
            elif self.features[k].status in ("running", "waiting"):
                self.features[k].on_config_changed(path)
