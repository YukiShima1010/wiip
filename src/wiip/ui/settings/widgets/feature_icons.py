"""機能アイコン（QPainter の線画。フォントに依存しない）。32×32 の座標系で描いて拡大する。"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from ... import style

KEYS = ("radial_menu", "preview", "keybinds", "window_ops", "cycle", "stash", "drag_snap", "cli")


def _poly(p: QPainter, pts: list[tuple[float, float]]) -> None:
    path = QPainterPath(QPointF(*pts[0]))
    for x, y in pts[1:]:
        path.lineTo(x, y)
    p.drawPath(path)


def _arrow_head(p: QPainter, tip: tuple[float, float], angle_deg: float, size: float = 4.0) -> None:
    a = math.radians(angle_deg)
    for d in (150, -150):
        b = a + math.radians(d)
        _poly(p, [tip, (tip[0] + size * math.cos(b), tip[1] + size * math.sin(b))])


def paint_icon(p: QPainter, key: str, line: QColor, soft: QColor) -> None:
    """32×32 の枠に key のアイコンを描く。line=線の色、soft=塗りの色（半透明）。"""
    pen = QPen(line, 2.0)
    pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen); p.setBrush(Qt.NoBrush)
    if key == "radial_menu":
        c = QPointF(16, 16)
        seg = QPainterPath()                       # 右上の扇を塗る
        seg.moveTo(c); seg.arcTo(QRectF(3, 3, 26, 26), 67.5, -45.0 * 1); seg.closeSubpath()
        p.fillPath(seg, soft)
        p.drawEllipse(c, 13, 13)
        p.drawEllipse(c, 4, 4)
        for i in range(8):
            a = math.radians(22.5 + 45 * i)
            p.drawLine(QPointF(16 + 4 * math.cos(a), 16 - 4 * math.sin(a)),
                       QPointF(16 + 13 * math.cos(a), 16 - 13 * math.sin(a)))
    elif key == "preview":
        p.drawRoundedRect(QRectF(4, 6, 24, 20), 4, 4)
        p.setBrush(soft); p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(9, 11, 14, 10), 2.5, 2.5)
    elif key == "keybinds":
        p.drawRoundedRect(QRectF(4, 5, 24, 22), 5, 5)
        _poly(p, [(11, 19), (16, 13), (21, 19)])
    elif key == "window_ops":
        p.drawLine(QPointF(6, 16), QPointF(26, 16)); p.drawLine(QPointF(16, 6), QPointF(16, 26))
        for tip, ang in (((26, 16), 0), ((6, 16), 180), ((16, 6), -90), ((16, 26), 90)):
            _arrow_head(p, tip, ang + 180)
    elif key == "cycle":
        p.drawArc(QRectF(6, 6, 20, 20), int(60 * 16), int(280 * 16))
        end = math.radians(60)          # 弧の始点側に矢じり
        tip = (16 + 10 * math.cos(end), 16 - 10 * math.sin(end))
        _arrow_head(p, tip, -150 + 0, 5)
    elif key == "stash":
        p.drawRoundedRect(QRectF(4, 5, 24, 22), 4, 4)
        p.setBrush(soft); p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(21, 9, 7, 14), 2, 2)
    elif key == "drag_snap":
        p.setBrush(soft); p.setPen(Qt.NoPen)
        p.drawRect(QRectF(5, 5, 11, 11))
        p.setBrush(Qt.NoBrush); p.setPen(pen)
        p.drawRoundedRect(QRectF(4, 4, 24, 24), 4, 4)
        p.drawLine(QPointF(16, 4), QPointF(16, 28)); p.drawLine(QPointF(4, 16), QPointF(28, 16))
    elif key == "cli":
        p.drawRoundedRect(QRectF(4, 6, 24, 20), 4, 4)
        _poly(p, [(10, 12), (15, 16), (10, 20)])
        p.drawLine(QPointF(17.5, 20.5), QPointF(23, 20.5))


class FeatureIcon(QWidget):
    """角丸の地（アクセント色の薄い塗り）に線画のアイコンを載せる。"""

    def __init__(self, key: str, size: int = 56, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.key = key
        self._active = True
        self.setFixedSize(size, size)

    def set_active(self, on: bool) -> None:
        self._active = on
        self.update()

    def paintEvent(self, _e) -> None:
        c = style.colors()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        main = QColor(c["accent"] if self._active else c["text2"])
        bg = QColor(main); bg.setAlphaF(0.16)
        soft = QColor(main); soft.setAlphaF(0.38)
        r = QRectF(self.rect())
        path = QPainterPath(); path.addRoundedRect(r, r.width() * 0.26, r.width() * 0.26)
        p.fillPath(path, bg)
        s = r.width() * 0.58 / 32.0
        p.translate(r.center()); p.scale(s, s); p.translate(-16, -16)
        paint_icon(p, self.key, main, soft)
