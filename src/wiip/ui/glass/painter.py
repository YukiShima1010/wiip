"""ガラス面の描画。ラジアル・プレビュー・トースト・設定画面で共通のデザイン言語。"""
from __future__ import annotations

import random
from dataclasses import dataclass

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap)

from .snapshot import GlassSnapshot


def qcolor(hex_: str, alpha: float | None = None) -> QColor:
    c = QColor(hex_)
    if alpha is not None:
        c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c


@dataclass(frozen=True)
class GlassStyle:
    blur_radius: float = 28
    tint: str = "#1E1E22"
    tint_alpha: float = 0.42
    saturation: float = 1.4
    noise: float = 0.04
    border_color: str = "#FFFFFF"
    border_alpha: float = 0.28
    border_width: float = 1.0
    shadow: float = 0.35
    shadow_radius: float = 24
    corner_radius: float = 14
    backend: str = "snapshot"       # snapshot | tint

    @classmethod
    def from_theme(cls, theme, backend: str = "snapshot") -> "GlassStyle":
        g = dict(theme["glass"])
        if backend == "tint":
            g["tint_alpha"] = max(g["tint_alpha"], 0.85)
        return cls(**g, backend=backend)


_noise_tile: QPixmap | None = None


def noise_tile() -> QPixmap:
    global _noise_tile
    if _noise_tile is None:
        rnd = random.Random(1234)
        img = QImage(128, 128, QImage.Format_ARGB32)
        for y in range(128):
            for x in range(128):
                v = rnd.randint(0, 255)
                img.setPixel(x, y, (255 << 24) | (v << 16) | (v << 8) | v)
        _noise_tile = QPixmap.fromImage(img)
    return _noise_tile


def paint_shadow(p: QPainter, path: QPainterPath, style: GlassStyle) -> None:
    """パスの外側に柔らかい影（太さの違う線を重ねて近似）。"""
    if style.shadow <= 0 or style.shadow_radius <= 0:
        return
    steps = 10
    p.save()
    p.setBrush(Qt.NoBrush)
    for i in range(steps, 0, -1):
        t = i / steps
        a = style.shadow * 0.9 * (1 - t) ** 2.2 / 2.2
        pen = QPen(QColor(0, 0, 0, int(255 * min(1.0, a))), 2 * style.shadow_radius * t * 0.5)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.drawPath(path.translated(0, style.shadow_radius * 0.18))
    p.restore()


def paint_glass(p: QPainter, path: QPainterPath, snap: GlassSnapshot | None, widget_global: QPoint,
                style: GlassStyle, shadow: bool = True) -> None:
    """path（ウィジェット座標）を磨りガラスで塗る。widget_global はウィジェット左上の論理グローバル座標。"""
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    if shadow:
        # 影はクリップの外に描きたいが、塗り面の下に隠れるのでパス内側は後で上書きされる
        paint_shadow(p, path, style)
        # パス内部の影を消す（透過ウィンドウなので Clear で抜く）
        p.setCompositionMode(QPainter.CompositionMode_Clear)
        p.fillPath(path, Qt.black)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    p.setClipPath(path)
    if style.backend == "snapshot" and snap is not None and snap.valid():
        top_left = snap.logical.topLeft() - widget_global
        p.drawPixmap(QRectF(top_left.x(), top_left.y(), snap.logical.width(), snap.logical.height()),
                     snap.pixmap, QRectF(snap.pixmap.rect()))
    p.fillPath(path, qcolor(style.tint, style.tint_alpha))
    if style.noise > 0:
        p.setOpacity(style.noise)
        p.drawTiledPixmap(path.boundingRect().toAlignedRect(), noise_tile())
        p.setOpacity(1.0)
    p.setClipping(False)
    if style.border_width > 0 and style.border_alpha > 0:
        br = path.boundingRect()
        g = QLinearGradient(br.topLeft(), br.bottomLeft())
        g.setColorAt(0.0, qcolor(style.border_color, style.border_alpha))
        g.setColorAt(1.0, qcolor(style.border_color, style.border_alpha * 0.35))
        pen = QPen(QBrush(g), style.border_width)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
    p.restore()


def rounded_path(rect: QRectF, radius: float) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    return path
