"""リリース前のヒューマンエラー防止: バージョン・URL・除外設定の食い違いを検出する。"""
from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

import wiip
from wiip import cli, launch

ROOT = Path(__file__).resolve().parent.parent


def test_versions_match():
    py = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    assert py == wiip.__version__
    sys.path.insert(0, str(ROOT / "packaging"))
    try:
        import version_info
    finally:
        sys.path.pop(0)
    assert version_info.VERSION == wiip.__version__
    assert version_info.AUTHOR == wiip.AUTHOR
    assert version_info.numeric_version("1.0.0rc1") == (1, 0, 0, 0)


def test_changelog_mentions_version():
    base = re.match(r"\d+\.\d+\.\d+", wiip.__version__).group(0)
    assert f"## [{base}]" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")


def test_urls_point_to_the_public_repo():
    assert wiip.REPO_URL == "https://github.com/YukiShima1010/wiip"
    assert wiip.ISSUES_URL == wiip.REPO_URL + "/issues"
    from wiip.ui.settings.pages import about
    assert about.BUG_REPORT_URL == wiip.ISSUES_URL
    assert "buy_me_a_coffee: yukishima1010" in (ROOT / ".github" / "FUNDING.yml").read_text(encoding="utf-8")
    assert "yukishima1010" in wiip.FUNDING_URL


def test_license_holder():
    text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert text.startswith("MIT License")
    assert f"Copyright (c) 2026 {wiip.AUTHOR}" in text


def test_cli_commands_match_parser():
    sub = next(a for a in cli.build_parser()._actions if a.dest == "cmd")
    assert set(sub.choices) == set(launch.CLI_COMMANDS)


def test_launch_commands(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "wiip-cli.exe"))
    assert launch.app_argv("--background") == [str(tmp_path / "wiip.exe"), "--background"]
    assert launch.to_command_line(launch.cli_argv("url", "%1")) == f'"{tmp_path / "wiip.exe"}" "url" "%1"'
    monkeypatch.setattr(sys, "frozen", False)
    argv = launch.app_argv("--background")
    assert argv[1:] == ["-m", "wiip", "--background"]


def test_public_exclude_list_covers_private_material():
    lines = {ln.strip() for ln in (ROOT / "packaging" / "public-exclude.txt").read_text(encoding="utf-8").splitlines()
             if ln.strip() and not ln.startswith("#")}
    for must in ("/Loop/", "/.claude/", "/CLAUDE.md", "/TASKLIST.md", "/docs/review/", "/docs/agent/", "/press/"):
        assert must in lines
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "/__*" in gi and "\n__*" not in gi          # ルート直下だけ（__init__.py を巻き込まない）
    assert "*.pfx" in gi
    assert "/Loop/" in gi                              # Loop（GPL-3.0）は公開もプライベートもしない


def test_refresh_commands_only_from_installed_exe(monkeypatch, tmp_path):
    from wiip.platform import registry
    writes = []
    monkeypatch.setattr(registry, "_read", lambda path, name, default=None: '"C:\\old\\wiip.exe" "--background"')
    monkeypatch.setattr(registry, "set_autostart", lambda on: writes.append(on) or True)
    monkeypatch.setattr(registry, "url_scheme_registered", lambda: False)
    monkeypatch.delenv("WIIP_HOME", raising=False)
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    assert registry.refresh_commands() == [] and writes == []          # ソース実行では触らない
    monkeypatch.setattr(sys, "frozen", True)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "wiip.exe"))
    monkeypatch.setenv("WIIP_HOME", str(tmp_path))
    assert registry.refresh_commands() == []                            # WIIP_HOME 指定でも触らない
    monkeypatch.delenv("WIIP_HOME")
    assert registry.refresh_commands() == ["autostart"] and writes == [True]
