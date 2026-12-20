"""ActionEngine: アクションの解決と実行（プレビューと同じ resolve を使う）。"""
from __future__ import annotations

import logging
import time

from PySide6.QtCore import QObject, Signal

from ..core.actions import ActionRegistry, Kind
from ..core.cycle import CycleTracker
from ..core.focus import pick
from ..core.geometry import Rect
from ..core.history import WindowHistory
from ..core.resolve import Context, Plan, resolve
from ..platform import inject, windows
from ..platform.monitors import ScreenMap

log = logging.getLogger("wiip.engine")


class ActionEngine(QObject):
    message = Signal(str, int)                # i18n キー, 表示先モニタ id
    executed = Signal(str, int)               # 実行に成功したアクション id, hwnd
    stash_requested = Signal(int, object)     # hwnd, edge
    unstash_requested = Signal(int)
    unstash_all_requested = Signal()

    def __init__(self, config, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.config = config
        self.history = WindowHistory()
        self.cycles = CycleTracker()
        self.screens = ScreenMap.snapshot()
        self.registry = ActionRegistry()
        self.rebuild()
        config.changed.connect(lambda p: self.rebuild() if p == "" or p.startswith(("custom_actions", "features.cycle")) else None)

    def rebuild(self) -> None:
        self.registry = ActionRegistry(self.config.get("custom_actions"), self.config.get("features.cycle.cycles"))
        self.cycles.reset_ms = self.config.get("features.cycle.reset_ms")

    def refresh_screens(self) -> None:
        self.screens = ScreenMap.snapshot()

    # ---- 対象の検証 ----
    def _excluded(self, hwnd: int) -> bool:
        ex = {e.lower() for e in self.config.get("general.excluded_apps")}
        return bool(ex) and windows.exe_name(hwnd).lower() in ex

    def target_error(self, hwnd: int | None) -> str | None:
        if hwnd is None or not windows.is_valid(hwnd):
            return "error.no_target"
        if self._excluded(hwnd):
            return "error.excluded"
        if windows.is_hung(hwnd):
            return "error.hung_window"
        if windows.is_elevated_window(hwnd):
            return "error.elevated_window"
        return None

    def _feature_on(self, action) -> bool:
        return not action.feature or self.config.get(f"features.{action.feature}.enabled")

    # ---- Context ----
    def build_context(self, hwnd: int, screen_id: int | None = None) -> Context | None:
        frame = windows.frame_rect(hwnd)
        if frame is None:
            return None
        mon = self.screens.from_hwnd(hwnd)
        c = self.config
        return Context(
            hwnd=hwnd, frame=frame, monitor=mon.info(), monitors=self.screens.infos(),
            outer_padding=c.get("layout.outer_padding"), inner_padding=c.get("layout.inner_padding"),
            almost_ratio=c.get("layout.almost_maximize_ratio"),
            move_step=c.get("features.window_ops.move_step"), resize_step=c.get("features.window_ops.resize_step"),
            initial=self.history.initial(hwnd), previous=self.history.previous(hwnd),
            is_maximized=windows.is_maximized(hwnd), cycle_items=dict(self.registry.cycles))

    def _focus_pick(self, ctx: Context):
        def f(direction: str):
            cands = []
            for h in windows.list_app_windows():
                if h == ctx.hwnd or self._excluded(h):
                    continue
                r = windows.frame_rect(h)
                if r:
                    cands.append((h, r))
            return pick(ctx.frame, cands, direction)
        return f

    def plan_for(self, action_id: str, hwnd: int, advance: bool, screen_id: int | None = None) -> Plan | None:
        action = self.registry.get(action_id)
        if action is None or not self._feature_on(action):
            return Plan("noop", reason="error.no_action")
        ctx = self.build_context(hwnd, screen_id)
        if ctx is None:
            return None
        if action.kind is Kind.CYCLE:
            items = ctx.cycle_items.get(action.params["cycle"], [])
            idx = 0
            if self.config.get("features.cycle.enabled") and items:
                rects = []
                for i in items:
                    sub = self.registry.get(i)
                    pl = resolve(sub, ctx, self.registry.get, None) if sub else None
                    rects.append(pl.rect if pl and pl.op in ("place", "maximize") else None)
                idx = self.cycles.next_index(action.params["cycle"], hwnd, ctx.frame, rects, time.monotonic(), advance)
            ctx = Context(**{**ctx.__dict__, "cycle_index": idx})
        return resolve(action, ctx, self.registry.get, self._focus_pick(ctx))

    # ---- 公開 API ----
    def preview(self, action_id: str | None, hwnd: int | None) -> Plan | None:
        """副作用なしで結果の Plan を返す（プレビュー用）。"""
        if not action_id or hwnd is None or not windows.is_valid(hwnd):
            return None
        p = self.plan_for(action_id, hwnd, advance=False)
        return p if p and p.op in ("place", "maximize") else None

    def run(self, action_id: str, hwnd: int | None = None, screen_id: int | None = None) -> bool:
        if hwnd is None:
            hwnd = windows.foreground_window()
        mon_id = self.screens.from_hwnd(hwnd).id if hwnd and windows.is_valid(hwnd) else 0
        action = self.registry.get(action_id)
        if action and action.kind in (Kind.UNSTASH_ALL,):
            self.unstash_all_requested.emit()
            return True
        err = self.target_error(hwnd)
        log.debug("run %s hwnd=%s error=%s", action_id, hwnd, err)
        if err:
            self.message.emit(err, mon_id)
            return False
        try:
            self.refresh_screens()
            if screen_id is not None and (dst := self.screens.by_id(screen_id)):
                windows.place(hwnd, _fit_into(windows.frame_rect(hwnd), dst.work))
            plan = self.plan_for(action_id, hwnd, advance=True, screen_id=screen_id)
            if plan is None:
                self.message.emit("error.no_target", mon_id)
                return False
            ok = self._execute(plan, hwnd, mon_id)
            log.info("run %s -> %s (%s)", action_id, plan.op, "ok" if ok else "failed")
            if ok:
                self.executed.emit(action_id, hwnd)
            return ok
        except Exception:
            log.exception("run %s failed", action_id)
            self.message.emit("error.place_failed", mon_id)
            return False

    def _execute(self, plan: Plan, hwnd: int, mon_id: int) -> bool:
        op = plan.op
        if op == "noop":
            if plan.reason:
                self.message.emit(plan.reason, mon_id)
            return False
        before = windows.frame_rect(hwnd)
        if op == "place":
            ok = windows.place(hwnd, plan.rect)
            if ok and before:
                self.history.record(hwnd, before)
            elif not ok:
                self.message.emit("error.place_failed", mon_id)
            return ok
        if op == "maximize":
            if before:
                self.history.record(hwnd, before)
            if plan.monitor_id is not None and plan.rect:
                windows.place(hwnd, plan.rect)
            ok = windows.maximize(hwnd)
            if not ok:
                self.message.emit("error.place_failed", mon_id)
            return ok
        if op == "minimize":
            windows.minimize(hwnd); return True
        if op == "close":
            windows.close(hwnd); return True
        if op == "minimize_others":
            mon = self.screens.from_hwnd(hwnd)
            for h in windows.list_app_windows():
                if h != hwnd and self.screens.from_hwnd(h).id == mon.id:
                    windows.minimize(h)
            return True
        if op == "focus":
            inject.release_alt()
            ok = windows.activate(plan.target_hwnd)
            if not ok:
                self.message.emit("error.place_failed", mon_id)
            return ok
        if op == "stash":
            self.stash_requested.emit(hwnd, plan.edge); return True
        if op == "unstash":
            self.unstash_requested.emit(hwnd); return True
        return False


def _fit_into(frame: Rect | None, work: Rect) -> Rect:
    from ..core.geometry import clamp_rect
    f = frame or Rect(work.x, work.y, work.w // 2, work.h // 2)
    return clamp_rect(Rect(work.x + 40, work.y + 40, f.w, f.h), work)
