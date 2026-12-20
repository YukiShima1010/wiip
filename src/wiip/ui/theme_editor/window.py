"""テーマ編集ウィンドウ: 値を変えると即プレビューに反映し、500ms 後に自動保存する。内蔵テーマは複製してから編集する。"""
from __future__ import annotations

import copy
import logging
import time
from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (QFileDialog, QFrame, QHBoxLayout, QLineEdit, QPushButton, QScrollArea, QVBoxLayout,
                               QWidget)

from ...i18n.labels import i18n_str
from ...theme.model import THEME_SCHEMA, clean_theme
from .. import style
from ..glass_window import GlassWindow
from ..settings.widgets.basics import PlainLabel
from ..settings.widgets.card import Card
from ..settings.widgets.theme_controls import make_control
from ..theme_preview.scene import AnimatedThemePreview

log = logging.getLogger("wiip.theme_editor")
SECTIONS = ("glass", "radial", "preview", "ui", "motion")
AUTOSAVE_MS = 500


class ThemeEditorWindow(GlassWindow):
    def __init__(self, app) -> None:
        super().__init__(app, "settings_root")
        self.resize(1080, 700)
        self.setMinimumSize(900, 600)
        self.theme_id: str | None = None
        self.original: dict | None = None
        self.draft: dict | None = None
        self.dirty = False
        self._status_key = ""
        self._status_warn = False
        self._last_qss = ""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(AUTOSAVE_MS)
        self._timer.timeout.connect(self.flush)
        self._build()
        self.apply_theme(app.themes.current)
        app.themes.list_changed.connect(self._on_list_changed)
        app.i18n.language_changed.connect(lambda _c: self._retranslate())

    # ---- 構築 ----
    def _build(self) -> None:
        t = self.app.i18n.t
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)
        left = QFrame(); left.setObjectName("sidebar"); left.setFixedWidth(400)
        ll = QVBoxLayout(left); ll.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        ll.addWidget(self.scroll)
        self.form: QWidget | None = None
        right = QWidget()
        rl = QVBoxLayout(right); rl.setContentsMargins(20, 20, 20, 16); rl.setSpacing(12)
        self.preview = AnimatedThemePreview(self.app.i18n)
        self.preview.set_theme(self.app.themes.current)
        self._sync_motion()
        rl.addWidget(self.preview, 1)
        bar = QWidget(); h = QHBoxLayout(bar); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(8)
        self.status = PlainLabel("", "muted")
        self.status.setWordWrap(False)
        self.revert_btn = QPushButton(t("theme.revert"))
        self.apply_btn = QPushButton(t("theme_editor.apply")); self.apply_btn.setProperty("role", "accent")
        self.export_btn = QPushButton(t("common.export"))
        self.revert_btn.clicked.connect(self.revert)
        self.apply_btn.clicked.connect(self.apply_to_app)
        self.export_btn.clicked.connect(self.export)
        h.addWidget(self.status, 1)
        h.addWidget(self.revert_btn); h.addWidget(self.export_btn); h.addWidget(self.apply_btn)
        rl.addWidget(bar)
        outer.addWidget(left); outer.addWidget(right, 1)
        app = self.app
        app.config.changed.connect(lambda p: p in ("", "animation.overlay", "animation.speed") and self._sync_motion())

    def _sync_motion(self) -> None:
        cfg, t = self.app.config, self.app.i18n.t
        on = bool(cfg.get("animation.overlay"))
        self.preview.set_motion(on, float(cfg.get("animation.speed")), "" if on else t("theme_preview.animation_off"))

    def _build_form(self) -> None:
        """編集対象の draft から入力欄を作る（開いたとき・元に戻したとき・言語が変わったときだけ）。"""
        t, lang = self.app.i18n.t, self.app.i18n.code
        d = self.draft
        form = QWidget(); form.setObjectName("page_body")
        col = QVBoxLayout(form); col.setContentsMargins(18, 18, 18, 18); col.setSpacing(10)
        col.addWidget(PlainLabel(t("theme_editor.heading"), "title"))
        meta = Card(t("theme_editor.meta"))
        name = QLineEdit(i18n_str(d["name"], lang, d["id"])); name.setMaxLength(64)
        name.textChanged.connect(self._set_name)
        author = QLineEdit(d.get("author", "")); author.setMaxLength(64)
        author.textChanged.connect(lambda v: self._set("author", None, v))
        meta.row(t("theme.name"), name)
        meta.row(t("theme.author"), author)
        meta.set_expanded(True)
        col.addWidget(meta)
        for sec in SECTIONS:
            card = Card(t("theme_editor.section." + sec), collapsible=True, expanded=(sec == "glass"))
            for key, f in THEME_SCHEMA[sec].items():
                card.row(t(f"theme_editor.{sec}.{key}"), make_control(f, d[sec][key], lambda v, s=sec, k=key: self._set(s, k, v), 120))
            card.set_expanded(sec == "glass")
            col.addWidget(card)
        col.addStretch(1)
        old = self.scroll.takeWidget()
        self.scroll.setWidget(form)
        self.form = form
        if old is not None:
            old.deleteLater()
        self.setWindowTitle(t("theme_editor.title", name=i18n_str(d["name"], lang, d["id"])))

    # ---- 開く・保存 ----
    def open_theme(self, theme_id: str) -> None:
        """編集するテーマを切り替える（保留中の変更は先に保存）。内蔵テーマは複製したコピーを開く。"""
        self.flush()
        tm = self.app.themes
        theme = tm.get(theme_id)
        if theme is None:
            return
        note = ""
        if theme.builtin:
            copy_ = tm.duplicate(theme_id)
            if copy_ is None:
                return
            theme, note = copy_, "theme_editor.copied"
        self.theme_id = theme.id
        self.original = copy.deepcopy(theme.data)
        self.draft = copy.deepcopy(theme.data)
        self.dirty = False
        self._build_form()
        self.preview.set_theme(self.draft)
        self._set_status(note or "theme_editor.opened")

    def _set(self, sec: str, key: str | None, value) -> None:
        if self.draft is None:
            return
        if key is None:
            self.draft[sec] = value
        else:
            self.draft[sec][key] = value
        self.preview.set_theme(self.draft)
        self._touch()

    def _set_name(self, text: str) -> None:
        if self.draft is None:
            return
        lang = self.app.i18n.code
        n = self.draft["name"]
        n = dict(n) if isinstance(n, dict) else {"en": n, "ja": n}
        n[lang] = text
        self._set("name", None, n)
        self.setWindowTitle(self.app.i18n.t("theme_editor.title", name=text))

    def _touch(self) -> None:
        self.dirty = True
        self._timer.start()
        self._set_status("theme_editor.saving")

    def flush(self) -> bool:
        """保留中の変更を今すぐ保存する。失敗は状態表示に出してログへ（例外は握りつぶさない）。"""
        self._timer.stop()
        if not self.dirty or self.draft is None:
            return True
        try:
            data, _ = clean_theme(copy.deepcopy(self.draft))
            self.app.themes.save_user_theme(data)
        except Exception:
            log.exception("theme autosave failed")
            self._set_status("theme_editor.save_failed", warn=True)
            return False
        self.dirty = False
        self._set_status("theme_editor.saved_at", time=time.strftime("%H:%M:%S"))
        return True

    def revert(self) -> None:
        if self.original is None:
            return
        self.draft = copy.deepcopy(self.original)
        self._build_form()
        self.preview.set_theme(self.draft)
        self.dirty = True
        self.flush()
        self._set_status("theme_editor.reverted")

    def apply_to_app(self) -> None:
        if self.theme_id is None or not self.flush():
            return
        self.app.config.set("theme.mode", "fixed")
        self.app.config.set("theme.id", self.theme_id)
        self.close()                                           # 適用したら閉じる

    def export(self) -> None:
        if self.theme_id is None or not self.flush():
            return
        f, _ = QFileDialog.getSaveFileName(self, self.app.i18n.t("theme.export_title"), f"{self.theme_id}.json", "JSON (*.json)")
        if f:
            self.app.themes.export(self.theme_id, Path(f))

    # ---- 状態表示 ----
    def _set_status(self, key: str, warn: bool = False, **params) -> None:
        self._status_key, self._status_warn, self._status_params = key, warn, params
        self.status.setText(self.app.i18n.t(key, **params))
        self.status.setProperty("role", "warn" if warn else "muted")
        self.status.style().unpolish(self.status); self.status.style().polish(self.status)

    def _retranslate(self) -> None:
        t = self.app.i18n.t
        self.revert_btn.setText(t("theme.revert")); self.export_btn.setText(t("common.export"))
        self.apply_btn.setText(t("theme_editor.apply"))
        if self.draft is not None:
            self._build_form()
        if self._status_key:
            self._set_status(self._status_key, self._status_warn, **getattr(self, "_status_params", {}))

    # ---- 外部の変更 ----
    def _on_list_changed(self) -> None:
        """編集中のテーマが削除されたら、保存せずに閉じる。"""
        if self.theme_id is not None and self.app.themes.get(self.theme_id) is None:
            self.dirty = False
            self._timer.stop()
            self.theme_id = self.draft = self.original = None
            self.hide()

    def apply_theme(self, theme=None) -> None:
        """アプリのテーマが変わっても入力欄は作り直さない（操作中のスライダーが壊れるため）。QSS が変わったときだけ再適用。"""
        qss = style.build_qss()
        if qss != self._last_qss:
            self._last_qss = qss
            super().apply_theme(theme)
        else:
            self.update()

    def closeEvent(self, e) -> None:        # noqa: N802
        e.ignore()
        self.flush()
        self.hide()

    def hideEvent(self, e) -> None:         # noqa: N802
        self.flush()
        super().hideEvent(e)
