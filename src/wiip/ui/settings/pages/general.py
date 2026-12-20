"""設定ページ: 一般・余白・アニメーション・除外アプリ・ログ・設定ファイルの書き出し/読み込み/初期化。"""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtWidgets import QComboBox, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QWidget

from .... import paths
from ....platform import dwm
from ...tray import app_icon
from ..widgets.basics import PlainLabel, ValueSlider
from ..widgets.pickers import StringListEditor
from .base import Page


def icon_variants() -> list[str]:
    d = paths.resource_dir() / "icons"
    return sorted(f.stem for f in d.glob("*.ico") if not f.stem.startswith("tray-"))


class GeneralPage(Page):
    title_key = "settings"

    def build(self) -> None:
        t, b = self.t, self.binder

        self.section(t("settings.section.general"))
        c = self.add_card(t("settings.autostart"), t("settings.autostart_desc"), b.toggle("general.autostart"))
        c = self.add_card(t("settings.tray"), t("settings.tray_desc"), b.toggle("general.tray"))
        c = self.add_card(t("settings.toast"), t("settings.toast_desc"), b.toggle("general.toast"))
        c = self.add_card(t("settings.update_check"), t("settings.update_check_desc"), b.toggle("update.check"))
        self._icon_card(icon_variants())
        self._window_card()

        self.section(t("settings.section.layout"))
        c = self.add_card(t("settings.padding"), t("settings.padding_desc"))
        c.row(t("settings.outer_padding"), b.slider("layout.outer_padding", suffix=" px"))
        c.row(t("settings.inner_padding"), b.slider("layout.inner_padding", suffix=" px"))
        c.set_expanded(True)
        c = self.add_card(t("settings.almost"), t("settings.almost_desc"))
        c.row(t("settings.almost_ratio"), b.slider("layout.almost_maximize_ratio", step=0.01, decimals=2))
        c.set_expanded(True)
        c = self.add_card(t("settings.dead_zone"), t("settings.dead_zone_desc"))
        c.row(t("settings.dead_zone_radius"), b.slider("features.radial_menu.dead_zone", suffix=" px"))
        c.set_expanded(True)

        self.section(t("settings.section.animation"))
        c = self.add_card(t("settings.anim_overlay"), t("settings.anim_overlay_desc"), b.toggle("animation.overlay"))
        c = self.add_card(t("settings.anim_speed"), "", None)
        c.row(t("settings.anim_speed_label"), b.slider("animation.speed", step=0.05, decimals=2, suffix=" ×"))
        c.set_expanded(True)
        c = self.add_card(t("settings.anim_windows"), t("settings.anim_windows_desc"), b.toggle("animation.windows"))

        self.section(t("settings.section.excluded"))
        c = self.add_card(t("settings.excluded"), t("settings.excluded_desc"))
        c.add(StringListEditor(self.app, "general.excluded_apps", "notepad.exe"))
        c.set_expanded(True)

        self.section(t("settings.section.log"))
        c = self.add_card(t("settings.log"), t("settings.log_desc"),
                          b.combo("general.log_level", [(v, v) for v in ("DEBUG", "INFO", "WARNING", "ERROR")]))
        btn = QPushButton(t("common.open_folder"))
        btn.clicked.connect(lambda: os.startfile(str(paths.sub("logs"))))
        c.row(t("settings.log_folder"), btn)
        c.set_expanded(True)

        self.section(t("settings.section.backup"))
        c = self.add_card(t("settings.backup"), t("settings.backup_desc"))
        row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0, 4, 0, 4); h.setSpacing(8)
        ex, im, rs = QPushButton(t("common.export")), QPushButton(t("common.import")), QPushButton(t("common.reset"))
        rs.setProperty("role", "danger")
        for w in (ex, im, rs):
            h.addWidget(w)
        h.addStretch(1)
        c.add(row)
        c.set_expanded(True)
        ex.clicked.connect(self._export)
        im.clicked.connect(self._import)
        rs.clicked.connect(self._reset)

    def _window_card(self) -> None:
        """ウィンドウの透過度（0〜95%）と、（素通しが実機で確認できたときだけ）ぼかしのトグル。"""
        t, cfg, b = self.t, self.app.config, self.binder
        c = self.add_card(t("settings.window"), t("settings.window_desc"))
        s = ValueSlider(0, 95, 5, 0, " %")
        s.valueChanged.connect(lambda v: cfg.set("window.transparency", v / 100))
        b.on_change("window.transparency", lambda: s.setValue(round(cfg.get("window.transparency") * 100)))
        self.window_slider = s
        c.row(t("settings.window_transparency"), s)
        if dwm.BLUR_OFF_VERIFIED:
            c.row(t("settings.window_blur"), b.toggle("window.blur"))
            # S7 v2: ぼかし ON（システム Acrylic）は透過度がほぼ効かない → 案内する（architecture §20.2）
            hint = PlainLabel(t("settings.window_blur_hint"), "muted")
            hint.setWordWrap(True)
            c.add(hint)                       # 親に入れてから表示を切り替える（B1 の規約）
            self.window_blur_hint = hint
            sync = lambda: hint.setVisible(bool(cfg.get("window.blur")))   # noqa: E731
            b.on_change("window.blur", sync)
            sync()
        reason = dwm.unavailable_reason()
        if reason:
            c.add(PlainLabel(t("settings.window_unavailable." + reason), "warn"))
            c.set_body_enabled(False)
        c.set_expanded(True)

    def _icon_card(self, variants: list[str]) -> None:
        """アイコンは選んだだけでは変えず、見本を見て「適用」で反映する。"""
        t, cfg = self.t, self.app.config
        box = QWidget(); h = QHBoxLayout(box); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(8)
        self.icon_preview = QLabel(); self.icon_preview.setFixedSize(48, 48)
        self.icon_combo = QComboBox()
        for v in variants:
            self.icon_combo.addItem(v, v)
        self.icon_apply = QPushButton(t("settings.icon_apply")); self.icon_apply.setProperty("role", "accent")
        h.addWidget(self.icon_preview); h.addWidget(self.icon_combo); h.addWidget(self.icon_apply)
        self.add_card(t("settings.icon"), t("settings.icon_desc"), box)

        def sync_buttons(*_a) -> None:
            cur, sel = cfg.get("general.icon_variant"), self.icon_combo.currentData()
            self.icon_preview.setPixmap(app_icon(sel).pixmap(48, 48))
            self.icon_apply.setEnabled(sel != cur)
            self.icon_apply.setText(t("settings.icon_apply") if sel != cur else t("settings.icon_applied"))

        def apply() -> None:
            cfg.set("general.icon_variant", self.icon_combo.currentData())
            sync_buttons()
        self.icon_combo.setCurrentIndex(max(0, self.icon_combo.findData(cfg.get("general.icon_variant"))))
        self.icon_combo.currentIndexChanged.connect(sync_buttons)
        self.icon_apply.clicked.connect(apply)
        self.watch(cfg.changed, lambda p: p in ("", "general.icon_variant") and self._icon_external())
        self._icon_sync = sync_buttons
        sync_buttons()

    def _icon_external(self) -> None:
        """設定が外から変わったとき（初期化・読み込み）は選択を実際の値に合わせる。"""
        cur = self.app.config.get("general.icon_variant")
        self.icon_combo.blockSignals(True)
        self.icon_combo.setCurrentIndex(max(0, self.icon_combo.findData(cur)))
        self.icon_combo.blockSignals(False)
        self._icon_sync()

    def _export(self) -> None:
        f, _ = QFileDialog.getSaveFileName(self, self.t("settings.export_title"), "wiip-settings.json", "JSON (*.json)")
        if f:
            self.app.config.export_to(Path(f))

    def _import(self) -> None:
        f, _ = QFileDialog.getOpenFileName(self, self.t("settings.import_title"), "", "JSON (*.json)")
        if f and not self.app.config.import_from(Path(f)):
            QMessageBox.warning(self, "wiip", self.t("settings.import_failed"))

    def _reset(self) -> None:
        if QMessageBox.question(self, "wiip", self.t("settings.reset_confirm")) == QMessageBox.Yes:
            self.app.config.reset()
