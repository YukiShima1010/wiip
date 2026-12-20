"""サイクル（連続して押すと順に切り替わる配置の並び）の編集部品。"""
from __future__ import annotations

import copy

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLineEdit, QPushButton, QVBoxLayout, QWidget

from ....i18n.labels import cycle_name
from .basics import PlainLabel
from .pickers import ActionPicker

PATH = "features.cycle.cycles"


class CycleEditor(QWidget):
    def __init__(self, app, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.app = app
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 4, 0, 4); self.lay.setSpacing(10)
        self._pending = False
        app.config.changed.connect(self._on_changed)
        self.rebuild()

    def _on_changed(self, path: str) -> None:
        if path in ("", PATH) or path.startswith(PATH + "."):
            if not self._pending:               # 操作中のウィジェットから呼ばれても安全なよう次のターンで作り直す
                self._pending = True
                QTimer.singleShot(0, self.rebuild)

    def rebuild(self) -> None:
        self._pending = False
        while self.lay.count():
            it = self.lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        t = self.app.i18n.t
        cycles = self.app.config.get(PATH)
        for ci, c in enumerate(cycles):
            self.lay.addWidget(self._cycle_box(ci, c))
        add = QPushButton(t("cycle.add"))
        add.clicked.connect(self._add_cycle)
        self.lay.addWidget(add)

    def _save(self, cycles: list[dict]) -> None:
        self.app.config.set(PATH, cycles)

    def _cycle_box(self, ci: int, c: dict) -> QWidget:
        t = self.app.i18n.t
        box = QFrame(); box.setObjectName("card_sep_box")
        box.setStyleSheet("QFrame#card_sep_box { border: 1px solid rgba(128,128,128,0.25); border-radius: 8px; }")
        v = QVBoxLayout(box); v.setContentsMargins(10, 8, 10, 8); v.setSpacing(6)
        head = QHBoxLayout()
        name = QLineEdit(cycle_name(self.app.i18n, c))
        name.setPlaceholderText(t("cycle.name"))
        name.editingFinished.connect(lambda n=name, i=ci: self._rename(i, n.text()))
        rm = QPushButton(t("cycle.delete")); rm.setProperty("role", "danger")
        rm.clicked.connect(lambda _=False, i=ci: self._delete(i))
        head.addWidget(PlainLabel(f"cycle:{c['id']}", "muted")); head.addWidget(name, 1); head.addWidget(rm)
        v.addLayout(head)
        for ii, item in enumerate(c["items"]):
            row = QHBoxLayout(); row.setSpacing(6)
            pk = ActionPicker(self.app, allow_none=False, exclude_groups=("cycle",))
            pk.set_value(item)
            pk.valueChanged.connect(lambda val, i=ci, j=ii: self._set_item(i, j, val))
            up, down, x = QPushButton("↑"), QPushButton("↓"), QPushButton("×")
            for b in (up, down, x):
                b.setFixedWidth(34)
            up.setEnabled(ii > 0); down.setEnabled(ii < len(c["items"]) - 1)
            up.clicked.connect(lambda _=False, i=ci, j=ii: self._move(i, j, -1))
            down.clicked.connect(lambda _=False, i=ci, j=ii: self._move(i, j, 1))
            x.clicked.connect(lambda _=False, i=ci, j=ii: self._remove_item(i, j))
            row.addWidget(PlainLabel(f"{ii + 1}.", "muted")); row.addWidget(pk, 1)
            row.addWidget(up); row.addWidget(down); row.addWidget(x)
            v.addLayout(row)
        add = QPushButton(t("cycle.add_item"))
        add.clicked.connect(lambda _=False, i=ci: self._add_item(i))
        v.addWidget(add)
        return box

    # ---- 編集操作（毎回 config から取り直して書き戻す）----
    def _cur(self) -> list[dict]:
        return copy.deepcopy(self.app.config.get(PATH))

    def _rename(self, i: int, text: str) -> None:
        cs = self._cur()
        if i >= len(cs) or not text.strip():
            return
        if text.strip() == cycle_name(self.app.i18n, cs[i]):
            return              # 変えていない（フォーカスが外れただけ）なら保存しない
        n = cs[i]["name"]
        n = dict(n) if isinstance(n, dict) else {"en": n, "ja": n}
        n[self.app.i18n.code] = text.strip()[:64]
        cs[i]["name"] = n
        self._save(cs)

    def _delete(self, i: int) -> None:
        cs = self._cur()
        if i < len(cs):
            gone = f"cycle:{cs[i]['id']}"
            del cs[i]
            self._save(cs)
            self._purge_references(gone)

    def _purge_references(self, action_id: str) -> None:
        """消したサイクルをラジアルのスロット・ドラッグゾーン・ショートカットから外す。"""
        cfg = self.app.config
        for base in ("features.radial_menu.slots", "features.drag_snap.zones"):
            for k, v in cfg.get(base).items():
                if v == action_id:
                    cfg.set(f"{base}.{k}", None)
        if cfg.get("features.radial_menu.center_action") == action_id:
            cfg.set("features.radial_menu.center_action", None)
        b = [x for x in cfg.get("features.keybinds.bindings") if x["action"] != action_id]
        if len(b) != len(cfg.get("features.keybinds.bindings")):
            cfg.set("features.keybinds.bindings", b)

    def _set_item(self, i: int, j: int, val) -> None:
        cs = self._cur()
        if i < len(cs) and j < len(cs[i]["items"]) and val:
            cs[i]["items"][j] = val
            self._save(cs)

    def _move(self, i: int, j: int, d: int) -> None:
        cs = self._cur()
        its = cs[i]["items"]
        if 0 <= j + d < len(its):
            its[j], its[j + d] = its[j + d], its[j]
            self._save(cs)

    def _remove_item(self, i: int, j: int) -> None:
        cs = self._cur()
        if len(cs[i]["items"]) > 1:        # 空のサイクルは無効になるので最後の 1 つは残す
            del cs[i]["items"][j]
            self._save(cs)

    def _add_item(self, i: int) -> None:
        cs = self._cur()
        cs[i]["items"].append("left_half")
        self._save(cs)

    def _add_cycle(self) -> None:
        cs = self._cur()
        ids = {c["id"] for c in cs}
        n = 1
        while f"cycle-{n}" in ids:
            n += 1
        cs.append({"id": f"cycle-{n}", "name": {"ja": f"サイクル {n}", "en": f"Cycle {n}"},
                   "items": ["left_half", "right_half"]})
        self._save(cs)
