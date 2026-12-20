"""アクション選択コンボ、スロット割当グリッド、文字列リスト編集。"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (QComboBox, QGridLayout, QHBoxLayout, QLineEdit, QListWidget, QMenu, QPushButton,
                               QToolButton, QVBoxLayout, QWidget)

from ....i18n.labels import action_label
from .basics import PlainLabel

GROUP_ORDER = ["general", "halves", "quarters", "thirds", "fourths", "screens", "window_ops", "focus", "stash",
               "cycle", "custom"]


class ActionPicker(QComboBox):
    """アクション 1 つ（または「なし」）を選ぶ。グループ見出し付き。valueChanged(str|None)。"""
    valueChanged = Signal(object)

    def __init__(self, app, allow_none: bool = True, exclude_groups: tuple[str, ...] = (),
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.app = app
        self.setMinimumWidth(150)
        self.setMaxVisibleItems(18)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(14)
        self._model = QStandardItemModel(self)
        self.setModel(self._model)
        t = app.i18n.t
        if allow_none:
            self._add(t("common.none"), None)
        acts = app.engine.registry.all()
        for g in (g for g in GROUP_ORDER if g not in exclude_groups):
            members = [a for a in acts if a.group == g]
            if not members:
                continue
            head = QStandardItem(t("group." + g))
            f = head.font(); f.setBold(True); head.setFont(f)
            head.setFlags(Qt.NoItemFlags)
            head.setData(None, Qt.UserRole)
            self._model.appendRow(head)
            for a in members:
                self._add(action_label(app.i18n, app.config, a.id), a.id)
        self.currentIndexChanged.connect(lambda i: self.valueChanged.emit(self.itemData(i, Qt.UserRole)))

    def _add(self, text: str, value) -> None:
        it = QStandardItem(text)
        it.setData(value, Qt.UserRole)
        self._model.appendRow(it)

    def set_value(self, value: str | None) -> None:
        i = self.findData(value, Qt.UserRole)
        if i < 0 and value:
            self._add(value, value)
            i = self.count() - 1
        self.blockSignals(True)
        self.setCurrentIndex(max(0, i))
        self.blockSignals(False)


class SlotGrid(QWidget):
    """ラジアルの方向割当を 3×3 の配置図で編集する（ドラッグスナップのゾーンも同じ形）。"""

    def __init__(self, app, base_path: str, center_path: str | None, labels: dict[str, str],
                 center_label: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.app, self.base, self.center_path = app, base_path, center_path
        lay = QGridLayout(self)
        lay.setContentsMargins(0, 4, 0, 4); lay.setHorizontalSpacing(10); lay.setVerticalSpacing(8)
        pos = {"top_left": (0, 0), "top": (0, 1), "top_right": (0, 2), "left": (1, 0), "right": (1, 2),
               "bottom_left": (2, 0), "bottom": (2, 1), "bottom_right": (2, 2)}
        self.pickers: dict[str, ActionPicker] = {}
        for key, (r, c) in pos.items():
            cell = QVBoxLayout(); cell.setSpacing(2)
            cell.addWidget(PlainLabel(labels.get(key, key), "muted"))
            p = ActionPicker(app)
            p.valueChanged.connect(lambda v, k=key: app.config.set(f"{base_path}.{k}", v))
            self.pickers[key] = p
            cell.addWidget(p)
            lay.addLayout(cell, r, c)
        self.center: ActionPicker | None = None
        if center_path:
            cell = QVBoxLayout(); cell.setSpacing(2)
            cell.addWidget(PlainLabel(center_label, "muted"))
            self.center = ActionPicker(app)
            self.center.valueChanged.connect(lambda v: app.config.set(center_path, v))
            cell.addWidget(self.center)
            lay.addLayout(cell, 1, 1)
        for c in range(3):
            lay.setColumnStretch(c, 1)
        app.config.changed.connect(self.refresh)
        self.refresh()

    def refresh(self, *_a) -> None:
        slots = self.app.config.get(self.base)
        for k, p in self.pickers.items():
            p.set_value(slots.get(k))
        if self.center is not None:
            self.center.set_value(self.app.config.get(self.center_path))


class StringListEditor(QWidget):
    """文字列のリスト（除外アプリ等）を追加・削除で編集し、config のパスへ保存する。"""

    def __init__(self, app, path: str, placeholder: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.app, self.path = app, path
        t = app.i18n.t
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 4); lay.setSpacing(6)
        self.list = QListWidget()
        self.list.setFixedHeight(104)
        lay.addWidget(self.list)
        row = QHBoxLayout(); row.setSpacing(6)
        self.edit = QLineEdit(); self.edit.setPlaceholderText(placeholder)
        add = QPushButton(t("common.add")); rm = QPushButton(t("common.remove"))
        self.running = QToolButton(); self.running.setText(t("excluded.pick_running"))
        self.running.setPopupMode(QToolButton.InstantPopup)
        self.menu = QMenu(self.running)
        self.menu.aboutToShow.connect(self._fill_menu)
        self.running.setMenu(self.menu)
        row.addWidget(self.edit, 1); row.addWidget(add); row.addWidget(rm); row.addWidget(self.running)
        lay.addLayout(row)
        add.clicked.connect(lambda: self._add(self.edit.text()))
        self.edit.returnPressed.connect(lambda: self._add(self.edit.text()))
        rm.clicked.connect(self._remove)
        app.config.changed.connect(self.refresh)
        self.refresh()

    def refresh(self, *_a) -> None:
        self.list.clear()
        self.list.addItems(self.app.config.get(self.path))

    def _add(self, name: str) -> None:
        name = name.strip()
        if not name:
            return
        cur = self.app.config.get(self.path)
        if name.lower() not in (c.lower() for c in cur):
            self.app.config.set(self.path, cur + [name])
        self.edit.clear()

    def _remove(self) -> None:
        sel = {i.text() for i in self.list.selectedItems()}
        if sel:
            self.app.config.set(self.path, [c for c in self.app.config.get(self.path) if c not in sel])

    def _fill_menu(self) -> None:
        from ....platform import windows
        self.menu.clear()
        seen: set[str] = set()
        for h in windows.list_app_windows():
            exe = windows.exe_name(h)
            if exe and exe.lower() not in seen:
                seen.add(exe.lower())
                a = self.menu.addAction(f"{exe}  —  {windows.title(h)[:40]}")
                a.triggered.connect(lambda _c=False, e=exe: self._add(e))
        if not seen:
            self.menu.addAction("—").setEnabled(False)
