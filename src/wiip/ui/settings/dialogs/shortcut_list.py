"""現在有効なショートカットの一覧（モードレス。検索・テキストのコピー）。"""
from __future__ import annotations

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLineEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget

from ....core.shortcuts import ShortcutRow, active_rows
from ....i18n.labels import action_label
from ... import style
from ...glass_window import GlassWindow
from ..widgets.basics import PlainLabel
from ..widgets.card import Card
from ..widgets.keycap import KeyCaps
from ..widgets.keys import keys_text
from ..widgets.motion_demo import MotionDemo
from ..widgets.pickers import GROUP_ORDER

_PREFIXES = ("trigger", "features", "custom_actions")


class ShortcutListDialog(GlassWindow):
    def __init__(self, app) -> None:
        super().__init__(app, "settings_root")
        self.setWindowTitle(app.i18n.t("shortcut_list.title"))
        self.resize(720, 680)
        self.setMinimumSize(420, 360)
        self._pending = False
        self.practice = None
        self.row_widgets: dict[tuple, QFrame] = {}
        self._build()
        app.engine.executed.connect(self._on_executed)
        app.config.changed.connect(self._on_changed)
        app.i18n.language_changed.connect(lambda _c: self._schedule())

    # ---- データ ----
    def entries(self) -> list[tuple[str, ShortcutRow, str, str]]:
        """（グループ, 行, アクション名, キー表記）。検索語で絞り込み済み。グループ順→設定順。"""
        app = self.app
        t, i18n, cfg = app.i18n.t, app.i18n, app.config
        needle = self.search.text().strip().lower() if hasattr(self, "search") else ""
        rows = active_rows(cfg.data, app.engine.registry)
        out = []
        for g in GROUP_ORDER + [""]:
            for r in rows:
                if r.group != g and not (g == "" and r.group not in GROUP_ORDER):
                    continue
                label = action_label(i18n, cfg, r.action_id)
                keys = keys_text(i18n, list(r.keys))
                if r.with_trigger:
                    keys = t("shortcut_list.trigger_prefix") + keys
                if needle and needle not in label.lower() and needle not in r.action_id.lower() and needle not in keys.lower():
                    continue
                out.append((r.group, r, label, keys))
        return out

    def text(self) -> str:
        """タブ区切りのプレーンテキスト（コピー・印刷用）。"""
        t = self.app.i18n.t
        lines = [f"{t('shortcut_list.trigger')}\t{keys_text(self.app.i18n, self.app.config.get('trigger.keys'))}"]
        for g, r, label, keys in self.entries():
            kind = t("shortcut_list.kind_trigger" if r.with_trigger else "shortcut_list.kind_global")
            lines.append(f"{t('group.' + g) if g else ''}\t{label}\t{keys}\t{kind}")
        return "\n".join(lines)

    # ---- 構築 ----
    def _build(self) -> None:
        t = self.app.i18n.t
        lay = self.layout() or QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 16); lay.setSpacing(10)
        head = QWidget(); hl = QVBoxLayout(head); hl.setContentsMargins(0, 0, 0, 0); hl.setSpacing(4)
        hl.addWidget(PlainLabel(t("shortcut_list.title"), "title"))
        self.trigger_row = QWidget(); self.trigger_lay = QHBoxLayout(self.trigger_row)
        self.trigger_lay.setContentsMargins(0, 4, 0, 4); self.trigger_lay.setSpacing(10)
        hl.addWidget(self.trigger_row)
        hl.addWidget(PlainLabel(t("shortcut_list.legend"), "muted"))
        lay.addWidget(head)
        bar = QWidget(); h = QHBoxLayout(bar); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(8)
        self.search = QLineEdit(); self.search.setPlaceholderText(t("shortcuts.search")); self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _t: self._schedule())
        self.copy_btn = QPushButton(t("shortcut_list.copy"))
        self.copy_btn.clicked.connect(self._copy)
        h.addWidget(self.search, 1); h.addWidget(self.copy_btn)
        lay.addWidget(bar)
        self.scroll = QScrollArea(); self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.body = QWidget(); self.body.setObjectName("page_body")
        self.col = QVBoxLayout(self.body); self.col.setContentsMargins(0, 0, 0, 0); self.col.setSpacing(10)
        self.scroll.setWidget(self.body)
        lay.addWidget(self.scroll, 1)
        self._fill()

    def _fill(self) -> None:
        t = self.app.i18n.t
        while self.trigger_lay.count():
            it = self.trigger_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self.trigger_lay.addWidget(PlainLabel(t("shortcut_list.trigger")))
        self.trigger_lay.addWidget(KeyCaps(self.app.i18n, list(self.app.config.get("trigger.keys")), big=True))
        self.trigger_lay.addStretch(1)
        self.row_widgets.clear()
        while self.col.count():
            it = self.col.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        cards: dict[str, Card] = {}
        for g, r, label, keys in self.entries():
            card = cards.get(g)
            if card is None:
                card = cards[g] = Card(t("group." + g) if g else "")
                self.col.addWidget(card)
            w = QFrame(); w.setObjectName("shortcut_row"); w.setMinimumHeight(56)
            hh = QHBoxLayout(w); hh.setContentsMargins(4, 3, 4, 3); hh.setSpacing(10)
            demo = MotionDemo(self.app, 80); demo.set_action(r.action_id)
            hh.addWidget(demo)
            w.mark = PlainLabel("")
            w.mark.setFixedWidth(16)
            hh.addWidget(w.mark)
            hh.addWidget(PlainLabel(label), 1)
            hh.addWidget(KeyCaps(self.app.i18n, list(r.keys), prefix=t("shortcut_list.trigger") if r.with_trigger else "",
                                 accent=not r.with_trigger, warn=r.conflict))
            try_btn = QPushButton(t("shortcut_list.try"))
            try_btn.clicked.connect(lambda _c=False, a=r.action_id: self.try_action(a))
            hh.addWidget(try_btn)
            if r.conflict:
                w.setToolTip(t("shortcuts.conflict"))
            self.row_widgets[(r.action_id, r.keys, r.with_trigger)] = w
            card.add(w)
        for c in cards.values():
            c.set_expanded(True)
        if not cards:
            self.col.addWidget(PlainLabel(t("shortcut_list.empty"), "muted"))
        self.col.addStretch(1)

    # ---- 更新 ----
    def _on_changed(self, path: str) -> None:
        if path == "" or path.startswith(_PREFIXES):
            self._schedule()

    def _schedule(self) -> None:
        if not self._pending:
            self._pending = True
            QTimer.singleShot(0, self._refresh)

    def _refresh(self) -> None:
        self._pending = False
        t = self.app.i18n.t
        self.setWindowTitle(t("shortcut_list.title"))
        self.search.setPlaceholderText(t("shortcuts.search"))
        self.copy_btn.setText(t("shortcut_list.copy"))
        if self.practice is not None:
            self.practice.retranslate()
        self._fill()

    # ---- 試す（練習用の窓にだけ実行する） ----
    def _practice_window(self):
        if self.practice is None:
            from ...hello.practice import PracticeWindow
            self.practice = PracticeWindow(self.app)
        p = self.practice
        if not p.isVisible():
            p.place_near(self)
            p.show()
        return p

    def try_action(self, action_id: str) -> bool:
        p = self._practice_window()
        hwnd = p.hwnd()
        if not hwnd:
            return False
        return self.app.engine.run(action_id, hwnd=hwnd)

    def _on_executed(self, action_id: str, _hwnd: int) -> None:
        """実際にキーを押して実行できた行を光らせて ✓ を付ける。"""
        if self.practice is None or not self.practice.isVisible():
            return
        for (aid, _k, _wt), w in list(self.row_widgets.items()):
            if aid != action_id:
                continue
            try:
                w.mark.setText("✓")
                w.setStyleSheet(f"QFrame#shortcut_row {{ border: 1px solid {style.colors()['accent']}; border-radius: 8px; }}")
                QTimer.singleShot(1200, lambda w=w: self._unflash(w))
            except RuntimeError:
                pass

    @staticmethod
    def _unflash(w) -> None:
        try:
            w.setStyleSheet("")
        except RuntimeError:
            pass

    def closeEvent(self, e) -> None:        # noqa: N802
        if self.practice is not None:
            self.practice.hide()
        super().closeEvent(e)

    def hideEvent(self, e) -> None:         # noqa: N802
        if self.practice is not None:
            self.practice.hide()
        super().hideEvent(e)

    def _copy(self) -> None:
        QGuiApplication.clipboard().setText(self.text())
        self.copy_btn.setText(self.app.i18n.t("shortcut_list.copied"))
        QTimer.singleShot(1500, lambda: self.copy_btn.setText(self.app.i18n.t("shortcut_list.copy")))
