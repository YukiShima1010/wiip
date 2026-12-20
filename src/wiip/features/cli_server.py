"""CLI / URL スキーム用の IPC サーバーの ON/OFF と、URL スキーム登録の同期。"""
from __future__ import annotations

import logging

from ..ipc.handler import CommandHandler
from ..ipc.server import IpcServer
from ..platform import registry
from .base import Feature

log = logging.getLogger("wiip.cli")


class CliFeature(Feature):
    key = "cli"

    def __init__(self, config, app, parent=None) -> None:
        super().__init__(config, parent)
        self.server = IpcServer(CommandHandler(app), self)

    def start(self) -> None:
        if not self.server.start():
            raise RuntimeError("ipc server failed to start")
        self.set_status("running")

    def stop(self) -> None:
        self.server.stop()
        self.set_status("stopped")

    def on_config_changed(self, path: str) -> None:
        """URL スキームの登録/解除はユーザーがトグルを操作した時だけ行う。"""
        if path == "features.cli.url_scheme":
            want = self.config.get(path)
            if registry.url_scheme_registered() != want and not registry.set_url_scheme(want):
                self.config.set(path, registry.url_scheme_registered())
                self.config.notice.emit("error.registry_failed")
