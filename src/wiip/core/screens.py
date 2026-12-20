"""モニタ間の移動計算。"""
from __future__ import annotations

from .geometry import MonitorInfo, Rect


def next_monitor(monitors: tuple[MonitorInfo, ...], current: MonitorInfo, step: int) -> MonitorInfo:
    ordered = sorted(monitors, key=lambda m: m.id)
    i = next((k for k, m in enumerate(ordered) if m.id == current.id), 0)
    return ordered[(i + step) % len(ordered)]


def monitor_in_direction(monitors: tuple[MonitorInfo, ...], current: MonitorInfo, d: str) -> MonitorInfo | None:
    """中心から見て指定方向にある最寄りのモニタ。無ければ None。"""
    cx, cy = current.rect.center
    best, best_score = None, None
    for m in monitors:
        if m.id == current.id:
            continue
        mx, my = m.rect.center
        dx, dy = mx - cx, my - cy
        main, cross = {"left": (-dx, abs(dy)), "right": (dx, abs(dy)),
                       "up": (-dy, abs(dx)), "down": (dy, abs(dx))}[d]
        if main <= 0:
            continue
        score = main + 2 * cross
        if best_score is None or score < best_score:
            best, best_score = m, score
    return best


def map_frame(frame: Rect, src: Rect, dst: Rect) -> Rect:
    """src 作業領域内の相対位置・比率を保って dst 作業領域へ写す。"""
    sx, sy = dst.w / src.w, dst.h / src.h
    return Rect(round(dst.x + (frame.x - src.x) * sx), round(dst.y + (frame.y - src.y) * sy),
                max(1, round(frame.w * sx)), max(1, round(frame.h * sy)))
