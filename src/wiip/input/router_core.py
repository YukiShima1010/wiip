"""キー入力のルーティング判定（Qt/Win32 非依存の純粋ロジック）。

フックスレッドから同期的に呼ばれ、「そのキーイベントを抑止するか」を返す。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from ..core.keymap import ALL_MODIFIER_VKS, Chord, MODIFIERS, parse_chord, split_binding
from ..core.shortcuts import active_rows

VK_ESC = 0x1B
VK_SPACE = 0x20
_WINALT = MODIFIERS["Win"] | MODIFIERS["Alt"]


@dataclass(frozen=True)
class RouterTable:
    trigger: Chord
    # vk → [(追加修飾グループの集合, action_id)]
    trigger_bindings: dict[int, list[tuple[frozenset, str]]] = field(default_factory=dict)
    global_bindings: dict[int, list[tuple[frozenset, str]]] = field(default_factory=dict)
    repeatable: frozenset[str] = frozenset()
    needs_mask: bool = True


EMPTY = RouterTable(Chord(()))


def build_table(cfg: dict, registry, enable_keybinds: bool = True) -> RouterTable:
    """設定 dict（ConfigStore.data）から RouterTable を作る。"""
    try:
        trig = parse_chord(cfg["trigger"]["keys"])
    except (ValueError, KeyError):
        trig = parse_chord(["Win", "Alt", "LCtrl"])
    tb: dict[int, list] = {}
    gb: dict[int, list] = {}
    rep: set[str] = set()
    if not enable_keybinds:      # 呼び出し側の指定でもバインドを空にする（設定の enabled と同じ扱い）
        cfg = {**cfg, "features": {**cfg["features"], "keybinds": {**cfg["features"]["keybinds"], "enabled": False}}}
    for r in active_rows(cfg, registry):
        sp = split_binding(list(r.keys))
        if sp is None:
            continue
        (tb if r.with_trigger else gb).setdefault(sp[1], []).append((sp[0], r.action_id))
        if registry.get(r.action_id).repeatable:
            rep.add(r.action_id)
    mask = bool(trig.all_vks() & _WINALT)
    return RouterTable(trig, tb, gb, frozenset(rep), mask)


class RouterCore:
    def __init__(self, emit: Callable[..., None]) -> None:
        self.table = EMPTY
        self.emit = emit                   # emit("trigger_down") / ("action", id) / ("cancel") / ("trigger_up", clean) / ("captured", vks)
        self.down: set[int] = set()
        self.active = False
        self.paused = False
        self.capture = False
        self._suppressed: set[int] = set()
        self._other_key = False

    def set_table(self, t: RouterTable) -> None:
        self.table = t           # 参照代入のみ（スレッド安全）

    def reset(self) -> None:
        """押下状態を捨てる（取りこぼし対策）。有効だったトリガーはキャンセル扱い。"""
        self.down.clear(); self._suppressed.clear()
        if self.active:
            self.active = False
            self.emit("cancel")
            self.emit("trigger_up", False)

    @staticmethod
    def _best(entries, down) -> str | None:
        best, n = None, -1
        for mods, aid in entries:
            if all(g & down for g in mods) and len(mods) > n:
                best, n = aid, len(mods)
        return best

    def on_key(self, vk: int, down: bool) -> bool:
        """True なら抑止。"""
        t = self.table
        if self.capture:
            if down:
                self.down.add(vk)
                self.emit("captured", sorted(self.down))
            else:
                self.down.discard(vk)
                if not self.down:
                    self.emit("captured", [])      # 全部離した = 入力確定の合図
            return True
        is_repeat = down and vk in self.down
        if down:
            self.down.add(vk)
        else:
            self.down.discard(vk)
        if not down and vk in self._suppressed:
            self._suppressed.discard(vk)
            self._update_trigger(t)
            return True
        if self.paused:
            return False
        suppress = False
        is_mod = vk in ALL_MODIFIER_VKS
        if down and not is_mod:
            if self.active:
                if vk == VK_ESC:
                    self._suppressed.add(vk)
                    self.emit("cancel")
                    return True
                aid = self._best(t.trigger_bindings.get(vk, ()), self.down)
                if aid is None:
                    self._other_key = True      # OS に届いたキーだけが「他のキー」（抑止したキーは OS に見えない）
                if aid is not None:
                    suppress = True
                    self._suppressed.add(vk)
                    if not is_repeat or aid in t.repeatable:
                        self.emit("action", aid)
            else:
                aid = self._best(t.global_bindings.get(vk, ()), self.down)
                if aid is not None and not (t.trigger.satisfied(self.down)):
                    suppress = True
                    self._suppressed.add(vk)
                    if not is_repeat or aid in t.repeatable:
                        self.emit("action", aid)
        self._update_trigger(t)
        return suppress

    def _update_trigger(self, t: RouterTable) -> None:
        now = (not self.paused) and t.trigger.satisfied(self.down)
        if now and not self.active:
            self.active = True
            self._other_key = False
            self.emit("trigger_down")
        elif not now and self.active:
            self.active = False
            clean = t.needs_mask and not self._other_key
            self.emit("trigger_up", clean)
