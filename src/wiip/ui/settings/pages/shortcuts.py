"""ショートカットページ: トリガー、アクションごとの割当、競合・OS 予約の警告、カスタム配置。"""
from __future__ import annotations

import re

import shiboken6

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLineEdit,
                               QMessageBox, QPushButton, QToolButton, QVBoxLayout, QWidget)

from ....config.defaults import DEFAULT_BINDINGS
from ....core.keymap import MODIFIERS, os_reserved_warning, split_binding
from ....core.shortcuts import norm_keys
from ....i18n.labels import action_label, i18n_str
from ... import style
from ..widgets.basics import Chip, PlainLabel
from ..widgets.card import Card
from ..widgets.keys import KeyCapture, keys_text
from ..widgets.pickers import GROUP_ORDER
from .base import Page

DEFAULT_TRIGGER = ["Win", "Alt", "LCtrl"]


_norm = norm_keys


class BindingChip(QWidget):
    def __init__(self, text: str, warn: bool, accent: bool, tip: str, on_remove) -> None:
        super().__init__()
        h = QHBoxLayout(self); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(2)
        chip = Chip(text, warn=warn, accent=accent)
        chip.setToolTip(tip)
        x = QToolButton(); x.setText("×"); x.setProperty("role", "chevron"); x.setCursor(Qt.PointingHandCursor)
        x.clicked.connect(on_remove)
        h.addWidget(chip); h.addWidget(x)


