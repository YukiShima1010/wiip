"""ラジアルメニュー: 磨りガラスの円環、選択セクタの滑らかな移動、中央ラベル。"""
from __future__ import annotations

import math

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QFont, QPainter, QPainterPath, QPen

from ...core.direction import Direction
from ..glass.painter import GlassStyle, paint_glass, qcolor
from .base import OverlayWindow
from .motion import duration, easing
from .. import style as ui_style

MARGIN = 28
GAP_PX = 2.5


class RadialOverlay(OverlayWindow):
    def __init__(self) -> None:
        super().__init__()
        self.directions = 8
        self.animate = True
        self.speed = 1.0
        self.label = ""
        self.active: Direction | None = None
        self._angle = 0.0          # ハイライトの中心角（数学角度、度）
        self._alpha = 0.0          # ハイライトの強さ 0..1
        self._appear = 1.0         # 表示アニメ 0..1
        self._sectors: list[QPainterPath] = []
        self._geom_key = None
        self._ang_anim = QVariantAnimation(self)
        self._ang_anim.valueChanged.connect(self._set_angle)
        self._alpha_anim = QVariantAnimation(self)
        self._alpha_anim.valueChanged.connect(self._set_alpha)
        self._appear_anim = QVariantAnimation(self)
        self._appear_anim.valueChanged.connect(self._set_appear)
        self._center_global = QPoint()

    # ---- 状態 ----
    def _set_angle(self, v):
        self._angle = float(v); self.update()

    def _set_alpha(self, v):
        self._alpha = float(v); self.update()

    def _set_appear(self, v):
        self._appear = float(v); self.update()

    def _radii(self) -> tuple[int, int]:
        r = self.theme["radial"]
        return r["radius"], r["inner_radius"]

    def configure(self, directions: int, animate: bool, speed: float) -> None:
        self.directions, self.animate, self.speed = directions, animate, speed
        self._geom_key = None

    def show_at(self, center: QPoint) -> None:
        R, _ = self._radii()
        size = 2 * (R + MARGIN)
        self.resize(size, size)
        self.move(center - QPoint(size // 2, size // 2))
        self._center_global = center
        self.active, self._alpha, self._angle, self.label = None, 0.0, 0.0, ""
        self._ang_anim.stop(); self._alpha_anim.stop()
        dur = duration(self.theme, self.animate, self.speed)
        self._appear_anim.stop()
        if dur > 0:
            self._appear_anim.setDuration(int(dur * 0.8))
            self._appear_anim.setStartValue(0.0); self._appear_anim.setEndValue(1.0)
            self._appear_anim.setEasingCurve(easing(self.theme["motion"]["easing"]))
            self._appear = 0.0
            self._appear_anim.start()
        else:
            self._appear = 1.0
        self.show()
        self.raise_()

    def set_active(self, d: Direction | None, label: str = "") -> None:
        self.label = label
        if d == self.active:
            self.update()
            return
        prev, self.active = self.active, d
        dur = duration(self.theme, self.animate, self.speed)
        curve = easing(self.theme["motion"]["easing"])
        self._alpha_anim.stop()
        target = 0.0 if d is None else 1.0
        if dur <= 0:
            self._alpha = target
            if d is not None:
                self._angle = float(d.value)
            self.update(); return
        self._alpha_anim.setDuration(int(dur * 0.7)); self._alpha_anim.setEasingCurve(curve)
        self._alpha_anim.setStartValue(self._alpha); self._alpha_anim.setEndValue(target)
        self._alpha_anim.start()
        if d is not None:
            self._ang_anim.stop()
            if prev is None or self._alpha < 0.05:
                self._angle = float(d.value)
            else:
                delta = ((d.value - self._angle + 180) % 360) - 180      # 最短回転
                self._ang_anim.setDuration(dur); self._ang_anim.setEasingCurve(curve)
                self._ang_anim.setStartValue(self._angle); self._ang_anim.setEndValue(self._angle + delta)
                self._ang_anim.start()

    def set_static(self, d: Direction | None, label: str = "") -> None:
        """アニメーション無しで状態を固定する（設定画面のライブプレビュー用）。"""
        self.active, self.label = d, label
        self._alpha = 0.0 if d is None else 1.0
        self._angle = 0.0 if d is None else float(d.value)
        self._appear = 1.0
        self.update()

    def size_for_theme(self) -> int:
        R, _ = self._radii()
        return 2 * (R + MARGIN)

    # ---- 形状 ----
    def _wedge(self, c: QPointF, a1: float, a2: float, L: float) -> QPainterPath:
        path = QPainterPath(c)
        n = max(2, int((a2 - a1) / 5) + 2)
        for i in range(n + 1):
            a = math.radians(a1 + (a2 - a1) * i / n)
            path.lineTo(c.x() + L * math.cos(a), c.y() - L * math.sin(a))
        path.closeSubpath()
        return path

    def _outer(self, c: QPointF, R: float) -> QPainterPath:
        p = QPainterPath()
        if self.theme["radial"]["shape"] == "rounded_square":
            p.addRoundedRect(QRectF(c.x() - R, c.y() - R, 2 * R, 2 * R), R * 0.42, R * 0.42)
        else:
            p.addEllipse(c, R, R)
        return p

    def _sector(self, c: QPointF, R: float, r: float, mid: float, span: float) -> QPainterPath:
        gap_deg = math.degrees(GAP_PX / max(1.0, (R + r) / 2))
        a1, a2 = mid - span / 2 + gap_deg / 2, mid + span / 2 - gap_deg / 2
        s = self._outer(c, R).intersected(self._wedge(c, a1, a2, R * 2.2))
        hole = QPainterPath(); hole.addEllipse(c, r, r)
        return s.subtracted(hole)

    def _build(self) -> None:
        R, r = self._radii()
        key = (R, r, self.directions, self.theme["radial"]["shape"])
        if key == self._geom_key:
            return
        self._geom_key = key
        c = QPointF(self.width() / 2, self.height() / 2)
        span = 360 / self.directions
        self._sectors = [self._sector(c, R, r + 4, i * span, span) for i in range(self.directions)]

    # ---- 描画 ----
    def paintEvent(self, _e) -> None:
        if self.theme is None:
            return
        self._build()
        th = self.theme
        R, r = self._radii()
        c = QPointF(self.width() / 2, self.height() / 2)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setOpacity(min(1.0, self._appear * 1.15))
        s = 0.92 + 0.08 * self._appear
        p.translate(c); p.scale(s, s); p.translate(-c)
        style = GlassStyle.from_theme(th, self.style_backend)
        union = QPainterPath()
        for sec in self._sectors:
            union.addPath(sec)
        paint_glass(p, union, self.snap, self.pos(), style)
        rd = th["radial"]
        # 区画ごとのうっすらした面
        if rd["segment_alpha"] > 0:
            for i, sec in enumerate(self._sectors):
                a = rd["segment_alpha"] * (0.6 if i % 2 else 1.0)
                p.fillPath(sec, qcolor(th["glass"]["border_color"], a * 0.5))
        # ハイライト（角度を補間して滑らかに動かす）
        if self._alpha > 0.01:
            span = 360 / self.directions
            hl = self._sector(c, R, r + 4, self._angle, span)
            if rd["glow"] > 0:
                for k in range(5, 0, -1):
                    pen = QPen(qcolor(rd["active_color"], rd["glow"] * 0.07 * self._alpha), k * 5)
                    pen.setJoinStyle(Qt.RoundJoin)
                    p.setPen(pen); p.setBrush(Qt.NoBrush); p.drawPath(hl)
            p.setPen(Qt.NoPen)
            p.fillPath(hl, qcolor(rd["active_color"], rd["active_alpha"] * self._alpha))
            edge = QPen(qcolor("#FFFFFF", 0.45 * self._alpha), 1.0)
            p.setPen(edge); p.setBrush(Qt.NoBrush); p.drawPath(hl)
        # 中央円
        ir = max(10.0, r - 2)
        disc = QPainterPath(); disc.addEllipse(c, ir, ir)
        paint_glass(p, disc, self.snap, self.pos(), style, shadow=False)
        if rd["show_label"] and self.label:
            f = ui_style.ui_font(max(9, int(ir * 0.34)), QFont.DemiBold)
            p.setFont(f); p.setPen(qcolor(rd["label_color"]))
            p.drawText(QRectF(c.x() - ir * 0.9, c.y() - ir * 0.9, ir * 1.8, ir * 1.8),
                       Qt.AlignCenter | Qt.TextWordWrap, self.label)
        p.end()
