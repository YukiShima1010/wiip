"""キー名 ⇔ 仮想キーコード、Chord の正規化・競合検出。"""
from __future__ import annotations

from dataclasses import dataclass

# 修飾キー: 名前 → VK の集合（左右なし名は両方）
VK_LWIN, VK_RWIN = 0x5B, 0x5C
VK_LSHIFT, VK_RSHIFT, VK_LCTRL, VK_RCTRL, VK_LALT, VK_RALT = 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5
VK_SHIFT, VK_CTRL, VK_ALT = 0x10, 0x11, 0x12

MODIFIERS: dict[str, frozenset[int]] = {
    "Win": frozenset({VK_LWIN, VK_RWIN}), "LWin": frozenset({VK_LWIN}), "RWin": frozenset({VK_RWIN}),
    "Alt": frozenset({VK_LALT, VK_RALT}), "LAlt": frozenset({VK_LALT}), "RAlt": frozenset({VK_RALT}),
    "Ctrl": frozenset({VK_LCTRL, VK_RCTRL}), "LCtrl": frozenset({VK_LCTRL}), "RCtrl": frozenset({VK_RCTRL}),
    "Shift": frozenset({VK_LSHIFT, VK_RSHIFT}), "LShift": frozenset({VK_LSHIFT}), "RShift": frozenset({VK_RSHIFT}),
}
ALL_MODIFIER_VKS: frozenset[int] = frozenset().union(*MODIFIERS.values())

_NAMED = {
    "Left": 0x25, "Up": 0x26, "Right": 0x27, "Down": 0x28, "Home": 0x24, "End": 0x23,
    "PageUp": 0x21, "PageDown": 0x22, "Insert": 0x2D, "Delete": 0x2E, "Backspace": 0x08,
    "Enter": 0x0D, "Space": 0x20, "Tab": 0x09, "Esc": 0x1B, "CapsLock": 0x14,
    "Minus": 0xBD, "Equals": 0xBB, "LBracket": 0xDB, "RBracket": 0xDD, "Semicolon": 0xBA,
    "Quote": 0xDE, "Comma": 0xBC, "Period": 0xBE, "Slash": 0xBF, "Backslash": 0xDC, "Backquote": 0xC0,
}
KEYS: dict[str, int] = dict(_NAMED)
KEYS.update({chr(c): c for c in range(0x41, 0x5B)})            # A-Z
KEYS.update({str(n): 0x30 + n for n in range(10)})             # 0-9
KEYS.update({f"F{n}": 0x6F + n for n in range(1, 25)})         # F1-F24
KEYS.update({f"Num{n}": 0x60 + n for n in range(10)})          # Num0-9
VK_TO_NAME: dict[int, str] = {v: k for k, v in KEYS.items()}
for _name, _vks in MODIFIERS.items():
    if len(_vks) == 1:
        VK_TO_NAME[next(iter(_vks))] = _name


@dataclass(frozen=True)
class Chord:
    """groups の各要素は「どれか 1 つ押されていれば満たす」VK の集合。"""
    groups: tuple[frozenset[int], ...]

    def satisfied(self, down: set[int] | frozenset[int]) -> bool:
        return bool(self.groups) and all(g & down for g in self.groups)

    def all_vks(self) -> frozenset[int]:
        return frozenset().union(*self.groups) if self.groups else frozenset()


def key_group(name: str) -> frozenset[int]:
    if name in MODIFIERS:
        return MODIFIERS[name]
    if name in KEYS:
        return frozenset({KEYS[name]})
    raise ValueError(f"unknown key: {name}")


def parse_chord(names: list[str]) -> Chord:
    """キー名のリストから Chord を作る。順序は無関係（正規化済み）。"""
    return Chord(tuple(sorted((key_group(n) for n in names), key=lambda g: sorted(g))))


def is_valid_key_name(name: str) -> bool:
    return name in MODIFIERS or name in KEYS


def split_binding(names: list[str]) -> tuple[frozenset[frozenset[int]], int] | None:
    """バインドのキー列を（追加修飾グループ集合, 一般キー VK）に分ける。一般キーがちょうど 1 つでなければ None。"""
    mods: set[frozenset[int]] = set()
    main: list[int] = []
    for n in names:
        if n in MODIFIERS:
            mods.add(MODIFIERS[n])
        elif n in KEYS:
            main.append(KEYS[n])
        else:
            return None
    if len(main) != 1:
        return None
    return frozenset(mods), main[0]


def find_conflicts(bindings: list[dict]) -> list[tuple[str, str]]:
    """同じ（with_trigger, 修飾, キー）に割り当てられたアクションの組を返す。"""
    seen: dict[tuple, str] = {}
    out: list[tuple[str, str]] = []
    for b in bindings:
        sp = split_binding(list(b.get("keys", [])))
        if sp is None:
            continue
        k = (bool(b.get("with_trigger", True)), sp[0], sp[1])
        if k in seen and seen[k] != b["action"]:
            out.append((seen[k], b["action"]))
        else:
            seen.setdefault(k, b["action"])
    return out


_RESERVED = [
    ({"Win"}, "L"), ({"Win"}, "D"), ({"Win"}, "Tab"), ({"Alt"}, "Tab"), ({"Ctrl", "Alt"}, "Delete"),
    ({"Win"}, "R"), ({"Win"}, "E"), ({"Win"}, "I"), ({"Win"}, "X"), ({"Win", "Ctrl"}, "Left"),
    ({"Win", "Ctrl"}, "Right"),
]


def os_reserved_warning(names: list[str]) -> bool:
    """OS 予約の組み合わせ（Win+L 等）を含むなら True。"""
    mods = {n for n in names if n in ("Win", "LWin", "RWin", "Alt", "LAlt", "RAlt", "Ctrl", "LCtrl", "RCtrl")}
    norm = {m.lstrip("LR") if m[0] in "LR" and m[1:] in ("Win", "Alt", "Ctrl") else m for m in mods}
    mains = [n for n in names if n not in MODIFIERS]
    for rm, rk in _RESERVED:
        if rm <= norm and rk in mains and norm <= rm | {"Shift"}:
            return True
    return False
