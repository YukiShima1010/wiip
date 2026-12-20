"""IPC コマンドの実処理（メインスレッドで実行される）。"""
from __future__ import annotations

import logging

from PySide6.QtCore import QTimer

from .. import __version__
from ..platform import windows
from . import protocol

log = logging.getLogger("wiip.ipc")


class CommandHandler:
    def __init__(self, app) -> None:
        self.app = app

    def __call__(self, cmd: str, args: dict) -> bytes:
        fn = getattr(self, "cmd_" + cmd, None)
        if fn is None:
            return protocol.err("unknown_command", cmd)
        return fn(args)

    # ---- 状態 ----
    def cmd_ping(self, _a) -> bytes:
        return protocol.ok("pong")

    def cmd_status(self, _a) -> bytes:
        a = self.app
        return protocol.ok({
            "version": __version__, "paused": a.paused,
            "features": {k: f.status for k, f in a.features.features.items()},
            "stashed": len(a.stash.entries)})

    def cmd_list(self, a) -> bytes:
        kind = a.get("kind")
        app = self.app
        if kind == "actions":
            return protocol.ok([{"id": x.id, "group": x.group, "feature": x.feature, "url_allowed": x.url_allowed,
                                 "label": app.i18n.t(x.label_key)} for x in app.engine.registry.all()])
        if kind == "keybinds":
            return protocol.ok(app.config.get("features.keybinds.bindings"))
        if kind == "windows":
            out = []
            for h in windows.list_app_windows():
                r = windows.frame_rect(h)
                out.append({"id": h, "title": windows.title(h), "exe": windows.exe_name(h),
                            "rect": list(r) if r else None})
            return protocol.ok(out)
        if kind == "screens":
            app.engine.refresh_screens()
            return protocol.ok([{"id": m.id, "primary": m.primary, "rect": list(m.rect), "work": list(m.work),
                                 "scale": m.scale} for m in app.engine.screens.monitors()])
        return protocol.err("bad_args", "kind must be one of " + ", ".join(protocol.LIST_KINDS))

    # ---- 操作 ----
    def cmd_run(self, a) -> bytes:
        app = self.app
        aid = a.get("action")
        action = app.engine.registry.get(aid) if isinstance(aid, str) else None
        if action is None:
            return protocol.err("unknown_action", str(aid))
        if a.get("source") == "url":
            if not action.url_allowed:
                return protocol.err("forbidden", "this action cannot be run from a URL")
            if not app.config.get("features.cli.url_scheme"):
                return protocol.err("forbidden", "URL scheme is disabled")
        hwnd = a.get("window_id")
        if hwnd is not None and (not isinstance(hwnd, int) or not windows.is_valid(hwnd)):
            return protocol.err("bad_window", "no such window")
        sid = a.get("screen_id")
        if sid is not None and not isinstance(sid, int):
            return protocol.err("bad_args", "screen_id must be an integer")
        if sid is not None:
            app.engine.refresh_screens()
            if app.engine.screens.by_id(sid) is None:
                return protocol.err("bad_screen", "no such screen")
        ok = app.engine.run(aid, hwnd, sid)
        return protocol.ok(True) if ok else protocol.err("failed", "the action could not be applied")

    def cmd_pause(self, _a) -> bytes:
        self.app.set_paused(True)
        return protocol.ok(True)

    def cmd_resume(self, _a) -> bytes:
        self.app.set_paused(False)
        return protocol.ok(True)

    def cmd_show_settings(self, _a) -> bytes:
        QTimer.singleShot(0, self.app.show_settings)
        return protocol.ok(True)

    def cmd_show_hello(self, _a) -> bytes:
        QTimer.singleShot(0, self.app.show_hello)
        return protocol.ok(True)

    def cmd_reload(self, _a) -> bytes:
        self.app.config.reload()
        return protocol.ok(True)

    def cmd_unstash_all(self, _a) -> bytes:
        self.app.stash.unstash_all()
        return protocol.ok(True)

    def cmd_quit(self, _a) -> bytes:
        QTimer.singleShot(50, self.app.quit)       # 応答を返してから終了する
        return protocol.ok(True)
