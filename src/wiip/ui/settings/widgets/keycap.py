"""キーキャップ（角丸・下に影のあるキー表示）と、キーの並び。"""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QWidget

from ... import style
from .keys import key_label


class KeyCap(QWidget):
    def __init__(self, text: str, accent: bool = False, big: bool = False, warn: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.text, self.accent, self.big, self.warn = text, accent, big, warn
        f = self.font(); f.setPixelSize(15 if big else 12); f.setBold(True)
        self.setFont(f)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setAccessibleName(text)

    def sizeHint(self) -> QSize:             # noqa: N802
        fm = QFontMetrics(self.font())
        pad = 24 if self.big else 16
        h = 34 if self.big else 26
        return QSize(max(h, fm.horizontalAdvance(self.text) + pad), h + 3)

    def minimumSizeHint(self) -> QSize:      # noqa: N802
        return self.sizeHint()

    def paintEvent(self, _e) -> None:        # noqa: N802
        c = style.colors()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height() - 3
        shadow = style.parse_color(c["text"]); shadow.setAlpha(60)
        p.setPen(Qt.NoPen); p.setBrush(shadow)
        p.drawRoundedRect(QRectF(0.5, 3, w - 1, h), 6, 6)
        face = style.parse_color(c["accent"]) if self.accent else style.parse_color(c["fill_hover"])
        if self.accent:
            face.setAlpha(70)
        p.setBrush(face)
        p.setPen(QPen(style.parse_color(c["warn"] if self.warn else c["sep_strong"]), 1.5 if self.warn else 1))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 6, 6)
        p.setPen(style.parse_color(c["text"]))
        p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, self.text)


class KeyCaps(QWidget):
    """キー名のリストをキーキャップで並べる（「+」は付けない）。prefix があれば先頭に「トリガーキー +」風のキャップ。"""

    def __init__(self, i18n, names: list[str], prefix: str = "", accent: bool = False, big: bool = False,
                 warn: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(4)
        self.caps: list[KeyCap] = []
        if prefix:
            self._add(KeyCap(prefix, accent=True, big=big, warn=warn), lay)
        for n in names:
            self._add(KeyCap(key_label(i18n, n), accent=accent, big=big, warn=warn), lay)

    def _add(self, cap: KeyCap, lay) -> None:
        self.caps.append(cap)
        lay.addWidget(cap)
