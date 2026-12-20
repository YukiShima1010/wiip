"""トレイアイコンとメニュー。"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .. import paths
from ..platform import registry


def app_icon(variant: str) -> QIcon:
    f = paths.resource_dir() / "icons" / f"{variant}.ico"
    if not f.exists():
        f = paths.resource_dir() / "icons" / "sky.ico"
    return QIcon(str(f))


def tray_icon() -> QIcon:
    name = "tray-black" if registry.system_uses_light() else "tray-white"
    return QIcon(str(paths.resource_dir() / "icons" / f"{name}.ico"))


class Tray(QObject):
    open_settings = Signal()
    show_hello = Signal()
    toggle_pause = Signal()
    unstash_all = Signal()
    open_update = Signal()
    quit = Signal()

    def __init__(self, i18n, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.i18n = i18n
        self.paused = False
        self.has_stash = False
        self.update_version: str | None = None
        self.icon = QSystemTrayIcon(tray_icon())
        self.menu = QMenu()
        self.a_pause = QAction(self.menu); self.a_settings = QAction(self.menu)
        self.a_unstash = QAction(self.menu); self.a_quit = QAction(self.menu); self.a_hello = QAction(self.menu)
        self.a_update = QAction(self.menu)
        for a in (self.a_update, self.a_pause, self.a_settings, self.a_hello, self.a_unstash):
            self.menu.addAction(a)
        self.menu.addSeparator(); self.menu.addAction(self.a_quit)
        self.a_pause.triggered.connect(self.toggle_pause)
        self.a_settings.triggered.connect(self.open_settings)
        self.a_hello.triggered.connect(self.show_hello)
        self.a_unstash.triggered.connect(self.unstash_all)
        self.a_update.triggered.connect(self.open_update)
        self.a_quit.triggered.connect(self.quit)
        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(lambda r: self.open_settings.emit() if r == QSystemTrayIcon.Trigger else None)
        i18n.language_changed.connect(lambda _c: self.retranslate())
        self.retranslate()

    def retranslate(self) -> None:
        t = self.i18n.t
        self.a_pause.setText(t("tray.resume") if self.paused else t("tray.pause"))
        self.a_settings.setText(t("tray.settings"))
        self.a_hello.setText(t("tray.hello"))
        self.a_unstash.setText(t("tray.unstash_all")); self.a_unstash.setVisible(self.has_stash)
        self.a_update.setVisible(self.update_version is not None)
        if self.update_version is not None:
            self.a_update.setText(t("tray.update", version=self.update_version))
        self.a_quit.setText(t("tray.quit"))
        self.icon.setToolTip(t("tray.tooltip"))

    def set_paused(self, p: bool) -> None:
        self.paused = p
        self.retranslate()

    def set_update(self, version: str | None) -> None:
        self.update_version = version
        self.retranslate()

    def set_has_stash(self, v: bool) -> None:
        self.has_stash = v
        self.retranslate()

    def show(self, on: bool = True) -> None:
        self.icon.setVisible(on)
