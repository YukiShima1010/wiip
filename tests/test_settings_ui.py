"""設定画面（P3）: 全ページの構築、言語/テーマ切替、機能トグル、ショートカット編集、キー入力、テーマ編集・取込、サイクル/カスタム配置。"""
import json
import sys

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox


@pytest.fixture
def app(monkeypatch):
    qa = QApplication.instance() or QApplication([])
    from wiip.app import WiipApp
    a = WiipApp(qa)
    a.errors = []
    sys.excepthook = lambda t, v, tb: a.errors.append(v)       # Qt スロット内の例外を拾う
    a.show_settings()
    pump(qa)
    yield a
    a.shutdown()
    assert not a.errors, a.errors


def pump(qa=None, n=6):
    qa = qa or QApplication.instance()
    for _ in range(n):
        qa.processEvents()
    QTimer.singleShot(0, lambda: None)
    qa.processEvents()


def yes(monkeypatch):
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)


def test_pages_build_for_all_languages_and_themes(app):
    w = app.settings
    assert [type(p).__name__ for p in w.pages] == ["ThemePage", "FeaturesPage", "ShortcutsPage", "LanguagePage",
                                                    "GeneralPage", "AboutPage"]
    for lang in ("en", "ja", "system"):
        app.config.set("general.language", lang)
        pump()
        for th in app.themes.all():
            app.config.set("theme.id", th.id)
            pump()
            assert w.stack.count() == 6
    app.config.set("general.language", "en")
    pump()
    assert w.pages[0].findChildren(type(w.pages[0].col.itemAt(0).widget()))[0].text() == "Theme"


def test_language_switch_is_immediate(app):
    app.config.set("general.language", "ja"); pump()
    assert app.settings.pages[1].col.itemAt(0).widget().text() == "機能"
    app.config.set("general.language", "en"); pump()
    assert app.settings.pages[1].col.itemAt(0).widget().text() == "Features"
    assert app.i18n.code == "en"


def test_ui_keys_exist_in_both_locales():
    import glob, re
    from wiip.i18n.i18n import load_locale
    from wiip import paths
    ja = load_locale(paths.resource_dir() / "locales" / "ja.json")[1]
    en = load_locale(paths.resource_dir() / "locales" / "en.json")[1]
    assert set(ja) == set(en)
    used = set()
    for f in glob.glob(str(paths.resource_dir().parent / "ui" / "**" / "*.py"), recursive=True):
        used |= {m for m in re.findall(r'\bt\(\s*"([a-zA-Z0-9_.]*[a-zA-Z0-9_])"', open(f, encoding="utf-8").read())}
    assert sorted(k for k in used if k not in en) == []
    # 動的に組み立てるキー
    from wiip.theme.model import THEME_SCHEMA
    for sec in ("glass", "radial", "preview", "ui", "motion"):
        assert f"theme_editor.section.{sec}" in en
        for key in THEME_SCHEMA[sec]:
            assert f"theme_editor.{sec}.{key}" in en, (sec, key)
    from wiip.core.actions import BUILTIN
    for a in BUILTIN.values():
        assert a.label_key in en and f"group.{a.group}" in en, a.id
    for f in ("radial_menu", "preview", "keybinds", "window_ops", "cycle", "stash", "drag_snap", "cli"):
        assert f"feature.{f}" in en and f"features.desc.{f}" in en
    for s in ("stopped", "running", "waiting", "failed"):
        assert f"status.{s}" in en
    for code in ("too_large", "invalid_json", "invalid_structure", "too_new", "unreadable"):
        assert f"theme.error.{code}" in en


def test_feature_toggles_start_and_stop_without_restart(app):
    app.features.start_all()
    f = app.features.features
    assert f["stash"].status == "running" and f["cli"].status == "stopped"
    for key in ("stash", "cli", "drag_snap", "radial_menu"):
        app.config.set(f"features.{key}.enabled", False)
        assert f[key].status == "stopped", key
        app.config.set(f"features.{key}.enabled", True)
        assert f[key].status in ("running", "waiting"), key
    pump()


