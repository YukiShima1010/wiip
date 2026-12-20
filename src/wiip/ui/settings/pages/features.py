"""機能の設定ページ: 機能ごとのカード（ON/OFF・状態・詳細）。変更は再起動なしで反映される。"""
from __future__ import annotations

import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from ....core.shortcuts import shortcut_rows
from ....i18n.labels import action_label
from ..widgets.basics import Chip, PlainLabel
from ..widgets.keys import keys_text
from ..widgets.feature_tile import FeatureDialog, FeatureTile
from ..widgets.cycles import CycleEditor
from ..widgets.pickers import ActionPicker, SlotGrid, StringListEditor
from .base import Page

DIRS = ("top_left", "top", "top_right", "left", "right", "bottom_left", "bottom", "bottom_right")


COLUMNS = 3
HELP_FEATURES = ("radial_menu", "cycle", "stash", "cli")      # 名前だけでは伝わりにくい機能（§20.4）
SHORTCUT_FEATURES = ("radial_menu", "keybinds", "window_ops", "cycle", "stash")


class LinkChip(Chip):
    """押すとショートカットページへ移る読み取り専用のチップ。"""

    def __init__(self, text: str, on_click, tip: str = "", **kw) -> None:
        super().__init__(text, **kw)
        self._on_click = on_click
        self.setCursor(Qt.PointingHandCursor)
        if tip:
            self.setToolTip(tip)

    def mousePressEvent(self, e) -> None:      # noqa: N802
        if e.button() == Qt.LeftButton:
            self._on_click()
        super().mousePressEvent(e)


