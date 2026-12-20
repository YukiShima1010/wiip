"""短いメッセージのトースト（ピル型ガラス）。"""
from __future__ import annotations

from PySide6.QtCore import QRect, QRectF, QTimer, Qt
from PySide6.QtGui import QFont, QFontMetrics, QPainter

from ..glass.painter import GlassStyle, paint_glass, qcolor, rounded_path
from .base import OverlayWindow
from .. import style as ui_style

M = 24


class ToastOverlay(OverlayWindow):
    def __init__(self) -> None:
        super().__init__()
        self._text = ""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def show_message(self, text: str, work_logical: QRect, ms: int = 2400) -> None:
        if self.theme is None:
            return
        self._text = text
        f = self._font()
        w = min(480, QFontMetrics(f).horizontalAdvance(text) + 48)
        w, h = max(w, 120), 40
        self.resize(w + 2 * M, h + 2 * M)
        self.move(work_logical.center().x() - self.width() // 2, work_logical.bottom() - 48 - h - M)
        self.show(); self.raise_(); self.update()
        self._timer.start(ms)

    def _font(self) -> QFont:
        return ui_style.ui_font(13, QFont.Medium)

    def paintEvent(self, _e) -> None:
        if self.theme is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(M, M, -M, -M)
        style = GlassStyle.from_theme(self.theme, self.style_backend)
        paint_glass(p, rounded_path(rect, rect.height() / 2), self.snap, self.pos(), style)
        p.setFont(self._font()); p.setPen(qcolor(self.theme["ui"]["text"]))
        p.drawText(rect, Qt.AlignCenter | Qt.TextSingleLine, p.fontMetrics().elidedText(self._text, Qt.ElideRight, int(rect.width() - 32)))
        p.end()