class ShortcutsPage(Page):
    title_key = "shortcuts"

    def build(self) -> None:
        t, cfg, router = self.t, self.app.config, self.app.router

        # ---- 一覧表示 ----
        self._rows: dict[str, QWidget] = {}
        self.list_btn = QPushButton(t("shortcuts.show_list")); self.list_btn.setProperty("role", "accent")
        self.list_btn.clicked.connect(self.app.show_shortcut_list)
        self.trigger_card = None
        self.add_card(t("shortcuts.show_list"), t("shortcuts.list_desc"), self.list_btn)

        # ---- トリガー ----
        c = self.trigger_card = self.add_card(t("shortcuts.trigger"), t("shortcuts.trigger_desc"), help=t("help.trigger_key"))
        self.trigger_btn = KeyCapture(router, self.app.i18n, "trigger")
        self.trigger_btn.setMinimumWidth(200)
        self.trigger_btn.committed.connect(self._set_trigger)
        reset = QPushButton(t("common.default"))
        reset.clicked.connect(lambda: cfg.set("trigger.keys", DEFAULT_TRIGGER))
        row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0, 4, 0, 4); h.setSpacing(8)
        h.addWidget(self.trigger_btn); h.addWidget(reset); h.addStretch(1)
        c.add(row)
        self.trigger_msg = PlainLabel("", "warn")
        c.add(self.trigger_msg)
        c.add(PlainLabel(t("shortcuts.capture_note"), "muted"))
        c.set_expanded(True)
        self.binder.on_change("trigger.keys", self._refresh_trigger)

        # ---- 追加の仕方・検索・既定 ----
        self.section(t("shortcuts.section.bindings"))
        bar = QWidget(); h = QHBoxLayout(bar); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(8)
        self.search = QLineEdit(); self.search.setPlaceholderText(t("shortcuts.search")); self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _t: self._schedule())
        self.global_mode = QComboBox()
        self.global_mode.addItem(t("shortcuts.mode_trigger"), True)
        self.global_mode.addItem(t("shortcuts.mode_global"), False)
        reset_b = QPushButton(t("shortcuts.reset_bindings"))
        reset_b.clicked.connect(self._reset_bindings)
        h.addWidget(self.search, 1); h.addWidget(self.global_mode); h.addWidget(reset_b)
        self.col.addWidget(bar)
        self.msg = PlainLabel("", "warn")
        self.col.addWidget(self.msg)
        self.list_box = QWidget()
        self.list_lay = QVBoxLayout(self.list_box)
        self.list_lay.setContentsMargins(0, 0, 0, 0); self.list_lay.setSpacing(10)
        self.col.addWidget(self.list_box)
        self._pending = False
        self.watch(cfg.changed, self._on_changed)
        self._rebuild_list()

        # ---- カスタム配置 ----
        self.section(t("shortcuts.section.custom"))
        self.custom_card = self.add_card(t("shortcuts.custom"), t("shortcuts.custom_desc"))
        add = QPushButton(t("shortcuts.custom_add"))
        add.clicked.connect(lambda: self._edit_custom(None))
        self.custom_holder = QVBoxLayout(); self.custom_holder.setSpacing(0)
        self.custom_card.add_layout(self.custom_holder)
        self.custom_card.add(add)
        self.custom_card.set_expanded(True)
        self._rebuild_custom()

    # ---- トリガー ----
    def _refresh_trigger(self) -> None:
        keys = self.app.config.get("trigger.keys")
        self.trigger_btn.set_idle_text(keys_text(self.app.i18n, keys))
        warn = ""
        if len(keys) < 2:
            warn = self.t("shortcuts.trigger_too_short")
        elif os_reserved_warning(keys):
            warn = self.t("shortcuts.os_reserved")
        self.trigger_msg.setText(warn)
        self.trigger_msg.setVisible(bool(warn))

    def _set_trigger(self, names: list[str]) -> None:
        if len(names) < 2 or not any(n in MODIFIERS for n in names):
            self.trigger_msg.setText(self.t("shortcuts.trigger_too_short")); self.trigger_msg.setVisible(True)
            return
        self.app.config.set("trigger.keys", names)

    # ---- 一覧 ----
    def _on_changed(self, path: str) -> None:
        if path in ("", "trigger.keys") or path.startswith(("features.keybinds", "custom_actions", "features.cycle",
                                                            "features.stash", "features.window_ops")):
            self._schedule()
            if path in ("", "custom_actions"):
                QTimer.singleShot(0, self._rebuild_custom)

    def _schedule(self) -> None:
        if not self._pending:
            self._pending = True
            QTimer.singleShot(0, self._rebuild_list)

    def _rebuild_list(self) -> None:
        self._pending = False
        while self.list_lay.count():
            it = self.list_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        t, i18n, cfg = self.t, self.app.i18n, self.app.config
        bindings = cfg.get("features.keybinds.bindings")
        counts: dict[tuple, set] = {}
        for b in bindings:
            k = (b["with_trigger"],) + _norm(b["keys"])
            counts.setdefault(k, set()).add(b["action"])
        self._rows = {}
        needle = self.search.text().strip().lower()
        acts = self.app.engine.registry.all()
        for g in GROUP_ORDER:
            members = [a for a in acts if a.group == g]
            rows = []
            for a in members:
                label = action_label(i18n, cfg, a.id)
                if needle and needle not in label.lower() and needle not in a.id.lower():
                    continue
                rows.append((a, label))
            if not rows:
                continue
            card = Card(t("group." + g))
            for a, label in rows:
                w = self._action_row(a, label, bindings, counts)
                self._rows[a.id] = w
                card.add(w)
            card.set_expanded(True)
            self.list_lay.addWidget(card)

    def _action_row(self, a, label: str, bindings: list[dict], counts: dict) -> QWidget:
        t, i18n, cfg = self.t, self.app.i18n, self.app.config
        w = QWidget()
        h = QHBoxLayout(w); h.setContentsMargins(0, 3, 0, 3); h.setSpacing(6)
        h.addWidget(PlainLabel(label), 1)
        on = not a.feature or cfg.get(f"features.{a.feature}.enabled")
        for idx, b in enumerate(bindings):
            if b["action"] != a.id:
                continue
            k = (b["with_trigger"],) + _norm(b["keys"])
            dup = len(counts.get(k, ())) > 1
            reserved = (not b["with_trigger"]) and os_reserved_warning(b["keys"])
            text = keys_text(i18n, b["keys"])
            if b["with_trigger"]:
                text = t("shortcuts.trigger_prefix") + text
            tip = t("shortcuts.conflict") if dup else (t("shortcuts.os_reserved") if reserved else
                                                       t("shortcuts.mode_trigger" if b["with_trigger"] else "shortcuts.mode_global"))
            h.addWidget(BindingChip(text, dup or reserved, not b["with_trigger"], tip,
                                    lambda _c=False, i=idx: self._remove_binding(i)))
        add = KeyCapture(self.app.router, i18n, "binding", "＋")
        add.setFixedWidth(40)
        add.setToolTip(t("shortcuts.add_tip"))
        add.committed.connect(lambda names, aid=a.id: self._add_binding(aid, names))
        h.addWidget(add)
        w.setEnabled(bool(on))
        if not on:
            w.setToolTip(t("shortcuts.feature_off"))
        return w

    # ---- 他ページからの移動 ----
    def focus_action(self, action_id: str) -> None:
        """検索を空にして対象の行までスクロールし、少しの間だけ強調する。"""
        if self.search.text():
            self.search.blockSignals(True); self.search.setText(""); self.search.blockSignals(False)
            self._rebuild_list()

        def go() -> None:
            w = self._rows.get(action_id)
            if w is None:
                return
            self.ensureWidgetVisible(w, 0, 80)
            w.setStyleSheet(f"QWidget {{ background: {style.rgba(style.colors()['accent'], 0.22)}; border-radius: 6px; }}")
            QTimer.singleShot(1200, lambda: shiboken6.isValid(w) and w.setStyleSheet(""))
        QTimer.singleShot(0, go)

    def focus_section(self, section: str) -> None:
        if section == "trigger" and self.trigger_card is not None:
            QTimer.singleShot(0, lambda: self.ensureWidgetVisible(self.trigger_card, 0, 40))

    # ---- 編集 ----
    def _show_msg(self, text: str) -> None:
        self.msg.setText(text)
        self.msg.setVisible(bool(text))

    def _add_binding(self, action_id: str, names: list[str]) -> None:
        with_trigger = bool(self.global_mode.currentData())
        sp = split_binding(names)
        if sp is None:
            self._show_msg(self.t("shortcuts.invalid_one_key")); return
        if not with_trigger and not sp[0]:
            self._show_msg(self.t("shortcuts.invalid_global")); return
        cfg = self.app.config
        cur = cfg.get("features.keybinds.bindings")
        dup = next((b for b in cur if b["with_trigger"] == with_trigger and _norm(b["keys"]) == _norm(names)), None)
        if dup is not None and dup["action"] == action_id:
            self._show_msg(""); return
        self._show_msg(self.t("shortcuts.conflict_added") if dup else "")
        cfg.set("features.keybinds.bindings", cur + [{"action": action_id, "keys": names, "with_trigger": with_trigger}])

    def _remove_binding(self, index: int) -> None:
        cur = self.app.config.get("features.keybinds.bindings")
        if 0 <= index < len(cur):
            del cur[index]
            self.app.config.set("features.keybinds.bindings", cur)
        self._show_msg("")

    def _reset_bindings(self) -> None:
        if QMessageBox.question(self, "wiip", self.t("shortcuts.reset_confirm")) == QMessageBox.Yes:
            self.app.config.set("features.keybinds.bindings", [dict(b) for b in DEFAULT_BINDINGS])
            self._show_msg("")

    # ---- カスタム配置 ----
    def _rebuild_custom(self) -> None:
        lay = self.custom_holder
        while lay.count():
            it = lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        t, code = self.t, self.app.i18n.code
        for c in self.app.config.get("custom_actions"):
            w = QWidget()
            h = QHBoxLayout(w); h.setContentsMargins(0, 3, 0, 3); h.setSpacing(8)
            h.addWidget(PlainLabel(i18n_str(c["name"], code, c["id"])), 1)
            x, y, ww, hh = c["rect"][:4] if len(c["rect"]) >= 4 else (0, 0, 1, 1)
            unit = "%" if c["unit"] == "fraction" else " px"
            f = (lambda v: f"{v * 100:.0f}") if c["unit"] == "fraction" else (lambda v: f"{v:.0f}")
            h.addWidget(PlainLabel(f"{f(x)}, {f(y)}, {f(ww)}×{f(hh)}{unit}", "muted"))
            e, d = QPushButton(t("common.edit")), QPushButton(t("common.delete"))
            d.setProperty("role", "danger")
            e.clicked.connect(lambda _c=False, cid=c["id"]: self._edit_custom(cid))
            d.clicked.connect(lambda _c=False, cid=c["id"]: self._delete_custom(cid))
            h.addWidget(e); h.addWidget(d)
            lay.addWidget(w)

    def _delete_custom(self, cid: str) -> None:
        if QMessageBox.question(self, "wiip", self.t("shortcuts.custom_delete_confirm")) != QMessageBox.Yes:
            return
        cfg = self.app.config
        cfg.set("custom_actions", [c for c in cfg.get("custom_actions") if c["id"] != cid])
        gone = f"custom:{cid}"
        for base in ("features.radial_menu.slots", "features.drag_snap.zones"):
            for k, v in cfg.get(base).items():
                if v == gone:
                    cfg.set(f"{base}.{k}", None)
        cfg.set("features.keybinds.bindings", [b for b in cfg.get("features.keybinds.bindings") if b["action"] != gone])

    def _edit_custom(self, cid: str | None) -> None:
        cfg = self.app.config
        cur = cfg.get("custom_actions")
        existing = next((c for c in cur if c["id"] == cid), None)
        dlg = CustomActionDialog(self.app, existing, self)
        if dlg.exec() != QDialog.Accepted:
            return
        item = dlg.result_item()
        if existing:
            cur = [item if c["id"] == cid else c for c in cur]
        else:
            ids = {c["id"] for c in cur}
            base = re.sub(r"[^a-z0-9]+", "-", i18n_str(item["name"], "en", "").lower()).strip("-")[:24] or "custom"
            n, new_id = 1, base
            while new_id in ids:
                n += 1; new_id = f"{base}-{n}"
            item["id"] = new_id
            cur = cur + [item]
        cfg.set("custom_actions", cur)


