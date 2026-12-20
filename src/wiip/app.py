"""WiipApp: コンポーネントの組み立て・起動・終了。"""
from __future__ import annotations

import logging
import os
import signal
import sys

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from . import logs
from .config.store import ConfigStore
from .engine.engine import ActionEngine
from .features.base import FeatureManager
from .features.cli_server import CliFeature
from .features.drag_snap import DragSnapFeature
from .features.stash import StashFeature
from .features.simple import CycleFeature, KeybindsFeature, PreviewFeature, RadialMenuFeature, WindowOpsFeature
from .features.trigger import TriggerController
from .i18n.i18n import I18n
from .input.router import KeyRouter
from .input.router_core import build_table
from .platform import console, registry
from .platform.winevents import WinEventHub
from .theme.manager import ThemeManager
from .ui.glass.service import GlassService
from .ui.overlay.preview import PreviewOverlay
from .ui.overlay.radial import RadialOverlay
from .ui.overlay.toast import ToastOverlay
from .ui import style
from .ui.tray import Tray, app_icon
from .update.checker import UpdateChecker

log = logging.getLogger("wiip.app")
_REBUILD_PREFIXES = ("trigger", "features.keybinds", "features.radial_menu.slots", "features.radial_menu.space_action",
                     "custom_actions", "features.cycle", "features.window_ops", "features.stash")


