"""設定画面の見本を QPainter で描く（QSS・本物のウィジェットは使わない = style のグローバル状態に触れない）。"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen

from .. import style
from .. import style as ui_style

MOCK_W, MOCK_H = 640, 150


def _font(px: int, bold: bool = False) -> QFont:
    f = ui_style.ui_font(px)
    f.setWeight(QFont.DemiBold if bold else QFont.Normal)
    return f


def _text(p: QPainter, x: float, y: float, w: float, text: str, px: int, color: QColor, bold: bool = False) -> None:
    p.setFont(_font(px, bold)); p.setPen(color)
    p.drawText(QRectF(x, y, w, px + 8), Qt.AlignLeft | Qt.AlignVCenter | Qt.TextSingleLine, text)


def paint_settings_mock(p: QPainter, rect: QRectF, theme, toggle_pos: float, backdrop: QImage | None,
                        tint_alpha: float | None = None) -> None:
    """rect（既定 640×150）に設定画面の縮小見本を描く。色は style.colors_for(theme) と theme["ui"]。"""
    u = theme["ui"]
    c = style.colors_for(theme)
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.translate(rect.topLeft())
    k = min(rect.width() / MOCK_W, rect.height() / MOCK_H)
    p.scale(k, k)
    full = QRectF(0, 0, MOCK_W, MOCK_H)
    clip = QPainterPath(); clip.addRoundedRect(full, 10, 10)
    p.setClipPath(clip)
    # 窓の地: 背景（ぼかし済みの壁紙の代わり）+ 色かぶせ
    if backdrop is not None:
        p.drawImage(full, backdrop)
    p.fillRect(full, style.qc(u["window_tint"], u["window_tint_alpha"] if tint_alpha is None else tint_alpha))
    text, text2 = QColor(u["text"]), QColor(u["text_secondary"])
    fill = style.qc(u["control_fill"], u["control_fill_alpha"])
    fill_hi = style.qc(u["control_fill"], min(1.0, u["control_fill_alpha"] * 2.6))
    sep = style.qc(u["separator"], u["separator_alpha"])
    accent = QColor(u["accent"])
    # サイドバー
    p.fillRect(QRectF(0, 0, 138, MOCK_H), fill)
    p.fillRect(QRectF(137, 0, 1, MOCK_H), sep)
    _text(p, 14, 8, 100, "wiip", 15, text, True)
    for i, label in enumerate(("Theme", "Features", "Shortcuts")):
        r = QRectF(8, 36 + i * 36, 122, 30)
        if i == 0:
            path = QPainterPath(); path.addRoundedRect(r, 7, 7)
            p.fillPath(path, fill_hi)
        p.fillRect(QRectF(r.left() + 10, r.top() + 9, 12, 12), accent if i == 0 else text2)
        _text(p, r.left() + 32, r.top() + 4, 80, label, 12, text, i == 0)
    # カード 1: 見出し + 説明 + トグル
    x0 = 158.0
    card1 = QRectF(x0, 14, MOCK_W - x0 - 18, 54)
    path = QPainterPath(); path.addRoundedRect(card1, 9, 9)
    p.fillPath(path, fill); p.setPen(QPen(sep, 1)); p.setBrush(Qt.NoBrush); p.drawPath(path)
    _text(p, card1.left() + 14, card1.top() + 7, 300, "Radial menu", 13, text, True)
    _text(p, card1.left() + 14, card1.top() + 27, 330, "Hold the trigger and move the mouse", 11, text2)
    _toggle(p, QRectF(card1.right() - 56, card1.top() + 16, 42, 22), toggle_pos, accent, text, text2)
    # カード 2: スライダー + アクセントボタン + 区切り
    card2 = QRectF(x0, 78, MOCK_W - x0 - 18, 58)
    path = QPainterPath(); path.addRoundedRect(card2, 9, 9)
    p.fillPath(path, fill); p.setPen(QPen(sep, 1)); p.setBrush(Qt.NoBrush); p.drawPath(path)
    _text(p, card2.left() + 14, card2.top() + 6, 200, "Blur radius", 12, text)
    gy = card2.top() + 38
    p.setPen(Qt.NoPen)
    p.setBrush(style.qc(u["separator"], min(1.0, u["separator_alpha"] * 2.2)))
    p.drawRoundedRect(QRectF(card2.left() + 14, gy - 2, 200, 4), 2, 2)
    p.setBrush(accent); p.drawRoundedRect(QRectF(card2.left() + 14, gy - 2, 120, 4), 2, 2)
    p.setBrush(QColor("#FFFFFF")); p.setPen(QPen(QColor(0, 0, 0, 64), 1))
    p.drawEllipse(QRectF(card2.left() + 126, gy - 8, 16, 16))
    btn = QRectF(card2.right() - 96, card2.top() + 14, 82, 28)
    path = QPainterPath(); path.addRoundedRect(btn, 6, 6)
    p.fillPath(path, accent)
    p.setFont(_font(12, True)); p.setPen(QColor(c["on_accent"]))
    p.drawText(btn, Qt.AlignCenter, "Apply")
    p.restore()


def _toggle(p: QPainter, r: QRectF, t: float, accent: QColor, text: QColor, text2: QColor) -> None:
    t = max(0.0, min(1.0, t))
    off = QColor(text2); off.setAlphaF(0.35)
    mixed = QColor(round(off.red() + (accent.red() - off.red()) * t), round(off.green() + (accent.green() - off.green()) * t),
                   round(off.blue() + (accent.blue() - off.blue()) * t), round(off.alpha() + (255 - off.alpha()) * t))
    path = QPainterPath(); path.addRoundedRect(r, r.height() / 2, r.height() / 2)
    p.fillPath(path, mixed)
    d = r.height() - 6
    x = r.left() + 3 + (r.width() - d - 6) * t
    p.setPen(Qt.NoPen); p.setBrush(QColor("#FFFFFF") if t > 0.5 else text)
    p.drawEllipse(QRectF(x, r.top() + 3, d, d))