class RectDiagram(QWidget):
    """カスタム配置の矩形を小さな画面図に描く（分数のときは正確、px のときは 1920×1080 換算）。"""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedSize(224, 126)
        self.rect_f = (0.0, 0.0, 0.5, 1.0)

    def set_rect(self, r) -> None:
        self.rect_f = r
        self.update()

    def paintEvent(self, _e) -> None:
        c = style.colors()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        s = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(style.qc(c["text2"], 0.7), 1)); p.setBrush(style.qc(c["text"], 0.06))
        p.drawRoundedRect(s, 6, 6)
        x, y, w, h = self.rect_f
        r = QRectF(s.left() + x * s.width(), s.top() + y * s.height(), w * s.width(), h * s.height()).intersected(s)
        p.setPen(QPen(QColor(c["accent"]), 1.5)); p.setBrush(style.qc(c["accent"], 0.35))
        p.drawRoundedRect(r, 4, 4)


class CustomActionDialog(QDialog):
    def __init__(self, app, existing: dict | None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        t = app.i18n.t
        self.app, self.existing = app, existing
        self.setWindowTitle(t("shortcuts.custom_dialog"))
        self.setMinimumWidth(420)
        form = QFormLayout()
        self.name = QLineEdit(i18n_str(existing["name"], app.i18n.code, "") if existing else "")
        self.name.setMaxLength(64)
        self.unit = QComboBox()
        self.unit.addItem(t("shortcuts.unit_fraction"), "fraction"); self.unit.addItem(t("shortcuts.unit_px"), "px")
        self.anchor = QComboBox()
        self.anchor.addItem(t("shortcuts.anchor_top_left"), "top_left"); self.anchor.addItem(t("shortcuts.anchor_center"), "center")
        self.spins = [QDoubleSpinBox() for _ in range(4)]
        form.addRow(t("shortcuts.custom_name"), self.name)
        form.addRow(t("shortcuts.custom_unit"), self.unit)
        for label, sp in zip(("X", "Y", t("shortcuts.custom_w"), t("shortcuts.custom_h")), self.spins):
            form.addRow(label, sp)
        form.addRow(t("shortcuts.custom_anchor"), self.anchor)
        self.diagram = RectDiagram()
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(self.diagram, 0, Qt.AlignHCenter)
        lay.addWidget(PlainLabel(t("shortcuts.custom_hint"), "muted"))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._ok); bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        if existing:
            self.unit.setCurrentIndex(self.unit.findData(existing["unit"]))
            self.anchor.setCurrentIndex(self.anchor.findData(existing["anchor"]))
        self._apply_unit(existing["rect"] if existing else None)
        self.unit.currentIndexChanged.connect(lambda _i: self._apply_unit(None))
        for sp in self.spins:
            sp.valueChanged.connect(self._diagram)
        self._diagram()

    def _apply_unit(self, rect) -> None:
        frac = self.unit.currentData() == "fraction"
        for sp in self.spins:
            sp.blockSignals(True)
            sp.setDecimals(3 if frac else 0)
            sp.setSingleStep(0.05 if frac else 10)
            sp.setRange(0.0, 1.0) if frac else sp.setRange(-20000, 20000)
        dflt = [0.0, 0.0, 0.5, 1.0] if frac else [0, 0, 960, 1080]
        for sp, v in zip(self.spins, rect[:4] if rect and len(rect) >= 4 else dflt):
            sp.setValue(v)
            sp.blockSignals(False)
        self._diagram()

    def _diagram(self, *_a) -> None:
        v = [sp.value() for sp in self.spins]
        if self.unit.currentData() == "px":
            v = [v[0] / 1920, v[1] / 1080, v[2] / 1920, v[3] / 1080]
        self.diagram.set_rect(tuple(v))

    def _ok(self) -> None:
        if not self.name.text().strip():
            self.name.setFocus()
            return
        self.accept()

    def result_item(self) -> dict:
        code = self.app.i18n.code
        old = self.existing["name"] if self.existing else {}
        name = dict(old) if isinstance(old, dict) else ({"en": old, "ja": old} if old else {})
        text = self.name.text().strip()[:64]
        name[code] = text
        for lang in ("ja", "en"):
            name.setdefault(lang, text)
        return {"id": self.existing["id"] if self.existing else "", "name": name, "unit": self.unit.currentData(),
                "rect": [sp.value() for sp in self.spins], "anchor": self.anchor.currentData()}