def test_shortcuts_add_remove_conflict_and_reset(app, monkeypatch):
    yes(monkeypatch)
    page = app.settings.pages[2]
    cfg = app.config
    n0 = len(cfg.get("features.keybinds.bindings"))
    page.global_mode.setCurrentIndex(1)                      # グローバル
    page._add_binding("left_half", ["Ctrl", "Alt", "Left"])
    b = cfg.get("features.keybinds.bindings")
    assert len(b) == n0 + 1 and b[-1] == {"action": "left_half", "keys": ["Ctrl", "Alt", "Left"], "with_trigger": False}
    page._add_binding("left_half", ["Left"])                  # グローバルに修飾なしは不可
    assert len(cfg.get("features.keybinds.bindings")) == n0 + 1 and page.msg.text()
    page._add_binding("left_half", ["Ctrl", "A", "B"])       # 通常キーが 2 つは不可
    assert len(cfg.get("features.keybinds.bindings")) == n0 + 1
    page._add_binding("maximize", ["Ctrl", "Alt", "Left"])    # 競合は許可して警告
    assert len(cfg.get("features.keybinds.bindings")) == n0 + 2 and "同じキー" in page.msg.text() or page.msg.text()
    page._remove_binding(n0 + 1); page._remove_binding(n0)
    assert len(cfg.get("features.keybinds.bindings")) == n0
    page._remove_binding(0)
    page._reset_bindings()
    assert len(cfg.get("features.keybinds.bindings")) == n0
    pump()
    # ルーターの表も更新される
    assert app.router.core.table.trigger_bindings


def feed(router, *vks_down, release=True):
    for v in vks_down:
        router.core.on_key(v, True)
    if release:
        for v in reversed(vks_down):
            router.core.on_key(v, False)


def test_key_capture_commits_after_release_and_cancels_on_esc(app):
    from wiip.ui.settings.widgets.keys import KeyCapture
    got = []
    kc = KeyCapture(app.router, app.i18n, "binding")
    kc.committed.connect(got.append)
    kc.start()
    assert app.router.core.capture
    feed(app.router, 0x5B, 0xA4, 0x25)                       # LWin, LAlt, Left
    pump()
    assert got == [["Win", "Alt", "Left"]] and not app.router.core.capture
    kc.start(); feed(app.router, 0x1B); pump()               # Esc 単独 = キャンセル
    assert len(got) == 1 and not app.router.core.capture
    kt = KeyCapture(app.router, app.i18n, "trigger")
    kt.committed.connect(got.append)
    kt.start(); feed(app.router, 0x5B, 0xA4, 0xA2); pump()
    assert sorted(got[-1]) == ["Alt", "LCtrl", "Win"]       # トリガーは Ctrl の左右を保つ
    # 開始したまま隠す → キャプチャ解除（取り残し防止）
    kc.start(); assert app.router.core.capture
    kc.hide(); kc.cancel()
    assert not app.router.core.capture


def test_trigger_change_applies_and_rejects_short(app):
    page = app.settings.pages[2]
    page._set_trigger(["Win"])
    assert app.config.get("trigger.keys") == ["Win", "Alt", "LCtrl"]
    page._set_trigger(["Ctrl", "Shift", "F"])
    assert app.config.get("trigger.keys") == ["Ctrl", "Shift", "F"]
    assert app.router.core.table.trigger.satisfied({0xA2, 0xA0, 0x46})


def test_theme_duplicate_edit_save_delete_and_apply(app, monkeypatch):
    yes(monkeypatch)
    page = app.settings.pages[0]
    base = app.themes.get("crystal")
    page.edit(base)                                           # 内蔵テーマは複製して編集ウィンドウで開く
    pump()
    user = [t for t in app.themes.all() if not t.builtin]
    ed = app.theme_editor
    assert [t.id for t in user] == ["crystal-copy"] and ed.isVisible() and ed.theme_id == "crystal-copy"
    ed._set("glass", "blur_radius", 9)
    ed._set_name("私のテーマ")
    ed.flush()
    assert app.themes.get("crystal-copy").data["glass"]["blur_radius"] == 9
    page.apply_theme(app.themes.get("crystal-copy"))
    pump()
    assert app.themes.current.id == "crystal-copy" and app.config.get("theme.id") == "crystal-copy"
    assert (page_paths := __import__("wiip.paths", fromlist=["sub"]).sub("themes") / "crystal-copy.json").exists()
    # 適用でページは作り直される（色を取り直すため）。取り直して削除する
    page = app.settings.pages[0]
    ed._set("glass", "blur_radius", 9999)                     # 値域外は保存時にクランプされる
    ed.flush()
    assert app.themes.get("crystal-copy").data["glass"]["blur_radius"] == 64
    page = app.settings.pages[0]
    page.delete(app.themes.get("crystal-copy"))
    pump()
    assert app.themes.get("crystal-copy") is None and app.config.get("theme.id") == "frost-dark"
    assert not page_paths.exists() and not ed.isVisible()     # 編集中のテーマを消すと編集ウィンドウは閉じる
    # 内蔵は削除できない
    assert app.themes.delete("frost-dark") is False