class WiipApp(QObject):
    def __init__(self, qapp: QApplication, debug: bool = False, no_hello: bool = False) -> None:
        super().__init__(qapp)
        self.qapp = qapp
        self.no_hello = no_hello or os.environ.get("WIIP_NO_HELLO") == "1"
        self._windows: list = []
        self.config = ConfigStore(parent=self)
        self.config.load()
        logs.setup("DEBUG" if debug else self.config.get("general.log_level"), console=debug)
        self.i18n = I18n(self)
        self.i18n.set_language(self.config.get("general.language"))
        style.set_language(self.i18n.code)
        self.i18n.language_changed.connect(self._on_language)    # 窓の再構築より先に呼ばれるよう最初に接続する
        self.themes = ThemeManager(self.config, self)
        self.engine = ActionEngine(self.config, self)
        self.router = KeyRouter(self)
        self.glass = GlassService(self.config, self.themes, self)

        self.radial, self.preview, self.toast = RadialOverlay(), PreviewOverlay(), ToastOverlay()
        self._overlays = (self.radial, self.preview, self.toast)
        self.trigger = TriggerController(self.config, self.engine, self.router, self.glass, self.radial, self.preview,
                                         self.i18n, self)
        self.tray = Tray(self.i18n, self)
        self.update = UpdateChecker(self.config, parent=self)
        self.hub = WinEventHub()
        self.stash = StashFeature(self.config, self.engine, self)
        self.drag_snap = DragSnapFeature(self.config, self.engine, self.hub, self.glass, self.preview, self)
        self.cli = CliFeature(self.config, self, self)
        self.features = FeatureManager(self.config, [
            RadialMenuFeature(self.config), PreviewFeature(self.config), KeybindsFeature(self.config),
            WindowOpsFeature(self.config), CycleFeature(self.config), self.stash, self.drag_snap, self.cli], self)
        self.paused = False
        self.settings = None
        self.shortcut_list = None
        self.hello = None
        self.theme_editor = None
        self._quitting = False

        self.themes.current_changed.connect(self._apply_theme)
        self.engine.message.connect(self._on_message)
        self.config.notice.connect(lambda k: self._toast(k, None))
        self.config.changed.connect(self._on_config)
        self.router.set_table(self._table())
        self.tray.toggle_pause.connect(self.toggle_pause)
        self.tray.quit.connect(self.quit)
        self.tray.open_settings.connect(self.show_settings)
        self.tray.show_hello.connect(self.show_hello)
        self.tray.unstash_all.connect(self.stash.unstash_all)
        self.tray.open_update.connect(self.update.open_page)
        self.update.changed.connect(self._sync_update)
        self.update.notify.connect(self._on_update_found)
        self.stash.count_changed.connect(lambda n: self.tray.set_has_stash(n > 0))
        self.features.failed.connect(lambda k: self._toast("error.feature_failed", None))
        qapp.styleHints().colorSchemeChanged.connect(lambda *_: self._sync_os_theme())
        qapp.setWindowIcon(app_icon(self.config.get("general.icon_variant")))
        self._apply_theme(self.themes.current)
        self._sync_os_theme()

    # ---- 起動/終了 ----
    def start(self) -> bool:
        ok = self.router.start()
        if not ok:
            log.error("keyboard hook failed to install")
        self._sync_registry_state()
        self.features.start_all()
        if self.config.get("general.tray"):
            self.tray.show(True)
        console.install(lambda _ev: self.stash.emergency_restore())
        if os.environ.get("WIIP_NO_UPDATE") != "1":
            self.update.start()
        if not self.no_hello and not self.config.get("general.hello_done"):
            QTimer.singleShot(400, lambda: self.show_hello(first_run=True))         # 初回（と既存の環境で未表示）は 1 回だけハローを出す
        self.qapp.aboutToQuit.connect(self.shutdown)
        return ok

    def _sync_registry_state(self) -> None:
        """自動起動・URL スキームは OS 側の実状態に設定を合わせる（登録の有無は OS 側に従う）。
        ただし wiip 自身の登録が古い場所を指していたら、今の実行ファイルに向け直す（exe の移動・ソース版からの乗り換え）。"""
        for name in registry.refresh_commands():
            log.info("%s pointed to an old location; updated to this executable", name)
        for path, actual in (("general.autostart", registry.autostart_enabled()),
                             ("features.cli.url_scheme", registry.url_scheme_registered())):
            if self.config.get(path) != actual:
                log.info("%s differs from registry; following registry (%s)", path, actual)
                self.config.set(path, actual)

    def shutdown(self) -> None:
        """終了処理（何度呼んでもよい）。スタッシュは必ず戻す。"""
        if self._quitting:
            return
        self._quitting = True
        log.info("shutdown")
        try:
            if self.theme_editor is not None:
                self.theme_editor.flush()          # 保留中の編集を必ず書く
            if self.hello is not None:
                self.hello.close_practice()
            self.stash.shutdown()
        finally:
            self.features.stop_all()
            self.hub.stop()
            self.router.stop()
            self.config.save_now()
            self.tray.show(False)

    def quit(self) -> None:
        log.info("quit")
        self.shutdown()
        self.qapp.quit()

    def _on_language(self, code: str) -> None:
        """言語に合わせてフォントの並びを変え、QSS を貼り直す。"""
        style.set_language(code)
        self.qapp.setFont(style.ui_font(13))
        for w in self.windows():
            w.apply_theme()

    # ---- 設定反映 ----
    def _table(self):
        return build_table(self.config.data, self.engine.registry, self.config.get("features.keybinds.enabled"))

    def _on_config(self, path: str) -> None:
        if path == "" or path.startswith(_REBUILD_PREFIXES):
            self.engine.rebuild()
            self.router.set_table(self._table())
        if path in ("", "general.language"):
            self.i18n.set_language(self.config.get("general.language"))
        if path in ("", "general.tray"):
            self.tray.show(self.config.get("general.tray"))
        if path in ("", "general.log_level"):
            logs.set_level(self.config.get("general.log_level"))
        if path == "general.autostart":
            want = self.config.get(path)
            if registry.autostart_enabled() != want and not registry.set_autostart(want):
                self.config.set(path, registry.autostart_enabled())
                self._toast("error.registry_failed", None)
        if path in ("", "general.icon_variant"):
            icon = app_icon(self.config.get("general.icon_variant"))
            self.qapp.setWindowIcon(icon)
            for w in self.windows():
                w.set_app_icon(icon)
        if path == "" or path.startswith("window."):
            for w in self.windows():
                w.apply_window_prefs()

    def _apply_theme(self, theme) -> None:
        for o in self._overlays:
            o.set_theme(theme)
        from .ui import style
        style.set_theme(theme)
        for w in self.windows():
            w.apply_theme(theme)

    def _sync_os_theme(self) -> None:
        self.themes.set_os_state(registry.apps_use_dark(), registry.high_contrast())

    def toggle_pause(self) -> None:
        self.set_paused(not self.paused)

    def set_paused(self, paused: bool) -> None:
        if paused == self.paused:
            return
        self.paused = paused
        self.router.set_paused(paused)
        self.stash.paused = self.drag_snap.paused = paused
        self.tray.set_paused(paused)
        self._toast("notice.paused" if paused else "notice.resumed", None)

    # ---- ガラス窓の管理 ----
    def register_window(self, w) -> None:
        self._windows.append(w)

    def windows(self) -> list:
        """生きている GlassWindow（設定画面・編集窓・一覧など）。"""
        import shiboken6
        self._windows = [w for w in self._windows if shiboken6.isValid(w)]
        return list(self._windows)

    def show_shortcut_list(self) -> None:
        """有効なショートカット一覧（1 つだけ開く）。"""
        if getattr(self, "shortcut_list", None) is None:
            from .ui.settings.dialogs.shortcut_list import ShortcutListDialog
            self.shortcut_list = ShortcutListDialog(self)
        self.shortcut_list.show_and_raise()

    def show_theme_editor(self, theme_id: str) -> None:
        """テーマ編集ウィンドウ（1 つだけ。開いていれば保留分を保存して対象を切り替える）。"""
        if self.theme_editor is None:
            from .ui.theme_editor.window import ThemeEditorWindow
            self.theme_editor = ThemeEditorWindow(self)
        self.theme_editor.open_theme(theme_id)
        self.theme_editor.show_and_raise()

    def show_hello(self, first_run: bool = False) -> None:
        """はじめてのガイド（ハロー）。表示中なら前面へ、閉じていれば最初のステップから。
        first_run=True（初回の自動表示）のときだけ、終わったあとに設定画面を開く。"""
        if self.hello is None:
            from .ui.hello.window import HelloWindow
            self.hello = HelloWindow(self)
            self.hello.first_run = first_run
            self.hello.show_and_raise()
        elif self.hello.isVisible():
            self.hello.show_and_raise()
        else:
            self.hello.first_run = first_run
            self.hello.restart()

    def show_settings(self) -> None:
        if self.settings is None:
            from .ui.settings.window import SettingsWindow
            self.settings = SettingsWindow(self)
        self.settings.show_and_raise()

    # ---- トースト ----
    def _on_message(self, key: str, monitor_id: int) -> None:
        self._toast(key, monitor_id)

    def _sync_update(self) -> None:
        r = self.update.visible()
        self.tray.set_update(r.version if r else None)

    def _on_update_found(self, version: str) -> None:
        self._toast("notice.update_available", None, version=version)

    def _toast(self, key: str, monitor_id: int | None, **params) -> None:
        if not self.config.get("general.toast"):
            log.info("toast suppressed: %s", key)
            return
        scr = QGuiApplication.primaryScreen()
        m = self.engine.screens.by_id(monitor_id) if monitor_id is not None else None
        if m:
            scr = self.engine.screens.qscreen(m)
        backend = self.glass.prepare(scr)
        self.toast.set_snapshot(self.glass.snap); self.toast.style_backend = backend
        self.toast.show_message(self.i18n.t(key, **params), scr.availableGeometry())


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    from .platform import instance
    sys.setswitchinterval(0.001)
    logs.install_qt_handler()
    qapp = QApplication(argv)
    qapp.setQuitOnLastWindowClosed(False)
    qapp.setApplicationName("wiip")
    if not instance.acquire():
        from .ipc import client
        try:        # 既に動いている本体に設定画面を出してもらう
            client.request("show_settings")
        except client.NotRunning:
            print("wiip is already running", flush=True)
        return 0
    app = WiipApp(qapp, debug="--debug" in argv, no_hello="--no-hello" in argv)
    if not app.start():
        print("keyboard hook failed", flush=True)
    # Ctrl+C: Qt のイベントループ中も Python に処理を回して、通常の終了処理を通す
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    wake = QTimer()
    wake.start(200)
    wake.timeout.connect(lambda: None)
    code = qapp.exec()
    app.shutdown()
    return code
