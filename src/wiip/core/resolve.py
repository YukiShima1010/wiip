"""Action + Context → Plan（純粋関数。プレビューと実行で共通）。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from .actions import Action, Kind
from .geometry import MonitorInfo, Rect, clamp_rect
from .padding import grid_rect
from .screens import map_frame, monitor_in_direction, next_monitor

MIN_W, MIN_H = 200, 120

Op = Literal["place", "maximize", "minimize", "close", "minimize_others", "focus",
             "stash", "unstash", "unstash_all", "noop"]


@dataclass(frozen=True)
class Context:
    hwnd: int
    frame: Rect
    monitor: MonitorInfo
    monitors: tuple[MonitorInfo, ...]
    outer_padding: int = 0          # 論理 px（scale を掛けて使う）
    inner_padding: int = 0
    almost_ratio: float = 0.9
    move_step: int = 40
    resize_step: int = 40
    initial: Rect | None = None
    previous: Rect | None = None
    is_maximized: bool = False
    cycle_items: dict[str, list[str]] = field(default_factory=dict)
    cycle_index: int | None = None  # CycleTracker が決めた項目（resolve 側では参照のみ）


@dataclass(frozen=True)
class Plan:
    op: Op
    rect: Rect | None = None
    target_hwnd: int | None = None
    edge: str | None = None
    monitor_id: int | None = None
    reason: str | None = None


def noop(reason: str) -> Plan:
    return Plan("noop", reason=reason)


def resolve(action: Action, ctx: Context, lookup=None, focus_pick=None) -> Plan:
    """lookup(action_id)->Action は CYCLE 展開用。focus_pick(dir)->hwnd|None は FOCUS_DIR 用。"""
    m, work, sc = ctx.monitor, ctx.monitor.work, ctx.monitor.scale
    k, p = action.kind, action.params
    outer, inner = round(ctx.outer_padding * sc), round(ctx.inner_padding * sc)

    if k is Kind.GRID:
        return Plan("place", grid_rect(work, p["rect"], outer, inner))
    if k is Kind.MAXIMIZE:
        return Plan("maximize", work)
    if k is Kind.ALMOST_MAXIMIZE:
        w, h = round(work.w * ctx.almost_ratio), round(work.h * ctx.almost_ratio)
        return Plan("place", Rect(work.x + (work.w - w) // 2, work.y + (work.h - h) // 2, w, h))
    if k is Kind.CENTER:
        f = clamp_rect(ctx.frame, work)
        return Plan("place", Rect(work.x + (work.w - f.w) // 2, work.y + (work.h - f.h) // 2, f.w, f.h))
    if k is Kind.INITIAL_FRAME:
        return Plan("place", ctx.initial) if ctx.initial else noop("error.no_history")
    if k is Kind.UNDO:
        return Plan("place", ctx.previous) if ctx.previous else noop("error.no_history")
    if k is Kind.MINIMIZE:
        return Plan("minimize")
    if k is Kind.CLOSE:
        return Plan("close")
    if k is Kind.MINIMIZE_OTHERS:
        return Plan("minimize_others")
    if k in (Kind.SCREEN_NEXT, Kind.SCREEN_PREV, Kind.SCREEN_DIR):
        if len(ctx.monitors) < 2:
            return noop("error.single_screen")
        if k is Kind.SCREEN_DIR:
            dst = monitor_in_direction(ctx.monitors, m, p["dir"])
        else:
            dst = next_monitor(ctx.monitors, m, 1 if k is Kind.SCREEN_NEXT else -1)
        if dst is None:
            return noop("error.no_screen_there")
        if ctx.is_maximized:
            return Plan("maximize", dst.work, monitor_id=dst.id)
        r = clamp_rect(map_frame(ctx.frame, work, dst.work), dst.work)
        return Plan("place", r, monitor_id=dst.id)
    if k is Kind.RESIZE:
        s = ctx.resize_step * sc * p["sign"]
        r = Rect(round(ctx.frame.x - s), round(ctx.frame.y - s), round(ctx.frame.w + 2 * s), round(ctx.frame.h + 2 * s))
        return Plan("place", _limit(r, work))
    if k is Kind.EDGE:
        s, e, f = round(ctx.resize_step * sc * p["sign"]), p["edge"], ctx.frame
        r = {"left": Rect(f.x - s, f.y, f.w + s, f.h), "right": Rect(f.x, f.y, f.w + s, f.h),
             "top": Rect(f.x, f.y - s, f.w, f.h + s), "bottom": Rect(f.x, f.y, f.w, f.h + s)}[e]
        return Plan("place", _limit(r, work, keep=e))
    if k is Kind.MOVE:
        s, f = round(ctx.move_step * sc), ctx.frame
        dx, dy = {"left": (-s, 0), "right": (s, 0), "up": (0, -s), "down": (0, s)}[p["dir"]]
        return Plan("place", clamp_rect(Rect(f.x + dx, f.y + dy, f.w, f.h), work))
    if k is Kind.FOCUS_DIR:
        t = focus_pick(p["dir"]) if focus_pick else None
        return Plan("focus", target_hwnd=t) if t else noop("error.no_window_there")
    if k is Kind.STASH:
        return Plan("stash", edge=p.get("edge"))
    if k is Kind.UNSTASH:
        return Plan("unstash")
    if k is Kind.UNSTASH_ALL:
        return Plan("unstash_all")
    if k is Kind.CUSTOM:
        x, y, w, h = p["rect"]
        if p["unit"] == "fraction":
            return Plan("place", grid_rect(work, (x, y, w, h), outer, inner))
        pw, ph = round(w * sc), round(h * sc)
        if p.get("anchor") == "center":
            r = Rect(work.x + (work.w - pw) // 2, work.y + (work.h - ph) // 2, pw, ph)
        else:
            r = Rect(work.x + round(x * sc), work.y + round(y * sc), pw, ph)
        return Plan("place", clamp_rect(r, work))
    if k is Kind.CYCLE:
        items = ctx.cycle_items.get(p["cycle"], [])
        idx = ctx.cycle_index or 0
        if not items or lookup is None:
            return noop("error.no_action")
        inner_action = lookup(items[idx % len(items)])
        if inner_action is None or inner_action.kind is Kind.CYCLE:
            return noop("error.no_action")
        return resolve(inner_action, ctx, lookup, focus_pick)
    return noop("error.no_action")


def _limit(r: Rect, work: Rect, keep: str | None = None) -> Rect:
    """最小サイズと作業領域に収める。keep は縮小時に固定する辺（未使用なら左上基準）。"""
    w, h = max(MIN_W, min(r.w, work.w)), max(MIN_H, min(r.h, work.h))
    x, y = r.x, r.y
    if keep == "left":
        x = r.right - w
    if keep == "top":
        y = r.bottom - h
    return clamp_rect(Rect(x, y, w, h), work)