def test_theme_import_validation_and_conflicts(app, tmp_path, monkeypatch):
    page = app.settings.pages[0]
    good = dict(app.themes.get("graphite").data); good["id"] = "imported-one"; good["name"] = "Imported"
    good["glass"] = dict(good["glass"], blur_radius=999, bogus=1)
    f = tmp_path / "t.json"; f.write_text(json.dumps(good), encoding="utf-8")
    page.import_file(f)
    t = app.themes.get("imported-one")
    assert t and t.data["glass"]["blur_radius"] == 64 and "bogus" not in t.data["glass"]
    assert "調整" in page.msg.text()
    # 内蔵と同じ ID → 別名で入る（内蔵は上書きされない）
    good["id"] = "frost-dark"; f.write_text(json.dumps(good), encoding="utf-8")
    page.import_file(f)
    assert app.themes.get("frost-dark").builtin and app.themes.get("frost-dark-copy")
    # 不正なファイル
    for content, code in (("{not json", "invalid_json"), ("[1,2]", "invalid_structure"), ("x" * 70000, "too_large"),
                          (json.dumps({"schema_version": 99}), "too_new")):
        f.write_text(content, encoding="utf-8")
        page.import_file(f)
        assert page.msg.text() == app.i18n.t(f"theme.error.{code}"), code
    page.import_file(tmp_path / "missing.json")
    assert page.msg.text() == app.i18n.t("theme.error.unreadable")
    # 書き出し → 読み込みで同じ内容
    out = tmp_path / "out.json"
    assert app.themes.export("imported-one", out)
    again = json.loads(out.read_text(encoding="utf-8"))
    assert again["id"] == "imported-one" and again["glass"]["blur_radius"] == 64


def test_cycle_editor_operations(app):
    from wiip.ui.settings.widgets.cycles import CycleEditor
    ed = CycleEditor(app)
    cfg = app.config
    n = len(cfg.get("features.cycle.cycles"))
    ed._add_cycle(); pump()
    cs = cfg.get("features.cycle.cycles")
    assert len(cs) == n + 1 and cs[-1]["id"] == "cycle-1"
    ed._add_item(n); ed._move(n, 0, 1); pump()
    assert cfg.get("features.cycle.cycles")[n]["items"] == ["right_half", "left_half", "left_half"]
    ed._set_item(n, 0, "maximize"); ed._remove_item(n, 2); pump()
    assert cfg.get("features.cycle.cycles")[n]["items"] == ["maximize", "left_half"]
    assert app.engine.registry.get("cycle:cycle-1") is not None
    # 割り当てているサイクルを消すと、スロット・ショートカットからも外れる
    cfg.set("features.radial_menu.slots.top", "cycle:cycle-1")
    cfg.set("features.keybinds.bindings", cfg.get("features.keybinds.bindings") + [{"action": "cycle:cycle-1", "keys": ["X"], "with_trigger": True}])
    ed._delete(n); pump()
    assert cfg.get("features.radial_menu.slots.top") is None
    assert all(b["action"] != "cycle:cycle-1" for b in cfg.get("features.keybinds.bindings"))
    assert app.engine.registry.get("cycle:cycle-1") is None
    # 最後の 1 項目は消せない
    ed._remove_item(0, 0); ed._remove_item(0, 0); ed._remove_item(0, 0)
    assert len(cfg.get("features.cycle.cycles")[0]["items"]) >= 1


