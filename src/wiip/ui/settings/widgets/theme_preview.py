"""テーマのライブプレビュー: 本物のラジアル/プレビュー枠のウィジェットを、合成した壁紙の上に描いて縮小表示する。"""
from __future__ import annotations

import copy

import shiboken6

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient)
from PySide6.QtWidgets import QSizePolicy, QWidget

from ....core.direction import Direction
from ....theme.model import Theme, clean_theme
from ...glass.snapshot import GlassSnapshot
from ...overlay.preview import M as PREVIEW_M
from ...overlay.preview import PreviewOverlay
from ...overlay.radial import RadialOverlay

SCENE_W, SCENE_H = 760, 360


def paint_backdrop(p: QPainter, w: int, h: int) -> None:
    """壁紙の地（グラデーション + 色の塊）。ぼかしの効きが分かるよう、細部と彩度を持たせる。"""
    g = QLinearGradient(0, 0, w, h)
    g.setColorAt(0.0, QColor("#2B5876")); g.setColorAt(0.5, QColor("#8E54E9")); g.setColorAt(1.0, QColor("#F2994A"))
    p.fillRect(0, 0, w, h, g)
    sx, sy = w / 760, h / 360
    for cx, cy, r, col in ((120, 90, 150, "#43E8D8"), (640, 70, 130, "#FF5E9C"), (420, 330, 190, "#3D5AFE"),
                           (40, 320, 110, "#FFD166")):
        rg = QRadialGradient(cx * sx, cy * sy, r * max(sx, sy))
        c = QColor(col); c.setAlpha(190)
        rg.setColorAt(0, c); c.setAlpha(0); rg.setColorAt(1, c)
        p.fillRect(0, 0, w, h, rg)


