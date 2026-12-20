"""「現在有効なショートカット」の判定（純粋ロジック）。ルーターの表・一覧・機能カードが同じ結果を使う。"""
from __future__ import annotations

from dataclasses import dataclass

from .keymap import split_binding

VK_SPACE = 0x20


@dataclass(frozen=True)
class ShortcutRow:
    action_id: str
    keys: tuple[str, ...]
    with_trigger: bool
    group: str
    feature: str | None
    source: str                 # "binding" | "space"
    index: int | None           # bindings 内の位置（source="binding" のとき）
    active: bool
    reason: str | None          # keybinds_off | feature_off | unknown_action | invalid_keys
    conflict: bool


def norm_keys(keys: list[str]) -> tuple:
    """キー列の正規化（順序・重複に依らない比較用）。不正なら空タプル。"""
    sp = split_binding(list(keys))
    return (tuple(sorted(tuple(sorted(g)) for g in sp[0])), sp[1]) if sp else ()


def _reason(cfg: dict, act, norm: tuple, source: str) -> str | None:
    feats = cfg["features"]
    if act is None:
        return "unknown_action"
    if not norm:
        return "invalid_keys"
    if source == "binding" and not feats["keybinds"].get("enabled", True):
        return "keybinds_off"
    if act.feature and not feats.get(act.feature, {}).get("enabled", True):
        return "feature_off"
    return None


def shortcut_rows(cfg: dict, registry) -> list[ShortcutRow]:
    """設定にあるすべての割り当て（無効なものも理由付きで）。Space の配置アクションも含む。"""
    feats = cfg["features"]
    raw: list[tuple] = []   # (action_id, keys, with_trigger, source, index, reason)
    for i, b in enumerate(feats["keybinds"]["bindings"]):
        keys = tuple(b["keys"])
        act = registry.get(b["action"])
        raw.append((b["action"], keys, bool(b["with_trigger"]), "binding", i,
                    _reason(cfg, act, norm_keys(list(keys)), "binding")))
    sp_act = feats["radial_menu"].get("space_action")
    if sp_act:
        taken = any(wt and reason is None and (sp := split_binding(list(k))) is not None and sp[1] == VK_SPACE
                    for _a, k, wt, _s, _i, reason in raw)
        if not taken:
            raw.append((sp_act, ("Space",), True, "space", None,
                        _reason(cfg, registry.get(sp_act), norm_keys(["Space"]), "space")))

    seen: dict[tuple, set[str]] = {}
    for aid, keys, wt, *_ in raw:
        n = norm_keys(list(keys))
        if n:
            seen.setdefault((wt, n), set()).add(aid)

    rows: list[ShortcutRow] = []
    for aid, keys, wt, source, idx, reason in raw:
        act = registry.get(aid)
        n = norm_keys(list(keys))
        rows.append(ShortcutRow(
            action_id=aid, keys=keys, with_trigger=wt, group=act.group if act else "",
            feature=act.feature if act else None, source=source, index=idx, active=reason is None,
            reason=reason, conflict=bool(n) and len(seen.get((wt, n), ())) > 1))
    return rows


def active_rows(cfg: dict, registry) -> list[ShortcutRow]:
    return [r for r in shortcut_rows(cfg, registry) if r.active]


# ---- ハロー用: よく使う割り当て ----
COMMON_ORDER = ("cycle:left", "cycle:right", "top_half", "bottom_half", "maximize", "@space", "undo", "stash")
PRACTICE_ACTIONS = ("cycle:right", "top_half")       # 体験の課題 3 に使う割り当て（この順で最初に有効なもの）


def common_rows(rows: list[ShortcutRow]) -> list[ShortcutRow]:
    """有効な行（active_rows）から、よく使う割り当てを COMMON_ORDER の順に拾う（無効・未割り当ては飛ばす）。"""
    out: list[ShortcutRow] = []
    seen: set[tuple] = set()
    for want in COMMON_ORDER:
        for r in rows:
            hit = (r.source == "space" or (r.with_trigger and r.keys == ("Space",))) if want == "@space" \
                else (r.source == "binding" and r.action_id == want)
            key = (r.action_id, r.keys, r.with_trigger)
            if hit and key not in seen:
                seen.add(key)
                out.append(r)
                break
    return out


def practice_row(rows: list[ShortcutRow]) -> ShortcutRow | None:
    """体験の課題 3（トリガー +〔割り当て〕で配置）に使う行。無ければ None（課題を出さない）。"""
    for want in PRACTICE_ACTIONS:
        for r in rows:
            if r.source == "binding" and r.with_trigger and r.action_id == want:
                return r
    return None


def valid_trigger(names: list[str]) -> bool:
    """トリガーは 2 キー以上で、修飾キーを 1 つ以上含む。"""
    from .keymap import MODIFIERS
    return len(names) >= 2 and any(n in MODIFIERS for n in names)