def test_custom_action_dialog_and_labels(app):
    from wiip.i18n.labels import action_label
    from wiip.ui.settings.pages.shortcuts import CustomActionDialog
    dlg = CustomActionDialog(app, None, app.settings)
    dlg.name.setText("中央の窓")
    dlg.spins[0].setValue(0.25); dlg.spins[1].setValue(0.1); dlg.spins[2].setValue(0.5); dlg.spins[3].setValue(0.8)
    item = dlg.result_item(); item["id"] = "center-win"
    assert item["unit"] == "fraction" and item["rect"] == [0.25, 0.1, 0.5, 0.8] and item["name"]["ja"] == "中央の窓"
    app.config.set("custom_actions", [item]); pump()
    act = app.engine.registry.get("custom:center-win")
    assert act is not None
    app.i18n.set_language("ja")
    assert action_label(app.i18n, app.config, "custom:center-win") == "中央の窓"
    assert action_label(app.i18n, app.config, "left_half") == "左半分"
    assert action_label(app.i18n, app.config, "cycle:left") == "左サイクル"
    # px 単位へ切り替えても保存できる
    dlg2 = CustomActionDialog(app, item, app.settings)
    dlg2.unit.setCurrentIndex(dlg2.unit.findData("px"))
    assert dlg2.spins[2].maximum() > 1000
    # 実際に配置できる計算になる
    from wiip.core.geometry import MonitorInfo, Rect
    from wiip.core.resolve import Context, resolve
    mon = MonitorInfo(0, Rect(0, 0, 1920, 1080), Rect(0, 0, 1920, 1040), 1.0, True)
    ctx = Context(hwnd=1, frame=Rect(10, 10, 300, 300), monitor=mon, monitors=(mon,), outer_padding=0, inner_padding=0,
                  almost_ratio=0.9, move_step=40, resize_step=40, initial=None, previous=None, is_maximized=False,
                  cycle_items={})
    assert resolve(act, ctx, app.engine.registry.get, None).rect == Rect(480, 104, 960, 832)


def test_settings_page_controls_write_config(app, monkeypatch, tmp_path):
    yes(monkeypatch)
    page = app.settings.pages[4]
    cfg = app.config
    cfg.set("layout.outer_padding", 12)
    assert cfg.get("layout.outer_padding") == 12
    cfg.set("layout.outer_padding", 9999)              # スキーマでクランプ
    assert cfg.get("layout.outer_padding") == 200
    # 書き出し → 変更 → 読み込み → 初期化（バックアップ作成）
    out = tmp_path / "s.json"
    cfg.export_to(out)
    cfg.set("general.toast", False)
    assert cfg.import_from(out) and cfg.get("general.toast") is True
    bad = tmp_path / "bad.json"; bad.write_text("{oops", encoding="utf-8")
    assert cfg.import_from(bad) is False
    page._reset(); pump()
    assert cfg.get("layout.outer_padding") == 0
    # 除外アプリの追加・削除
    from wiip.ui.settings.widgets.pickers import StringListEditor
    ed = StringListEditor(app, "general.excluded_apps")
    ed._add("Taskmgr.exe"); ed._add("taskmgr.exe"); ed._add("  ")
    assert cfg.get("general.excluded_apps") == ["Taskmgr.exe"]
    ed.list.setCurrentRow(0); ed._remove()
    assert cfg.get("general.excluded_apps") == []


def test_features_page_status_and_stash_count(app):
    app.features.start_all()
    page = app.settings.pages[1]
    assert page.stash_count.text().endswith("0 件")
    app.stash.count_changed.emit(3)
    assert "3" in page.stash_count.text()
    app.config.set("general.language", "en"); pump()
    page2 = app.settings.pages[1]
    assert page2 is not page
    app.stash.count_changed.emit(1)          # 破棄された旧ページへは通知されても例外にならない
    assert "1" in page2.stash_count.text()


def test_close_hides_window_and_can_reopen(app):
    w = app.settings
    w.close()
    assert not w.isVisible()
    app.show_settings()
    assert w.isVisible() and app.settings is w