def paint_fake_window(p: QPainter, r: QRectF, body: str) -> None:
    """窓に見える矩形（コントラストの高いエッジ + タイトルバー + 本文の行）。"""
    path = QPainterPath(); path.addRoundedRect(r, 10, 10)
    p.fillPath(path, QColor(body))
    p.fillRect(QRectF(r.left(), r.top(), r.width(), 22), QColor(0, 0, 0, 38))
    for i in range(max(1, int((r.height() - 50) // 22))):
        p.fillRect(QRectF(r.left() + 16, r.top() + 40 + i * 22, r.width() * (0.8 - 0.1 * (i % 3)), 8),
                   QColor(120, 130, 150, 120))


def make_wallpaper(w: int = SCENE_W, h: int = SCENE_H) -> QImage:
    """色の違う塊と窓風の矩形を重ねた合成壁紙。"""
    img = QImage(w, h, QImage.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    paint_backdrop(p, w, h)
    for r, col in ((QRectF(34, 36, 300, 150), "#F4F6FA"), (QRectF(90, 120, 320, 190), "#202531")):
        paint_fake_window(p, r, col)
    p.end()
    return img


_WALL: QImage | None = None


def wallpaper() -> QImage:
    global _WALL
    if _WALL is None:
        _WALL = make_wallpaper()
    return _WALL


def render_widget(widget: QWidget, dpr: float) -> QPixmap:
    """未表示のウィジェットを、自分専用の透明な QPixmap へ描く（Clear 合成モードが壁紙を消さないように）。"""
    pm = QPixmap(int(widget.width() * dpr), int(widget.height() * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    widget.render(pm)
    return pm


class ThemePreview(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(260)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.snap = GlassSnapshot()
        self.snap.set_source(wallpaper(), QRect(0, 0, SCENE_W, SCENE_H), 1.0)
        self.radial, self.preview = RadialOverlay(), PreviewOverlay()
        self.destroyed.connect(lambda *_a, ov=(self.radial, self.preview): [o.deleteLater() for o in ov if shiboken6.isValid(o)])   # 最上位窓なので自分で片付ける
        self._scene: QPixmap | None = None
        self._theme: Theme | None = None
        self._label = ""

    def set_label(self, text: str) -> None:
        self._label = text
        self._scene = None
        self.update()

    def set_theme(self, theme: Theme | dict) -> None:
        data = theme.data if isinstance(theme, Theme) else theme
        data, _ = clean_theme(copy.deepcopy(data))
        self._theme = Theme(data)
        g = data["glass"]
        self.snap.update_blur(g["blur_radius"], g["saturation"])
        self._scene = None
        self.update()

    def _build_scene(self, dpr: float) -> QPixmap:
        th = self._theme
        scene = QPixmap(int(SCENE_W * dpr), int(SCENE_H * dpr))
        scene.setDevicePixelRatio(dpr)
        p = QPainter(scene)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.drawImage(QRect(0, 0, SCENE_W, SCENE_H), wallpaper())
        if th is not None:
            for o in (self.radial, self.preview):
                o.set_theme(th); o.set_snapshot(self.snap); o.style_backend = "snapshot"
            # 配置後の枠（右半分）
            frame = QRect(392, 28, 340, 304)
            pad = th["preview"]["padding"]
            inner = frame.adjusted(pad, pad, -pad, -pad)
            geo = inner.adjusted(-PREVIEW_M, -PREVIEW_M, PREVIEW_M, PREVIEW_M)
            self.preview.setGeometry(geo)
            p.drawPixmap(geo.topLeft(), render_widget(self.preview, dpr))
            # ラジアル（右方向を選択中）
            size = self.radial.size_for_theme()
            center = QPoint(210, 190)
            self.radial.configure(8, False, 1.0)
            self.radial.resize(size, size)
            self.radial.move(center - QPoint(size // 2, size // 2))
            self.radial.set_static(Direction.RIGHT, self._label)
            p.drawPixmap(self.radial.pos(), render_widget(self.radial, dpr))
        p.end()
        return scene

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        k = min(self.width() / SCENE_W, self.height() / SCENE_H)
        w, h = SCENE_W * k, SCENE_H * k
        target = QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)
        if self._theme is not None:
            dpr = self.devicePixelRatioF()
            if self._scene is None or abs(self._scene.devicePixelRatio() - dpr) > 1e-3:
                self._scene = self._build_scene(dpr)
            clip = QPainterPath(); clip.addRoundedRect(target, 12, 12)
            p.setClipPath(clip)
            p.drawPixmap(target, self._scene, QRectF(self._scene.rect()))
            p.setClipping(False)
            p.setPen(QPen(QColor(255, 255, 255, 40), 1)); p.setBrush(Qt.NoBrush)
            p.drawPath(clip)


def thumbnail(theme: Theme, w: int = 132, h: int = 76) -> QPixmap:
    """テーマカード用の小さな見本（壁紙 + ガラスの帯 + 選択色の点）。"""
    pm = QPixmap(w, h)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    clip = QPainterPath(); clip.addRoundedRect(QRectF(0, 0, w, h), 8, 8)
    p.setClipPath(clip)
    small = wallpaper().scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    p.drawImage(0, 0, small)
    g = theme["glass"]
    box = QRectF(w * 0.18, h * 0.24, w * 0.64, h * 0.52)
    blurred = wallpaper().scaled(8, 5, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    bp = QPainterPath(); bp.addRoundedRect(box, 9, 9)
    p.save(); p.setClipPath(bp)
    p.drawImage(QRectF(0, 0, w, h), blurred)
    tint = QColor(g["tint"]); tint.setAlphaF(min(1.0, g["tint_alpha"] + 0.05))
    p.fillPath(bp, tint)
    p.restore()
    bc = QColor(g["border_color"]); bc.setAlphaF(min(1.0, g["border_alpha"] + 0.1))
    p.setPen(QPen(bc, 1)); p.setBrush(Qt.NoBrush); p.drawPath(bp)
    ac = QColor(theme["radial"]["active_color"])
    p.setPen(Qt.NoPen); p.setBrush(ac)
    p.drawEllipse(QPointF(box.center().x() + box.width() * 0.22, box.center().y()), 5, 5)
    tc = QColor(theme["ui"]["text"]); tc.setAlpha(190)
    p.setBrush(tc)
    p.drawRoundedRect(QRectF(box.left() + 10, box.center().y() - 2.5, box.width() * 0.34, 5), 2.5, 2.5)
    p.end()
    return pm
