"""言語ページ: 選ぶと即時に切り替わる。"""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QRadioButton, QWidget

from .... import paths
from .base import Page


class LanguagePage(Page):
    title_key = "language"

    def build(self) -> None:
        t, i18n, cfg = self.t, self.app.i18n, self.app.config
        self.note(t("language.hint"))
        entries = [("system", t("language.system"), "")]
        for lang in i18n.available():
            miss = i18n.missing_count(lang["code"])
            notes = [t("language.mt_note")] if lang.get("machine_translated") else []
            if miss:
                notes.append(t("language.missing", n=miss))
            entries.append((lang["code"], lang["name"], " / ".join(notes)))
        self.radios: dict[str, QRadioButton] = {}
        for code, name, sub in entries:
            r = QRadioButton(name)
            self.radios[code] = r
            c = self.add_card(name, sub, r)
            r.setText("")
            c.setCursor(Qt.PointingHandCursor)
            c.mousePressEvent = lambda _e, rb=r: rb.setChecked(True)      # カードのどこを押しても選択
            r.toggled.connect(lambda on, cd=code: on and cfg.set("general.language", cd))
        self.binder.on_change("general.language", self._refresh)
        b = QPushButton(t("language.open_folder"))
        b.clicked.connect(lambda: os.startfile(str(paths.sub("locales"))))
        self.col.addSpacing(8)
        row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(b); h.addStretch(1)
        self.col.addWidget(row)
        self.note(t("language.user_hint"))

    def _refresh(self) -> None:
        cur = self.app.config.get("general.language")
        for code, r in self.radios.items():
            r.blockSignals(True); r.setChecked(code == cur); r.blockSignals(False)
