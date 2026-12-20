"""情報ページ。"""
from __future__ import annotations

import os
import platform

from PySide6 import __version__ as pyside_version
from PySide6.QtCore import QUrl, qVersion
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .... import APP_ID, AUTHOR, FUNDING_URL, ISSUES_URL, REPO_URL, __version__, paths
from ...tray import app_icon
from ..widgets.basics import PlainLabel
from .base import Page

LICENSES = [("wiip", "MIT"), ("PySide6 / Qt", "LGPLv3"), ("numpy", "BSD-3-Clause")]

BUG_REPORT_URL = ISSUES_URL


def _open(url: str) -> None:
    QDesktopServices.openUrl(QUrl(url))


class AboutPage(Page):
    title_key = "about"

    def _update_card(self) -> None:
        t, u = self.t, self.app.update
        status = PlainLabel("", "muted")
        check = QPushButton(t("about.update_check")); check.clicked.connect(lambda: u.check(manual=True))
        openb = QPushButton(t("about.update_open")); openb.setProperty("role", "accent"); openb.clicked.connect(u.open_page)
        skip = QPushButton(t("about.update_skip")); skip.clicked.connect(u.skip)
        c = self.add_card(t("about.update"), t("about.update_desc"))
        c.add(status)
        bar = QWidget(); h = QHBoxLayout(bar); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(8)
        for w in (check, openb, skip):
            h.addWidget(w)
        h.addStretch(1)
        c.add(bar)
        c.set_expanded(True)

        def refresh() -> None:
            r = u.release
            skipped = r is not None and r.version == self.app.config.get("update.skip_version")
            text = {"checking": t("about.update_checking"), "latest": t("about.update_latest"),
                    "failed": t("about.update_failed"),
                    "available": t("about.update_available", version=r.version) if r else "",
                    }.get(u.state, t("about.update_idle") if self.app.config.get("update.check") else t("about.update_off"))
            status.setText(text + (" " + t("about.update_skipped") if skipped and u.state == "available" else ""))
            check.setEnabled(u.state != "checking")
            openb.setVisible(u.state == "available"); skip.setVisible(u.state == "available" and not skipped)

        self.watch(u.changed, refresh)
        self.watch(self.app.config.changed, lambda p: p in ("", "update.check", "update.skip_version") and refresh())
        refresh()

    def build(self) -> None:
        t = self.t
        head = QWidget()
        h = QHBoxLayout(head); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(16)
        icon = QLabel()
        icon.setPixmap(app_icon(self.app.config.get("general.icon_variant")).pixmap(64, 64))
        h.addWidget(icon)
        self.watch(self.app.config.changed, lambda p: p in ("", "general.icon_variant") and icon.setPixmap(
            app_icon(self.app.config.get("general.icon_variant")).pixmap(64, 64)))
        col = QVBoxLayout(); col.setSpacing(2)
        col.addWidget(PlainLabel(APP_ID, "title"))
        col.addWidget(PlainLabel(t("about.version", version=__version__), "muted"))
        col.addWidget(PlainLabel(t("about.tagline"), "muted"))
        col.addWidget(PlainLabel(t("about.author", author=AUTHOR), "muted"))
        h.addLayout(col, 1)
        self.col.addWidget(head)

        cb = QPushButton(t("about.coffee_open"))
        cb.setProperty("role", "accent")
        cb.clicked.connect(lambda: _open(FUNDING_URL))
        self.add_card(t("about.coffee"), t("about.coffee_desc"), cb)

        c = self.add_card(t("about.runtime"))
        c.row("Python", PlainLabel(platform.python_version(), "muted"))
        c.row("Qt", PlainLabel(qVersion(), "muted"))
        c.row("PySide6", PlainLabel(pyside_version, "muted"))
        c.row("Windows", PlainLabel(f"{platform.version()}", "muted"))

        self._update_card()

        hb = QPushButton(t("about.hello_show"))
        hb.clicked.connect(self.app.show_hello)
        self.add_card(t("about.hello_again"), t("about.hello_again_desc"), hb)

        bb = QPushButton(t("about.bug_report_open"))
        bb.clicked.connect(lambda: _open(BUG_REPORT_URL))
        self.add_card(t("about.bug_report"), t("about.bug_report_desc"), bb)

        rb = QPushButton(t("about.repo_open"))
        rb.clicked.connect(lambda: _open(REPO_URL))
        self.add_card(t("about.repo"), t("about.repo_desc"), rb)

        c = self.add_card(t("about.data_folder"), str(paths.data_dir()))
        b = QPushButton(t("common.open_folder"))
        b.clicked.connect(lambda: os.startfile(str(paths.data_dir())))
        c.row(t("about.data_folder_hint"), b)

        c = self.add_card(t("about.licenses"))
        for name, lic in LICENSES:
            c.row(name, PlainLabel(lic, "muted"))
        self.note(t("about.inspired"))
