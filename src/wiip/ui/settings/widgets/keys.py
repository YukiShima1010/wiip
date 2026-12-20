"""キー入力（キャプチャ）部品と、キー名の表示。"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QTimer, Signal
from PySide6.QtWidgets import QPushButton, QWidget

from ....core.keymap import MODIFIERS, VK_TO_NAME

_GENERIC = {"LWin": "Win", "RWin": "Win", "LAlt": "Alt", "RAlt": "Alt", "LCtrl": "Ctrl", "RCtrl": "Ctrl",
            "LShift": "Shift", "RShift": "Shift"}
_ORDER = ["Win", "LWin", "RWin", "Ctrl", "LCtrl", "RCtrl", "Alt", "LAlt", "RAlt", "Shift", "LShift", "RShift"]
TIMEOUT_MS = 15000


def key_label(i18n, name: str) -> str:
    k = "key." + name
    t = i18n.t(k)
    return name if t == k else t


def keys_text(i18n, names: list[str]) -> str:
    return " + ".join(key_label(i18n, n) for n in names)


def names_from_vks(vks: list[int], mode: str) -> list[str]:
    """押された VK → キー名（修飾→一般キーの順）。mode='binding': 左右を区別しない。'trigger': Ctrl/Shift は左右を保つ。"""
    names: list[str] = []
    for v in vks:
        n = VK_TO_NAME.get(v)
        if n is None:
            continue
        if n in _GENERIC:
            keep = mode == "trigger" and n[1:] in ("Ctrl", "Shift")
            n = n if keep else _GENERIC[n]
        if n not in names:
            names.append(n)
    mods = sorted((n for n in names if n in MODIFIERS), key=_ORDER.index)
    return mods + [n for n in names if n not in MODIFIERS]


class KeyCapture(QPushButton):
    """クリックして押したキーの組み合わせを取り込む。全部離した時点で確定。Esc 単独はキャンセル。"""
    committed = Signal(list)

    def __init__(self, router, i18n, mode: str = "binding", text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.router, self.i18n, self.mode = router, i18n, mode
        self._idle_text = text
        self._peak: list[int] = []
        self.capturing = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.cancel)
        self.clicked.connect(self.start)
        self.setText(text)
        self.destroyed.connect(lambda *_: router.set_capture(False) if self.capturing else None)

    def set_idle_text(self, text: str) -> None:
        self._idle_text = text
        if not self.capturing:
            self.setText(text)

    def start(self) -> None:
        if self.capturing:
            self.cancel()
            return
        self.capturing, self._peak = True, []
        self.setText(self.i18n.t("keycapture.prompt"))
        self.router.captured.connect(self._on_captured)
        self.router.set_capture(True)
        self._timer.start(TIMEOUT_MS)
        self.window().installEventFilter(self)

    def _stop(self) -> None:
        if not self.capturing:
            return
        self.capturing = False
        self._timer.stop()
        try:
            self.router.captured.disconnect(self._on_captured)
        except (RuntimeError, TypeError):
            pass
        self.router.set_capture(False)
        self.window().removeEventFilter(self)
        self.setText(self._idle_text)

    def cancel(self) -> None:
        self._stop()

    def _on_captured(self, vks: list) -> None:
        if not self.capturing:
            return
        if vks:
            if len(vks) >= len(self._peak):
                self._peak = list(vks)
            return
        peak, self._peak = self._peak, []
        names = names_from_vks(peak, self.mode)
        self._stop()
        if names == ["Esc"] or not names:
            return
        self.committed.emit(names)

    def eventFilter(self, obj, ev) -> bool:       # noqa: N802  ウィンドウが非アクティブになったら必ず解除
        if ev.type() in (QEvent.WindowDeactivate, QEvent.Hide, QEvent.Close):
            self.cancel()
        return False

    def focusOutEvent(self, e) -> None:           # noqa: N802
        self.cancel()
        super().focusOutEvent(e)

    def hideEvent(self, e) -> None:               # noqa: N802
        self.cancel()
        super().hideEvent(e)
