"""設定画面の基本部品: ラベル・チップ・トグル・スライダー・色選択。"""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QRectF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QAbstractButton, QColorDialog, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSlider,
                               QWidget)

from ... import style


def icon_font(px: int = 16) -> QFont:
    f = QFont(style.ICON_FONT)
    f.setFamilies([style.ICON_FONT, style.ICON_FONT_FALLBACK])
    f.setPixelSize(px)
    return f


class PlainLabel(QLabel):
    """ユーザー追加の言語ファイルの文字列を解釈させない（リッチテキスト禁止）ラベル。"""

    def __init__(self, text: str = "", role: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setTextFormat(Qt.PlainText)
        self.setTextInteractionFlags(Qt.NoTextInteraction)
        if role:
            self.setProperty("role", role)
        if role in ("muted", "warn"):
            self.setWordWrap(True)


class Chip(QLabel):
    """割り当てキーの表示。warn=True で警告色。"""

    def __init__(self, text: str, warn: bool = False, accent: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setTextFormat(Qt.PlainText)
        c = style.colors()
        border = c["warn"] if warn else c["sep_strong"]
        bg = style.rgba(c["accent"], 0.25) if accent else c["fill_hover"]
        self.setStyleSheet(f"QLabel {{ background: {bg}; border: 1px solid {border}; border-radius: 5px;"
                           f" padding: 1px 8px; font-size: 12px; }}")


class ToggleSwitch(QAbstractButton):
    """つまみが滑るスイッチ。toggled(bool) を使う。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(42, 22)
        self._pos = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(120)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._set_pos)
        self.toggled.connect(self._on_toggled)

    def sizeHint(self) -> QSize:
        return QSize(42, 22)

    def _set_pos(self, v) -> None:
        self._pos = float(v)
        self.update()

    def _on_toggled(self, on: bool) -> None:
        self._anim.stop()
        if not self.isVisible():
            self._pos = 1.0 if on else 0.0
            self.update()
            return
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def setChecked(self, on: bool) -> None:      # noqa: N802
        super().setChecked(on)
        self._pos = 1.0 if on else 0.0
        self.update()

    def paintEvent(self, _e) -> None:
        c = style.colors()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        t = self._pos
        off = QColor(c["text2"]); off.setAlphaF(0.35)
        on = QColor(c["accent"])
        mixed = QColor(round(off.red() + (on.red() - off.red()) * t), round(off.green() + (on.green() - off.green()) * t),
                       round(off.blue() + (on.blue() - off.blue()) * t),
                       round(off.alpha() + (255 - off.alpha()) * t))
        if not self.isEnabled():
            mixed.setAlphaF(mixed.alphaF() * 0.45)
        path = QPainterPath(); path.addRoundedRect(r, r.height() / 2, r.height() / 2)
        p.fillPath(path, mixed)
        if t < 0.5:
            p.setPen(QPen(style.qc(c["text2"], 0.6), 1)); p.drawPath(path)
        d = r.height() - 6
        x = r.left() + 3 + (r.width() - d - 6) * t
        knob = QColor("#FFFFFF") if t > 0.5 else QColor(c["text"])
        if not self.isEnabled():
            knob.setAlphaF(0.6)
        p.setPen(Qt.NoPen); p.setBrush(knob)
        p.drawEllipse(QRectF(x, r.top() + 3, d, d))


class ValueSlider(QWidget):
    """スライダー + 値ラベル。整数/小数・単位つき。valueChanged(float|int)。"""
    valueChanged = Signal(object)

    def __init__(self, lo: float, hi: float, step: float = 1, decimals: int = 0, suffix: str = "",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.lo, self.hi, self.step, self.decimals, self.suffix = lo, hi, step, decimals, suffix
        self._n = max(1, round((hi - lo) / step))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, self._n)
        self.slider.setMinimumWidth(160)
        self.label = PlainLabel("", "muted")
        self.label.setWordWrap(False)
        self.label.setMinimumWidth(56)
        self.label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(10)
        lay.addWidget(self.slider, 1); lay.addWidget(self.label)
        self.slider.valueChanged.connect(self._moved)
        self.slider.setFixedHeight(22)

    def _val(self, i: int):
        v = self.lo + i * self.step
        return round(v, self.decimals) if self.decimals else int(round(v))

    def _text(self, v) -> str:
        return (f"{v:.{self.decimals}f}" if self.decimals else str(v)) + self.suffix

    def _moved(self, i: int) -> None:
        v = self._val(i)
        self.label.setText(self._text(v))
        self.valueChanged.emit(v)

    def value(self):
        return self._val(self.slider.value())

    def setValue(self, v) -> None:      # noqa: N802  シグナルは出さない
        i = max(0, min(self._n, round((float(v) - self.lo) / self.step)))
        self.slider.blockSignals(True)
        self.slider.setValue(i)
        self.slider.blockSignals(False)
        self.label.setText(self._text(self._val(i)))


class ColorButton(QPushButton):
    """色の見本ボタン。クリックで QColorDialog。colorChanged(#RRGGBB[AA])。"""
    colorChanged = Signal(str)

    def __init__(self, hex_: str = "#FFFFFF", alpha: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._hex, self._alpha = hex_, alpha
        self.setFixedSize(64, 26)
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(self._pick)

    def color(self) -> str:
        return self._hex

    def set_color(self, hex_: str) -> None:
        self._hex = hex_
        self.update()

    def _pick(self) -> None:
        init = QColor(self._hex)
        opts = QColorDialog.ShowAlphaChannel if self._alpha else QColorDialog.ColorDialogOption(0)
        c = QColorDialog.getColor(init, self.window(), "", opts)
        if c.isValid():
            self._hex = c.name(QColor.HexArgb if self._alpha and c.alpha() < 255 else QColor.HexRgb).upper()
            self.update()
            self.colorChanged.emit(self._hex)

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        path = QPainterPath(); path.addRoundedRect(r, 6, 6)
        p.setClipPath(path)
        sq = 6        # 市松模様（透明度が分かるように）
        for y in range(0, int(r.height()) + sq, sq):
            for x in range(0, int(r.width()) + sq, sq):
                p.fillRect(QRectF(r.left() + x, r.top() + y, sq, sq),
                           QColor("#BBBBBB") if (x // sq + y // sq) % 2 else QColor("#FFFFFF"))
        p.fillPath(path, QColor(self._hex))
        p.setClipping(False)
        p.setPen(QPen(style.qc(style.colors()["text"], 0.35), 1)); p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        if not self.isEnabled():
            p.fillPath(path, QColor(0, 0, 0, 90))


def hline() -> QWidget:
    from PySide6.QtWidgets import QFrame
    f = QFrame()
    f.setObjectName("card_sep")
    f.setFixedHeight(1)
    return f


def expand(w: QWidget) -> QWidget:
    w.setSizePolicy(QSizePolicy.Expanding, w.sizePolicy().verticalPolicy())
    return w
