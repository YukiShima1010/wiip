"""すりガラス窓の共通基底: DWM バックドロップ + テーマ色の色かぶせ + QSS + アイコン + 前面化。"""
from __future__ import annotations

import logging

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPainter
from PySide6.QtWidgets import QWidget

from ..platform import dwm, inject, windows
from . import style

log = logging.getLogger("wiip.glasswindow")


class GlassWindow(QWidget):
    def __init__(self, app, object_name: str = "settings_root", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.app = app
        self.setObjectName(object_name)
        self.setWindowIcon(app.qapp.windowIcon())
        self._backdrop = dwm.supports_backdrop()
        if self._backdrop:
            self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._backdrop_done = False
        if hasattr(app, "register_window"):
            app.register_window(self)

    # ---- テーマ・設定 ----
    def apply_theme(self, theme=None) -> None:
        """QSS の再適用とダーク設定。派生クラスで拡張する（style.set_theme は呼び出し側が済ませる）。"""
        self.setStyleSheet(style.build_qss())
        if self._backdrop_done:
            dwm.set_dark(int(self.winId()), style.is_dark())
        self.update()

    def _blur(self) -> bool:
        return bool(self.app.config.get("window.blur"))

    def apply_window_prefs(self) -> None:
        """透過度・ぼかしの設定変更を反映する。"""
        if self._backdrop and self._backdrop_done:
            dwm.apply_backdrop(int(self.winId()), dwm.backdrop_kind(self._blur()))
        self.update()

    def set_app_icon(self, icon: QIcon) -> None:
        self.setWindowIcon(icon)

    def _tint_alpha(self) -> float:
        if not self._backdrop:
            return 1.0
        return style.window_alpha(float(style.colors()["tint_alpha"]), float(self.app.config.get("window.transparency")))

    def paintEvent(self, _e) -> None:      # noqa: N802
        c = style.colors()
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.rect(), style.qc(c["tint"], self._tint_alpha()))

    # ---- 表示 ----
    def showEvent(self, e) -> None:        # noqa: N802
        super().showEvent(e)
        if not self._backdrop_done:
            self._backdrop_done = True
            hwnd = int(self.winId())
            dwm.set_dark(hwnd, style.is_dark())
            dwm.set_round_corners(hwnd)
            if self._backdrop and not dwm.apply_backdrop(hwnd, dwm.backdrop_kind(self._blur())):
                log.warning("DWM backdrop failed; falling back to solid tint")
                self._backdrop = False
                self.setAttribute(Qt.WA_TranslucentBackground, False)
                self.update()

    def show_and_raise(self) -> None:
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()
        hwnd = int(self.winId())
        if windows.foreground_window(own_pid=-1) != hwnd:
            inject.release_alt()
            windows.activate(hwnd)
