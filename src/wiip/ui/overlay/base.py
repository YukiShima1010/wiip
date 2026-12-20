"""クリック透過・非フォーカス・キャプチャ除外のオーバーレイ基底。"""
from __future__ import annotations

import logging

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

from ...platform import win32 as W

log = logging.getLogger("wiip.overlay")


class OverlayWindow(QWidget):
    def __init__(self) -> None:
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.theme = None
        self.snap = None
        self.style_backend = "snapshot"
        self._affinity_done = False
        self.virtual = False            # True: 画面には出さず、描画だけに使う（テーマのアニメーションプレビュー）
        self.virtual_visible = False

    # 仮想表示では show/hide を内部フラグだけにする（ウィンドウは実際には出ない）
    def show(self) -> None:             # noqa: D401
        if self.virtual:
            self.virtual_visible = True
            self.update()
        else:
            super().show()

    def raise_(self) -> None:
        if not self.virtual:
            super().raise_()

    def hide(self) -> None:
        if self.virtual:
            self.virtual_visible = False
            self.update()
        else:
            super().hide()

    def is_shown(self) -> bool:
        return self.virtual_visible if self.virtual else self.isVisible()

    def set_theme(self, theme) -> None:
        self.theme = theme
        self.update()

    def set_snapshot(self, snap) -> None:
        self.snap = snap

    def showEvent(self, e) -> None:
        super().showEvent(e)
        if not self._affinity_done:
            self._affinity_done = True
            try:    # 自分自身がスナップショットに写り込まないようにする（失敗しても続行）
                W.user32.SetWindowDisplayAffinity(int(self.winId()), W.WDA_EXCLUDEFROMCAPTURE)
            except Exception:
                log.debug("display affinity failed", exc_info=True)
