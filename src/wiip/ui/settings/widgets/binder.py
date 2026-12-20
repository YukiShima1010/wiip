"""設定値（config のドット区切りパス）と部品を双方向に結びつける。値域はスキーマが唯一の定義。"""
from __future__ import annotations

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QComboBox

from ....config.defaults import CONFIG_SCHEMA
from ....config.schema import Field
from .basics import ToggleSwitch, ValueSlider


def field_for(path: str) -> Field:
    node = CONFIG_SCHEMA
    for part in path.split("."):
        node = node[part]
    assert isinstance(node, Field), path
    return node


class Binder(QObject):
    """部品の生成と、config 変更時の表示更新を受け持つ。ページ（親）と一緒に破棄される。"""

    def __init__(self, config, parent: QObject) -> None:
        super().__init__(parent)
        self.config = config
        self._refreshers: dict[str, list] = {}
        config.changed.connect(self._on_changed)

    def _on_changed(self, path: str) -> None:
        if path == "":
            for fs in self._refreshers.values():
                for f in fs:
                    f()
            return
        for p, fs in self._refreshers.items():
            if p == path or p.startswith(path + ".") or path.startswith(p + "."):
                for f in fs:
                    f()

    def _reg(self, path: str, fn) -> None:
        self._refreshers.setdefault(path, []).append(fn)
        fn()

    def toggle(self, path: str) -> ToggleSwitch:
        t = ToggleSwitch()

        def refresh():
            t.blockSignals(True); t.setChecked(bool(self.config.get(path))); t.blockSignals(False)
        t.toggled.connect(lambda v: self.config.set(path, bool(v)))
        self._reg(path, refresh)
        return t

    def slider(self, path: str, step: float | None = None, decimals: int | None = None, suffix: str = "",
               lo: float | None = None, hi: float | None = None) -> ValueSlider:
        f = field_for(path)
        is_float = f.type == "float"
        step = step if step is not None else (0.05 if is_float else 1)
        decimals = decimals if decimals is not None else (2 if is_float else 0)
        s = ValueSlider(lo if lo is not None else f.min, hi if hi is not None else f.max, step, decimals, suffix)

        def refresh():
            s.setValue(self.config.get(path))
        s.valueChanged.connect(lambda v: self.config.set(path, v))
        self._reg(path, refresh)
        return s

    def combo(self, path: str, choices: list[tuple[object, str]]) -> QComboBox:
        c = QComboBox()
        for value, label in choices:
            c.addItem(label, value)

        def refresh():
            i = c.findData(self.config.get(path))
            c.blockSignals(True); c.setCurrentIndex(max(0, i)); c.blockSignals(False)
        c.currentIndexChanged.connect(lambda i: self.config.set(path, c.itemData(i)))
        self._reg(path, refresh)
        return c

    def on_change(self, path: str, fn) -> None:
        """任意の再描画関数を path の変更に結びつける（初回も呼ぶ）。"""
        self._reg(path, fn)
