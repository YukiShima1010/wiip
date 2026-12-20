"""スタッシュの位置計算。"""
from __future__ import annotations

from dataclasses import dataclass

from .geometry import MonitorInfo, Point, Rect, clamp_rect


def pick_edge(frame: Rect, mon: MonitorInfo, monitors: tuple[MonitorInfo, ...], requested: str | None) -> str | None:
    """隠す端を決める。両側に隣接モニタがあれば None。"""
    def neighbor(side: str) -> bool:
        r = mon.rect
        for o in monitors:
            if o.id == mon.id:
                continue
            if side == "left" and o.rect.right == r.x:
                return True
            if side == "right" and o.rect.x == r.right:
                return True
        return False

    order = [requested] if requested else (
        ["left", "right"] if frame.center.x < mon.work.center.x else ["right", "left"])
    for side in order:
        if not neighbor(side):
            return side
    return None


def hidden_rect(frame: Rect, work: Rect, edge: str, peek: int) -> Rect:
    y = min(max(frame.y, work.y), work.bottom - frame.h)
    x = work.x - frame.w + peek if edge == "left" else work.right - peek
    return Rect(x, y, frame.w, frame.h)


def shown_rect(frame: Rect, work: Rect, edge: str) -> Rect:
    y = min(max(frame.y, work.y), work.bottom - frame.h)
    x = work.x if edge == "left" else work.right - frame.w
    return Rect(x, y, frame.w, frame.h)


def peek_hit(cursor: Point, hidden: Rect, work: Rect, edge: str, peek: int, margin: int) -> bool:
    if edge == "left":
        band = Rect(work.x, hidden.y, peek + margin, hidden.h)
    else:
        band = Rect(work.right - peek - margin, hidden.y, peek + margin, hidden.h)
    return band.contains(cursor)


@dataclass
class StashEntry:
    """スタッシュ中のウィンドウ 1 件。ディスクへ保存するのは先頭の項目だけ。"""
    hwnd: int
    pid: int
    exe: str
    title: str
    original: Rect              # スタッシュ前の枠（物理 px）
    edge: str                   # "left" | "right"
    monitor_device: str = ""
    maximized: bool = False
    restored: bool = False      # 正常終了で元に戻し済み（起動時に再スタッシュするための印）
    hidden: Rect | None = None  # 隠れている時の枠（実行時のみ）
    revealed: bool = False      # 露出中（実行時のみ）

    def to_dict(self) -> dict:
        return {"hwnd": self.hwnd, "pid": self.pid, "exe": self.exe, "title": self.title[:128],
                "original": list(self.original), "edge": self.edge, "monitor_device": self.monitor_device,
                "maximized": self.maximized, "restored": self.restored}

    @staticmethod
    def from_dict(d) -> "StashEntry | None":
        """壊れた/不正な要素は None（読み込み側で捨てる）。"""
        try:
            o = d["original"]
            if len(o) != 4 or d["edge"] not in ("left", "right"):
                return None
            rect = Rect(*(int(v) for v in o))
            if rect.w <= 0 or rect.h <= 0:
                return None
            return StashEntry(int(d["hwnd"]), int(d["pid"]), str(d["exe"])[:260], str(d.get("title", ""))[:128], rect,
                              d["edge"], str(d.get("monitor_device", ""))[:64], bool(d.get("maximized", False)),
                              bool(d.get("restored", False)))
        except (KeyError, TypeError, ValueError):
            return None


def safe_original(rect: Rect, monitors: tuple[MonitorInfo, ...]) -> Rect:
    """元の枠の中心がどのモニタにも無ければ（構成変更後）、主モニタの作業領域内へ収める。"""
    if not monitors:
        return rect
    if any(m.work.contains(rect.center) for m in monitors):
        return rect
    main = next((m for m in monitors if m.primary), monitors[0])
    return clamp_rect(rect, main.work)
