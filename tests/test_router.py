from wiip.config.defaults import CONFIG_SCHEMA
from wiip.config.schema import defaults
from wiip.core.actions import ActionRegistry
from wiip.input.router_core import RouterCore, build_table

LWIN, LALT, LCTRL = 0x5B, 0xA4, 0xA2
LEFT, H, ESC, SPACE, ENTER = 0x25, 0x48, 0x1B, 0x20, 0x0D


def make(cfg=None):
    cfg = cfg or defaults(CONFIG_SCHEMA)
    events = []
    r = RouterCore(lambda *a: events.append(a))
    r.set_table(build_table(cfg, ActionRegistry(cfg["custom_actions"], cfg["features"]["cycle"]["cycles"])))
    return r, events, cfg


def press_trigger(r):
    for vk in (LWIN, LALT, LCTRL):
        assert r.on_key(vk, True) is False


def test_trigger_down_up_and_mask():
    r, ev, _ = make()
    press_trigger(r)
    assert ev == [("trigger_down",)]
    r.on_key(LCTRL, False)
    assert ev[-1] == ("trigger_up", True)      # 他キー無し → マスク必要


def test_binding_suppressed_including_keyup_and_no_mask():
    r, ev, _ = make()
    press_trigger(r)
    assert r.on_key(LEFT, True) is True
    assert ("action", "cycle:left") in ev
    assert r.on_key(LEFT, False) is True       # keyup も抑止
    r.on_key(LWIN, False)
    assert ev[-1] == ("trigger_up", True)      # 抑止したキーは OS に見えない → マスク必要
    assert r.on_key(LEFT, True) is False       # トリガー外では通す


def test_unbound_key_passes_and_esc_cancels():
    r, ev, _ = make()
    press_trigger(r)
    assert r.on_key(0x58, True) is False                  # 未割当キー(X)は通す
    r.on_key(0x58, False)
    r.on_key(LCTRL, False)
    assert ev[-1] == ("trigger_up", False)                # OS に届いたキーがあるのでマスク不要
    press_trigger(r)
    assert r.on_key(ESC, True) is True and ("cancel",) in ev


def test_space_is_bound_from_radial_space_action():
    r, ev, _ = make()
    press_trigger(r)
    assert r.on_key(SPACE, True) is True and ("action", "maximize") in ev


def test_repeat_only_for_repeatable():
    r, ev, _ = make()
    press_trigger(r)
    r.on_key(LEFT, True); r.on_key(LEFT, True)
    assert [e for e in ev if e[0] == "action"].count(("action", "cycle:left")) == 1
    r.on_key(LEFT, False)


def test_global_binding_and_pause():
    cfg = defaults(CONFIG_SCHEMA)
    cfg["features"]["keybinds"]["bindings"].append({"action": "maximize", "keys": ["Ctrl", "Alt", "Enter"], "with_trigger": False})
    r, ev, _ = make(cfg)
    r.on_key(LCTRL, True); r.on_key(LALT, True)
    assert r.on_key(ENTER, True) is True and ("action", "maximize") in ev
    r.on_key(ENTER, False); r.on_key(LALT, False); r.on_key(LCTRL, False)
    r.paused = True
    r.on_key(LCTRL, True); r.on_key(LALT, True)
    assert r.on_key(ENTER, True) is False


def test_capture_mode_suppresses_all():
    r, ev, _ = make()
    r.capture = True
    assert r.on_key(0x41, True) is True
    assert ev[-1] == ("captured", [0x41])


def test_reset_cancels_active():
    r, ev, _ = make()
    press_trigger(r)
    r.reset()
    assert ("cancel",) in ev and ev[-1] == ("trigger_up", False) and not r.active


def test_disabled_feature_binding_dropped():
    cfg = defaults(CONFIG_SCHEMA)
    cfg["features"]["stash"]["enabled"] = False
    r, ev, _ = make(cfg)
    press_trigger(r)
    assert r.on_key(H, True) is False     # stash は無効 → バインドされない
