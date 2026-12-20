"""サイクル（同じ操作の連続で定義済みリストを巡る）。"""
from __future__ import annotations

from .geometry import Rect


class CycleTracker:
    def __init__(self, reset_ms: int = 1500) -> None:
        self.reset_ms = reset_ms
        self._last: dict[str, tuple[int, int, float]] = {}  # cycle_id → (hwnd, index, time)

    def next_index(self, cycle_id: str, hwnd: int, frame: Rect | None, items_rects: list[Rect | None],
                   now: float, advance: bool = True) -> int:
        """次に適用する項目の index。advance=False なら状態を更新しない（プレビュー用）。"""
        n = len(items_rects)
        last = self._last.get(cycle_id)
        if last and last[0] == hwnd and (now - last[2]) * 1000 <= self.reset_ms:
            idx = (last[1] + 1) % n
        else:
            idx = 0
            if frame is not None:
                for i, r in enumerate(items_rects):
                    if r is not None and frame.near(r):
                        idx = (i + 1) % n
                        break
        if advance:
            self._last[cycle_id] = (hwnd, idx, now)
        return idx
