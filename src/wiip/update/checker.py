"""更新の確認を段取りする（別スレッドで問い合わせ、結果は Qt のシグナルで返す）。"""
from __future__ import annotations

import logging
import threading

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices

from .. import __version__
from . import github
from .version import is_newer

log = logging.getLogger("wiip.update")
FIRST_DELAY_MS = 60_000
INTERVAL_MS = 24 * 60 * 60 * 1000


class UpdateChecker(QObject):
    changed = Signal()                 # 状態が変わった（情報ページ・トレイが読み直す）
    notify = Signal(str)               # 新しい版を初めて見つけた（トースト用。版の文字列）
    _done = Signal(object, object, bool)   # (Release|None, エラー文字列|None, 手動か)

    def __init__(self, config, fetch=None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.config = config
        self._fetch = fetch
        self.state = "idle"            # idle / checking / latest / available / failed
        self.release: github.Release | None = None
        self._busy = False
        self._first = QTimer(self); self._first.setSingleShot(True); self._first.timeout.connect(self._auto)
        self._tick = QTimer(self); self._tick.timeout.connect(self._auto)
        self._done.connect(self._finish)

    # ---- 開始 ----
    def start(self) -> None:
        self._first.start(FIRST_DELAY_MS)
        self._tick.start(INTERVAL_MS)

    def _auto(self) -> None:
        if self.config.get("update.check"):
            self.check(manual=False)

    # ---- 確認 ----
    def check(self, manual: bool = True) -> None:
        if self._busy:
            return
        self._busy = True
        self.state = "checking"
        self.changed.emit()
        threading.Thread(target=self._work, args=(manual,), daemon=True, name="wiip-update").start()

    def _work(self, manual: bool) -> None:
        try:
            rel, err = github.latest(self._fetch), None
        except github.UpdateError as e:
            rel, err = None, str(e)
        except Exception as e:                       # 想定外でもアプリを巻き込まない
            rel, err = None, repr(e)
        self._done.emit(rel, err, manual)

    def _finish(self, rel, err, manual: bool) -> None:
        self._busy = False
        if err is not None:
            log.info("update check failed: %s", err)
            self.state = "failed"
            self.release = None
        elif rel is not None and is_newer(rel.version, __version__):
            self.state, self.release = "available", rel
            log.info("update available: %s", rel.version)
        else:
            self.state, self.release = "latest", None
        self.changed.emit()
        r = self.visible()
        if r is not None and self.config.get("update.notified_version") != r.version:
            self.config.set("update.notified_version", r.version)
            self.notify.emit(r.version)

    # ---- 参照 ----
    def visible(self) -> github.Release | None:
        """トースト・トレイに出してよい新版（スキップした版は出さない）。"""
        r = self.release
        if r is None or r.version == self.config.get("update.skip_version"):
            return None
        return r

    def skip(self) -> None:
        if self.release is not None:
            self.config.set("update.skip_version", self.release.version)
            self.changed.emit()

    def open_page(self) -> None:
        if self.release is not None:
            QDesktopServices.openUrl(QUrl(self.release.url))
