"""スタッシュ: ウィンドウを画面端へ隠し、端にカーソルを置くと出す。取り残しを作らないことが最優先。"""
from __future__ import annotations

import atexit
import logging
import threading
import time

from PySide6.QtCore import QTimer, Signal

from ..core.geometry import Point, Rect
from ..core.stash_model import StashEntry, hidden_rect, peek_hit, pick_edge, shown_rect
from ..platform import inject, windows
from ..platform.monitors import ScreenMap
from . import stash_store
from .base import Feature

log = logging.getLogger("wiip.stash")
TICK_MS = 50
MARGIN = 4          # ピーク帯の左右の余裕（論理 px）


class StashFeature(Feature):
    key = "stash"
    count_changed = Signal(int)

    def __init__(self, config, engine, parent=None) -> None:
        super().__init__(config, parent)
        self.engine = engine
        self.entries: dict[int, StashEntry] = {}
        self.paused = False
        self._lock = threading.Lock()           # emergency_restore（別スレッド）との競合防止
        self._screens = ScreenMap.snapshot()
        self._screens_key = self._sig_of(self._screens)
        self._screens_checked = 0.0
        self._hover: tuple[int, float] | None = None       # (hwnd, 開始時刻)
        self._away: dict[int, float] = {}                  # hwnd -> 枠外に出た時刻
        self._timer = QTimer(self)
        self._timer.setInterval(TICK_MS)
        self._timer.timeout.connect(self._tick)
        engine.stash_requested.connect(self._on_stash)
        engine.unstash_requested.connect(self._on_unstash)
        engine.unstash_all_requested.connect(self.unstash_all)
        atexit.register(self.emergency_restore)

    # ---- 設定 ----
    def _peek(self, mon) -> int:
        return max(2, round(self.config.get("features.stash.peek") * mon.scale))

    def _mon_of(self, e: StashEntry):
        for m in self._screens.monitors():
            if m.device == e.monitor_device:
                return m
        return self._screens.from_point(e.original.center)

    # ---- 開始・停止 ----
    def start(self) -> None:
        self.set_status("running")
        self._resume_from_disk()
        self._sync_timer()

    def stop(self) -> None:
        """機能 OFF / 終了。隠れているものをすべて元へ戻し、記録も消す。"""
        had = bool(self.entries)
        self._restore_all()
        self.entries.clear()
        if had:
            stash_store.save([])
        self._sync_timer()
        self._notify()
        self.set_status("stopped")

    def shutdown(self) -> None:
        """アプリ終了時。戻した上で、再開用に記録を残す（resume_on_start 時）。"""
        if not self.entries:
            return
        keep = self.config.get("features.stash.resume_on_start")
        snapshot = list(self.entries.values())
        self._restore_all()
        if keep:
            for e in snapshot:
                e.restored, e.revealed, e.hidden = True, False, None
            stash_store.save(snapshot)
        else:
            stash_store.save([])
        self.entries.clear()
        self._sync_timer()

    def emergency_restore(self) -> None:
        """どのスレッドからでも呼べる最後の砦（atexit / コンソールの閉じる操作）。"""
        with self._lock:
            live = [e for e in self.entries.values() if not e.restored]
            if not live:
                return
            for e in live:
                e.revealed = False
            stash_store.restore_windows(live, self._screens)

    def on_config_changed(self, path: str) -> None:
        if path in ("", "features.stash.peek"):
            self._reposition_hidden()

    # ---- 起動時の復帰 ----
    def _resume_from_disk(self) -> None:
        loaded = stash_store.load()
        if not loaded:
            return
        resume = self.config.get("features.stash.resume_on_start")
        stale = []
        for e in loaded:
            if not windows.same_window(e.hwnd, e.pid, e.exe):
                continue
            if resume:
                if self._hide(e, e.original):
                    self.entries[e.hwnd] = e
            elif not e.restored:
                stale.append(e)      # 異常終了で隠れたまま残っている → 戻す
        if stale:
            stash_store.restore_windows(stale, self._screens)
        stash_store.save(list(self.entries.values()))
        self._notify()
        log.info("stash resume: %d kept, %d rescued", len(self.entries), len(stale))

    # ---- 操作 ----
    def _on_stash(self, hwnd: int, edge) -> None:
        if self.status != "running":
            return
        e = self.entries.get(hwnd)
        if e is not None:                # 露出中にもう一度 → 隠し直す
            self._rehide(e)
            return
        if windows.is_minimized(hwnd):
            self.engine.message.emit("error.no_target", 0)
            return
        self._screens = ScreenMap.snapshot()
        maximized = windows.is_maximized(hwnd)
        if maximized:
            windows.restore(hwnd)
        frame = windows.frame_rect(hwnd)
        if frame is None:
            return
        mon = self._screens.from_hwnd(hwnd)
        side = pick_edge(frame, mon.info(), self._screens.infos(), edge)
        if side is None:
            if maximized:
                windows.maximize(hwnd)
            self.engine.message.emit("error.stash_no_edge", mon.id)
            return
        entry = StashEntry(hwnd, windows.pid_of(hwnd), windows.exe_name(hwnd), windows.title(hwnd),
                           frame, side, mon.device, maximized)
        if not self._hide(entry, frame):
            self.engine.message.emit("error.place_failed", mon.id)
            return
        with self._lock:
            self.entries[hwnd] = entry
        stash_store.save(list(self.entries.values()))
        self._sync_timer()
        self._notify()

    def _on_unstash(self, hwnd: int) -> None:
        if self.status != "running":
            return
        e = self.entries.get(hwnd)
        if e is not None:
            self._release(e)

    def unstash_all(self) -> None:
        if not self.entries:
            return
        self._restore_all()
        with self._lock:
            self.entries.clear()
        stash_store.save([])
        self._sync_timer()
        self._notify()

    # ---- 移動 ----
    def _hide(self, e: StashEntry, frame: Rect) -> bool:
        mon = self._mon_of(e)
        e.hidden = hidden_rect(frame, mon.work, e.edge, self._peek(mon))
        e.revealed = False
        return windows.place(e.hwnd, e.hidden)

    def _rehide(self, e: StashEntry) -> None:
        frame = windows.frame_rect(e.hwnd) or e.hidden or e.original
        self._hide(e, frame)

    def _reveal(self, e: StashEntry) -> None:
        mon = self._mon_of(e)
        frame = e.hidden or e.original
        windows.place(e.hwnd, shown_rect(frame, mon.work, e.edge))
        e.revealed = True
        self._away.pop(e.hwnd, None)
        inject.release_alt()
        windows.activate(e.hwnd)

    def _release(self, e: StashEntry) -> None:
        """この 1 件を元の枠へ戻して管理から外す。"""
        stash_store.restore_windows([e], self._screens)
        with self._lock:
            self.entries.pop(e.hwnd, None)
        stash_store.save(list(self.entries.values()))
        self._sync_timer()
        self._notify()

    def _restore_all(self) -> None:
        live = list(self.entries.values())
        if live:
            self._screens = ScreenMap.snapshot()
            stash_store.restore_windows(live, self._screens)

    def _reposition_hidden(self) -> None:
        for e in self.entries.values():
            if not e.revealed:
                self._hide(e, e.hidden or e.original)

    # ---- 監視 ----
    def _sync_timer(self) -> None:
        want = bool(self.entries) and self.status == "running"
        if want and not self._timer.isActive():
            self._timer.start()
        elif not want:
            self._timer.stop()
            self._hover = None

    def _notify(self) -> None:
        self.count_changed.emit(len(self.entries))

    def _tick(self) -> None:
        now = time.monotonic()
        if now - self._screens_checked > 1.0:
            self._screens_checked = now
            self._refresh_screens()
        for hwnd in [h for h, e in self.entries.items() if not windows.same_window(h, e.pid, e.exe)]:
            del self.entries[hwnd]               # 閉じられた
            self._notify()
            stash_store.save(list(self.entries.values()))
        if not self.entries:
            self._sync_timer()
            return
        if self.paused:
            return
        p = windows.cursor_pos()
        cursor = Point(p[0], p[1])
        fg = windows.W.hwnd_of(windows.W.user32.GetForegroundWindow())
        self._tick_hide(cursor, fg, now)
        self._tick_reveal(cursor, now)

    def _refresh_screens(self) -> None:
        cur = ScreenMap.snapshot()
        if self._sig_of(cur) != self._screens_key:
            self._screens, self._screens_key = cur, self._sig_of(cur)
            log.info("display changed; repositioning stash")
            self._reposition_hidden()

    @staticmethod
    def _sig_of(sm: ScreenMap):
        return tuple((m.device, m.rect, m.work) for m in sm.monitors())

    def _tick_hide(self, cursor: Point, fg: int, now: float) -> None:
        delay = self.config.get("features.stash.hide_delay_ms") / 1000.0
        for e in list(self.entries.values()):
            if not e.revealed:
                continue
            frame = windows.frame_rect(e.hwnd)
            inside = frame is not None and frame.inset(-8, -8, -8, -8).contains(cursor)
            if fg == e.hwnd or inside:
                self._away.pop(e.hwnd, None)
                continue
            t0 = self._away.setdefault(e.hwnd, now)
            if now - t0 >= delay:
                self._away.pop(e.hwnd, None)
                self._rehide(e)

    def _tick_reveal(self, cursor: Point, now: float) -> None:
        if windows.key_down(windows.W.VK_LBUTTON):      # ドラッグ中（ドラッグスナップ等）は出さない
            self._hover = None
            return
        best: StashEntry | None = None
        for e in self.entries.values():
            if e.revealed or e.hidden is None:
                continue
            mon = self._mon_of(e)
            if not mon.rect.contains(cursor):
                continue
            if peek_hit(cursor, e.hidden, mon.work, e.edge, self._peek(mon), round(MARGIN * mon.scale)):
                if best is None or abs(cursor.y - e.hidden.center.y) < abs(cursor.y - best.hidden.center.y):
                    best = e
        if best is None:
            self._hover = None
            return
        if self._hover is None or self._hover[0] != best.hwnd:
            self._hover = (best.hwnd, now)
        if now - self._hover[1] >= self.config.get("features.stash.reveal_delay_ms") / 1000.0:
            for o in self.entries.values():
                if o.revealed and o.hwnd != best.hwnd and o.edge == best.edge:
                    self._rehide(o)
            self._reveal(best)
            self._hover = None
