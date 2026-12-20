"""テーマの値を編集する部品（スキーマの型から作る）。テーマ編集ウィンドウが使う。"""
from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QComboBox, QWidget

from ....config.schema import Field
from .basics import ColorButton, ToggleSwitch, ValueSlider


def make_control(f: Field, cur, put: Callable[[object], None], slider_min_width: int = 160) -> QWidget:
    """f の型に合う部品を作る。値が変わるたびに put(新しい値) を呼ぶ。"""
    if f.type in ("float", "int"):
        span = f.max - f.min
        step = 1 if f.type == "int" else (0.01 if span <= 3 else 0.5)
        s = ValueSlider(f.min, f.max, step, 0 if f.type == "int" else (2 if step < 0.1 else 1))
        s.slider.setMinimumWidth(slider_min_width)
        s.setValue(cur)
        s.valueChanged.connect(put)
        return s
    if f.type == "color":
        b = ColorButton(cur)
        b.colorChanged.connect(put)
        return b
    if f.type == "bool":
        tg = ToggleSwitch()
        tg.setChecked(bool(cur))
        tg.toggled.connect(lambda v: put(bool(v)))
        return tg
    c = QComboBox()
    for ch in f.choices:
        c.addItem(str(ch), ch)
    c.setCurrentIndex(max(0, c.findData(cur)))
    c.currentIndexChanged.connect(lambda i: put(c.itemData(i)))
    return c
