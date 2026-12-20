"""テーマページ: 静止プレビュー、テーマ一覧、適用/編集（編集ウィンドウを開く）/削除/インポート/エクスポート。"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget)

from ....theme.io import ImportError_, read_theme_file
from ....theme.model import Theme
from ..widgets.basics import PlainLabel
from ..widgets.card import Card
from ..widgets.theme_preview import ThemePreview, thumbnail
from .base import Page


class ThemeCard(Card):
    def __init__(self, page: "ThemePage", theme: Theme, current: bool) -> None:
        t, lang = page.t, page.app.i18n.code
        super().__init__(theme.display_name(lang), "")
        self.page, self.theme = page, theme
        self.setCursor(Qt.PointingHandCursor)
        author = theme.data.get("author", "")
        kind = t("theme.builtin") if theme.builtin else t("theme.user")
        self.desc.setText(f"{kind}" + (f" · {author}" if author else ""))
        self.desc.setVisible(True)
        thumb = QLabel()
        thumb.setPixmap(thumbnail(theme))
        thumb.setFixedSize(132, 76)
        # サムネイルを左端に置く（ヘッダーの先頭へ挿入）
        head = self.layout().itemAt(0).layout()
        head.insertWidget(0, thumb)
        if current:
            self.set_status(t("theme.applied"))
        box = QWidget(); h = QHBoxLayout(box); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(6)
        apply_ = QPushButton(t("common.apply")); apply_.setProperty("role", "accent")
        apply_.setEnabled(not current)
        apply_.clicked.connect(lambda: page.apply_theme(theme))
        edit = QPushButton(t("theme.duplicate_edit") if theme.builtin else t("common.edit"))
        edit.clicked.connect(lambda: page.edit(theme))
        exp = QPushButton(t("common.export"))
        exp.clicked.connect(lambda: page.export(theme))
        h.addWidget(apply_); h.addWidget(edit); h.addWidget(exp)
        if not theme.builtin:
            d = QPushButton(t("common.delete")); d.setProperty("role", "danger")
            d.clicked.connect(lambda: page.delete(theme))
            h.addWidget(d)
        h.addStretch(1)
        self.add(box)
        self.set_expanded(True)

    def mousePressEvent(self, e) -> None:      # noqa: N802  カードを押すとプレビューだけ切り替える
        self.page.preview.set_theme(self.theme)
        super().mousePressEvent(e)


class ThemePage(Page):
    title_key = "theme"

    def build(self) -> None:
        t, b, cfg, tm = self.t, self.binder, self.app.config, self.app.themes
        self.setAcceptDrops(True)
        self.preview = ThemePreview()
        self.col.addWidget(self.preview)
        self.preview.set_label(t("theme.preview_label"))
        self.preview.set_theme(tm.current)
        self.watch(tm.current_changed, self.preview.set_theme)
        self.watch(tm.list_changed, self._schedule_list)

        # ---- 適用ルール ----
        self.section(t("theme.section.mode"))
        c = self.add_card(t("theme.mode"), t("theme.mode_desc"),
                          b.combo("theme.mode", [("fixed", t("theme.mode_fixed")), ("system", t("theme.mode_system"))]))
        self.mode_card = c
        self.light_combo = b.combo("theme.light_id", self._id_choices())
        self.dark_combo = b.combo("theme.dark_id", self._id_choices())
        c.row(t("theme.light_id"), self.light_combo)
        c.row(t("theme.dark_id"), self.dark_combo)
        c.set_expanded(True)
        b.on_change("theme.mode", lambda: (self.light_combo.setEnabled(cfg.get("theme.mode") == "system"),
                                           self.dark_combo.setEnabled(cfg.get("theme.mode") == "system")))
        self.add_card(t("theme.high_contrast"), t("theme.high_contrast_desc"), b.toggle("theme.respect_high_contrast"))
        c = self.add_card(t("theme.backend"), t("theme.backend_desc"),
                          b.combo("glass.backend", [("auto", t("theme.backend_auto")), ("snapshot", t("theme.backend_snapshot")),
                                                    ("tint", t("theme.backend_tint"))]))
        self.add_card(t("theme.os_transparency"), t("theme.os_transparency_desc"),
                      b.toggle("glass.respect_os_transparency"))

        # ---- 一覧 ----
        self.section(t("theme.section.list"))
        bar = QWidget(); h = QHBoxLayout(bar); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(8)
        imp = QPushButton(t("common.import")); imp.clicked.connect(self._import_dialog)
        h.addWidget(imp); h.addWidget(PlainLabel(t("theme.drop_hint"), "muted")); h.addStretch(1)
        self.col.addWidget(bar)
        self.msg = PlainLabel("", "warn")
        self.msg.setVisible(False)
        self.col.addWidget(self.msg)
        self.list_box = QWidget()
        self.list_lay = QVBoxLayout(self.list_box)
        self.list_lay.setContentsMargins(0, 0, 0, 0); self.list_lay.setSpacing(8)
        self.col.addWidget(self.list_box)
        self._pending = False
        self.watch(cfg.changed, lambda p: p in ("", "theme.id", "theme.mode", "theme.light_id", "theme.dark_id") and self._schedule_list())
        self._rebuild_list()

    def _id_choices(self) -> list[tuple[str, str]]:
        lang = self.app.i18n.code
        return [(th.id, th.display_name(lang)) for th in self.app.themes.all()]

    # ---- 一覧 ----
    def _schedule_list(self) -> None:
        if not self._pending:
            self._pending = True
            QTimer.singleShot(0, self._rebuild_list)

    def _rebuild_list(self) -> None:
        self._pending = False
        while self.list_lay.count():
            it = self.list_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        cur = self.app.themes.current.id
        for th in self.app.themes.all():
            self.list_lay.addWidget(ThemeCard(self, th, th.id == cur))
        for combo, key in ((self.light_combo, "theme.light_id"), (self.dark_combo, "theme.dark_id")):
            combo.blockSignals(True)
            combo.clear()
            for v, label in self._id_choices():
                combo.addItem(label, v)
            combo.setCurrentIndex(max(0, combo.findData(self.app.config.get(key))))
            combo.blockSignals(False)

    def _say(self, text: str) -> None:
        self.msg.setText(text)
        self.msg.setVisible(bool(text))

    # ---- 操作 ----
    def apply_theme(self, theme: Theme) -> None:
        self.app.config.set("theme.mode", "fixed")
        self.app.config.set("theme.id", theme.id)

    def edit(self, theme: Theme) -> None:
        """編集ウィンドウを開く（内蔵テーマはウィンドウ側が複製したコピーを開く）。"""
        self.app.show_theme_editor(theme.id)

    def delete(self, theme: Theme) -> None:
        if QMessageBox.question(self, "wiip", self.t("theme.delete_confirm", name=theme.display_name(self.app.i18n.code))) \
                != QMessageBox.Yes:
            return
        cfg = self.app.config
        if self.app.themes.delete(theme.id):
            for key, fb in (("theme.id", "frost-dark"), ("theme.light_id", "frost-light"), ("theme.dark_id", "frost-dark")):
                if cfg.get(key) == theme.id:
                    cfg.set(key, fb)

    def export(self, theme: Theme) -> None:
        f, _ = QFileDialog.getSaveFileName(self, self.t("theme.export_title"), f"{theme.id}.json", "JSON (*.json)")
        if f:
            self.app.themes.export(theme.id, Path(f))

    # ---- インポート ----
    def _import_dialog(self) -> None:
        f, _ = QFileDialog.getOpenFileName(self, self.t("theme.import_title"), "", "JSON (*.json)")
        if f:
            self.import_file(Path(f))

    def import_file(self, path: Path) -> None:
        t, tm = self.t, self.app.themes
        try:
            data, issues = read_theme_file(path)
        except ImportError_ as e:
            self._say(t("theme.error." + e.code))
            return
        existing = tm.get(data["id"])
        note = t("theme.import_adjusted", n=len(issues)) if issues else ""
        if existing is not None:
            if existing.builtin:
                data["id"] = tm.unique_id(data["id"] + "-copy")
            else:
                box = QMessageBox(self)
                box.setWindowTitle("wiip"); box.setText(t("theme.import_conflict", id=data["id"]))
                over = box.addButton(t("theme.overwrite"), QMessageBox.AcceptRole)
                new = box.addButton(t("theme.save_as_new"), QMessageBox.ActionRole)
                box.addButton(t("common.cancel"), QMessageBox.RejectRole)
                box.exec()
                if box.clickedButton() is new:
                    data["id"] = tm.unique_id(data["id"])
                elif box.clickedButton() is not over:
                    return
        tm.save_user_theme(data)
        self._say(t("theme.imported", id=data["id"]) + (" " + note if note else ""))

    def dragEnterEvent(self, e) -> None:       # noqa: N802
        if e.mimeData().hasUrls() and any(u.toLocalFile().lower().endswith(".json") for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e) -> None:            # noqa: N802
        for u in e.mimeData().urls():
            if u.toLocalFile().lower().endswith(".json"):
                self.import_file(Path(u.toLocalFile()))
