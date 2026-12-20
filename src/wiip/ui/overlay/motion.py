from __future__ import annotations

from PySide6.QtCore import QEasingCurve

_E = {"linear": QEasingCurve.Linear, "out-cubic": QEasingCurve.OutCubic,
      "out-quint": QEasingCurve.OutQuint, "out-back": QEasingCurve.OutBack}


def easing(name: str) -> QEasingCurve:
    return QEasingCurve(_E.get(name, QEasingCurve.OutCubic))


def duration(theme, enabled: bool, speed: float = 1.0) -> int:
    return int(theme["motion"]["duration_ms"] / max(0.1, speed)) if enabled else 0
