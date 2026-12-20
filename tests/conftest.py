import os

import pytest


def pytest_configure(config):
    """win32 結合テスト以外の Qt は offscreen で動かす（実画面に何も出さない）。"""
    expr = config.getoption("markexpr") or ""
    if expr != "win32":
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def _wiip_home(tmp_path, monkeypatch):
    """テストが実データ（%APPDATA%\\wiip）を触らないようにする。"""
    monkeypatch.setenv("WIIP_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("WIIP_NO_UPDATE", "1")         # テストは更新確認で通信しない
    monkeypatch.delenv("WIIP_NO_HELLO", raising=False)         # CI が立てていても、ハローの判定は各テストが決める
    # 文言のテストは日本語表示が前提。実行する PC の表示言語（CI は英語）に左右されないよう固定する
    monkeypatch.setattr("wiip.platform.registry.ui_langid", lambda: 0x0411)