class FeaturesPage(Page):
    title_key = "features"

    def build(self) -> None:
        t, b, cfg = self.t, self.binder, self.app.config
        dir_labels = {k: t("direction." + k) for k in DIRS}
        self._tiles: dict[str, FeatureTile] = {}
        self._dialogs: dict[str, FeatureDialog] = {}
        self._grid_host = QWidget()
        self.grid = QGridLayout(self._grid_host)
        self.grid.setContentsMargins(0, 0, 0, 0); self.grid.setSpacing(12)
        for col in range(COLUMNS):
            self.grid.setColumnStretch(col, 1)
        self.col.addWidget(self._grid_host)

        # ラジアルメニュー
        c = self._card("radial_menu")
        c.row(t("features.directions"), b.combo("features.radial_menu.directions", [(8, t("features.dir8")), (4, t("features.dir4"))]))
        c.row(t("features.show_delay"), b.slider("features.radial_menu.show_delay_ms", step=10, suffix=" ms"))
        c.add(PlainLabel(t("features.slots"), "muted"))
        c.add(SlotGrid(self.app, "features.radial_menu.slots", "features.radial_menu.center_action", dir_labels,
                       t("features.center")))
        sp = ActionPicker(self.app)
        sp.set_value(cfg.get("features.radial_menu.space_action"))
        sp.valueChanged.connect(lambda v: cfg.set("features.radial_menu.space_action", v))
        b.on_change("features.radial_menu.space_action", lambda: sp.set_value(cfg.get("features.radial_menu.space_action")))
        c.row(t("features.space_action"), sp, t("features.space_action_hint"))

        # プレビュー
        c = self._card("preview")
        c.add(PlainLabel(t("features.preview_note"), "muted"))

        # キーボードショートカット
        c = self._card("keybinds")
        c.add(PlainLabel(t("features.keybinds_note"), "muted"))

        # ウィンドウ操作
        c = self._card("window_ops")
        c.row(t("features.move_step"), b.slider("features.window_ops.move_step", suffix=" px", lo=1, hi=200))
        c.row(t("features.resize_step"), b.slider("features.window_ops.resize_step", suffix=" px", lo=1, hi=200))

        # サイクル
        c = self._card("cycle")
        c.row(t("features.cycle_reset"), b.slider("features.cycle.reset_ms", step=100, suffix=" ms"))
        c.add(PlainLabel(t("features.cycle_list"), "muted"))
        c.add(CycleEditor(self.app))

        # スタッシュ
        c = self._card("stash")
        c.row(t("features.stash_peek"), b.slider("features.stash.peek", suffix=" px"), t("features.stash_peek_hint"))
        c.row(t("features.stash_reveal"), b.slider("features.stash.reveal_delay_ms", step=50, suffix=" ms"))
        c.row(t("features.stash_hide"), b.slider("features.stash.hide_delay_ms", step=50, suffix=" ms"))
        c.row(t("features.stash_resume"), b.toggle("features.stash.resume_on_start"), t("features.stash_resume_hint"))
        row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0, 4, 0, 4)
        self.stash_count = PlainLabel("", "muted")
        un = QPushButton(t("features.unstash_all"))
        un.clicked.connect(self.app.stash.unstash_all)
        h.addWidget(self.stash_count, 1); h.addWidget(un)
        c.add(row)
        self.watch(self.app.stash.count_changed, self._stash_count)
        self._stash_count(len(self.app.stash.entries))

        # ドラッグスナップ
        c = self._card("drag_snap")
        self.snap_note = PlainLabel("", "warn")
        self.snap_btn = QPushButton(t("features.snap_open_os"))
        self.snap_btn.clicked.connect(lambda: os.startfile("ms-settings:multitasking"))
        c.add(self.snap_note); c.add(self.snap_btn)
        self.watch(self.app.features.features["drag_snap"].status_changed, self._snap_status)
        self._snap_status()
        c.row(t("features.snap_preview"), b.toggle("features.drag_snap.preview"))
        c.row(t("features.snap_edge"), b.slider("features.drag_snap.edge_px", suffix=" px"), t("features.snap_edge_hint"))
        c.row(t("features.snap_corner"), b.slider("features.drag_snap.corner_px", suffix=" px"))
        c.add(PlainLabel(t("features.snap_zones"), "muted"))
        c.add(SlotGrid(self.app, "features.drag_snap.zones", None, {k: t("direction." + k) for k in DIRS}))
        c.add(PlainLabel(t("features.snap_excluded"), "muted"))
        c.add(StringListEditor(self.app, "features.drag_snap.excluded_apps", "notepad.exe"))

        # CLI / URL スキーム
        c = self._card("cli")
        c.add(PlainLabel(t("features.cli_note"), "muted"))
        c.row(t("features.url_scheme"), b.toggle("features.cli.url_scheme"), t("features.url_scheme_hint"))

    # ---- 部品 ----
    def _card(self, key: str) -> FeatureDialog:
        """機能 1 つ分: 一覧のタイルと、クリックで開く設定ポップアップを作る。ポップアップを返す（本体はここへ足す）。"""
        t, path = self.t, f"features.{key}.enabled"
        title, desc = t("feature." + key), t(f"features.desc.{key}")
        help_text = t(f"help.{key}") if key in HELP_FEATURES else ""
        tile = FeatureTile(key, title, desc, self.binder.toggle(path), t("features.open"), self._grid_host, help_text)
        dlg = FeatureDialog(key, title, desc, self.binder.toggle(path), t("features.close"), tile, help_text)
        tile.clicked.connect(lambda k=key: self.open_feature(k))
        n = len(self._tiles)
        self.grid.addWidget(tile, n // COLUMNS, n % COLUMNS)
        self._tiles[key], self._dialogs[key] = tile, dlg

        def active() -> None:
            on = bool(self.app.config.get(path))
            tile.set_active(on)
            dlg.set_body_enabled(on)
        self.binder.on_change(path, active)
        if key in SHORTCUT_FEATURES:
            self._add_strip(dlg, key)
        feat = self.app.features.features[key]

        def status(*_a) -> None:
            s = t("status." + feat.status)
            if feat.status_detail and feat.status in ("waiting", "failed"):
                s += " — " + t(feat.status_detail)
            tile.set_status(s)
            dlg.set_status(s)
        self.watch(feat.status_changed, status)
        status()
        return dlg

    def open_feature(self, key: str) -> None:
        """key の設定ポップアップを開く（開いている他のポップアップは閉じる）。"""
        self.close_dialogs(except_key=key)
        self._dialogs[key].present()

    def close_dialogs(self, except_key: str | None = None) -> None:
        for k, d in self._dialogs.items():
            if k != except_key and d.isVisible():
                d.close()

    # ---- ショートカット表示（読み取り専用。押すとショートカットページへ） ----
    def _add_strip(self, card: FeatureDialog, key: str) -> None:
        if not hasattr(self, "_strips"):
            self._strips: list[tuple[str, QWidget]] = []
            self._strip_pending = False
            self.watch(self.app.config.changed, self._on_strip_config)
        box = QWidget()
        QVBoxLayout(box).setContentsMargins(0, 0, 0, 0)
        box.layout().setSpacing(4)
        card.add(box)
        self._strips.append((key, box))
        self._fill_strip(key, box)

    def _on_strip_config(self, path: str) -> None:
        if (path == "" or path.startswith(("trigger", "features", "custom_actions"))) and not self._strip_pending:
            self._strip_pending = True
            QTimer.singleShot(0, self._refill_strips)

    def _refill_strips(self) -> None:
        self._strip_pending = False
        for key, box in self._strips:
            self._fill_strip(key, box)

    def _goto(self, **focus) -> None:
        self.close_dialogs()
        win = self.app.settings
        if win is not None:
            win.goto("shortcuts", **focus)

    def _fill_strip(self, key: str, box: QWidget) -> None:
        t, i18n, cfg = self.t, self.app.i18n, self.app.config
        lay = box.layout()
        while lay.count():
            it = lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        head = PlainLabel(t("features.shortcuts"), "muted")
        lay.addWidget(head)
        rows = shortcut_rows(cfg.data, self.app.engine.registry)

        def line(label: str, chips: list[QWidget]) -> None:
            w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(0, 2, 0, 2); h.setSpacing(6)
            h.addWidget(PlainLabel(label), 1)
            for c in chips:
                h.addWidget(c)
            lay.addWidget(w)

        def chip_for(r) -> QWidget:
            text = keys_text(i18n, list(r.keys))
            if r.with_trigger:
                text = t("shortcuts.trigger_prefix") + text
            c = LinkChip(text, lambda aid=r.action_id: self._goto(action=aid), t("features.go_shortcuts"),
                         warn=r.conflict, accent=not r.with_trigger)
            c.setEnabled(r.active)
            return c

        if key == "radial_menu":
            tr = LinkChip(keys_text(i18n, cfg.get("trigger.keys")), lambda: self._goto(section="trigger"),
                          t("features.go_shortcuts"), accent=True)
            line(t("features.trigger_chip"), [tr])
            for r in rows:
                if r.source == "space":
                    line(action_label(i18n, cfg, r.action_id), [chip_for(r)])
        elif key == "keybinds":
            n = sum(1 for r in rows if r.active and r.source == "binding")
            btn = QPushButton(t("features.show_list"))
            btn.clicked.connect(self.app.show_shortcut_list)
            line(t("features.keybinds_count", n=n), [btn])
        else:
            mine = [r for r in rows if r.feature == key]
            if not mine:
                lay.addWidget(PlainLabel(t("features.shortcuts_none"), "muted"))
            for r in mine:
                line(action_label(i18n, cfg, r.action_id), [chip_for(r)])

    def _stash_count(self, n: int) -> None:
        self.stash_count.setText(self.t("features.stash_count", n=n))

    def _snap_status(self, *_a) -> None:
        f = self.app.features.features["drag_snap"]
        waiting = f.status == "waiting"
        self.snap_note.setText(self.t("status.snap_os_enabled") if waiting else "")
        self.snap_note.setVisible(waiting)
        self.snap_btn.setVisible(waiting)
