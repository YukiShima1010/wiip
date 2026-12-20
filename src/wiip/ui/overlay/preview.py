"""配置後の枠のプレビュー（角丸・半透明・ぼかし）。"""
from __future__ import annotations

from PySide6.QtCore import QRect, QRectF, QVariantAnimation
from PySide6.QtGui import QPainter

from ..glass.painter import GlassStyle, paint_glass, qcolor, rounded_path
from .base import OverlayWindow
from .motion import duration, easing

M = 24      # 影の余白


class PreviewOverlay(OverlayWindow):
    def __init__(self) -> None:
        super().__init__()
        self.animate = True
        self.speed = 1.0
        self._geo_anim = QVariantAnimation(self)
        self._geo_anim.valueChanged.connect(self._apply_geo)
        self._target: QRect | None = None

    def _apply_geo(self, r) -> None:
        self.setGeometry(r)

    def show_rect(self, logical: QRect) -> None:
        """logical: 配置後の枠（論理 px）。"""
        if self.theme is None:
            return
        pad = self.theme["preview"]["padding"]
        inner = logical.adjusted(pad, pad, -pad, -pad)
        if inner.width() < 4 or inner.height() < 4:
            inner = logical
        geo = inner.adjusted(-M, -M, M, M)
        if self._target == geo and self.is_shown():
            return
        self._target = geo
        dur = duration(self.theme, self.animate, self.speed)
        self._geo_anim.stop()
        if self.is_shown() and dur > 0:
            self._geo_anim.setDuration(dur); self._geo_anim.setEasingCurve(easing(self.theme["motion"]["easing"]))
            self._geo_anim.setStartValue(self.geometry()); self._geo_anim.setEndValue(geo)
            self._geo_anim.start()
        else:
            self.setGeometry(geo)
            self.show()

    def hide_preview(self) -> None:
        self._geo_anim.stop()
        self._target = None
        self.hide()

    def paintEvent(self, _e) -> None:
        if self.theme is None:
            return
        pv, th = self.theme["preview"], self.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(M, M, -M, -M)
        path = rounded_path(rect, pv["corner_radius"])
        if pv["use_glass"]:
            style = GlassStyle.from_theme(th, self.style_backend)
            style = GlassStyle(**{**style.__dict__, "border_color": pv["border_color"],
                                  "border_alpha": pv["border_alpha"], "border_width": pv["border_width"],
                                  "corner_radius": pv["corner_radius"]})
            paint_glass(p, path, self.snap, self.pos(), style)
        else:
            from PySide6.QtGui import QPen
            p.setPen(QPen(qcolor(pv["border_color"], pv["border_alpha"]), pv["border_width"]))
        p.fillPath(path, qcolor(pv["fill_color"], pv["fill_alpha"]))
        if not pv["use_glass"]:
            p.drawPath(path)
        p.end()
