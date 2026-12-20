"""磨りガラス背景の供給元。スナップショット方式か色かぶせのみかを決める。"""
from __future__ import annotations

from PySide6.QtCore import QObject

from ...platform import registry
from .snapshot import GlassSnapshot


class GlassService(QObject):
    def __init__(self, config, themes, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.config, self.themes = config, themes
        self.snap = GlassSnapshot()

    def backend(self) -> str:
        b = self.config.get("glass.backend")
        if b == "auto":
            b = "snapshot"
        if self.config.get("glass.respect_os_transparency") and not registry.transparency_enabled():
            b = "tint"
        return b

    def prepare(self, qscreen) -> str:
        """qscreen の背景を撮ってぼかす。使うべき方式名を返す。"""
        b = self.backend()
        if b == "snapshot":
            self.snap.capture(qscreen)
            g = self.themes.current["glass"]
            self.snap.update_blur(g["blur_radius"], g["saturation"])
        return b

    @property
    def current_logical(self):
        return self.snap.logical
