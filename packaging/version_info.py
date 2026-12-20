"""Windows version resource (file Properties -> Details) for wiip.exe / wiip-cli.exe.

Values come from src/wiip/__init__.py so there is a single source of truth.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_INIT = (ROOT / "src" / "wiip" / "__init__.py").read_text(encoding="utf-8")


def _get(name: str) -> str:
    m = re.search(rf'^{name}\s*=\s*"([^"]+)"', _INIT, re.M)
    if not m:
        raise RuntimeError(f"{name} not found in src/wiip/__init__.py")
    return m.group(1)


VERSION = _get("__version__")
AUTHOR = _get("AUTHOR")
REPO_URL = _get("REPO_URL")
COPYRIGHT = f"Copyright (c) 2026 {AUTHOR}. MIT License."


def numeric_version(v: str = VERSION) -> tuple[int, int, int, int]:
    """'1.0.0rc1' -> (1, 0, 0, 0). The 4th field is 0 for releases and pre-releases alike."""
    m = re.match(r"(\d+)\.(\d+)\.(\d+)", v)
    if not m:
        raise ValueError(v)
    return int(m.group(1)), int(m.group(2)), int(m.group(3)), 0


# 言語名 → (LANGID, 文字列表の言語+コードページ 1200=Unicode)。先頭が既定（en-US）。
LANGS = {"en-US": 0x0409, "ja": 0x0411, "zh-CN": 0x0804, "es": 0x0C0A, "de": 0x0407, "fr": 0x040C,
         "ko": 0x0412, "pt-BR": 0x0416}


def table_id(langid: int) -> str:
    return f"{langid:04X}04B0"


def descriptions(exe_name: str) -> dict[str, str]:
    import json
    return json.loads((ROOT / "packaging" / "descriptions.json").read_text(encoding="utf-8"))[exe_name]


def version_resource(exe_name: str, description: str | None = None):
    """FileVersion は numeric_version（例 1.0.0）。ProductVersion は __version__（rc などを含む）。8 言語の文字列表を持つ。"""
    from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable,
                                                     VarFileInfo, VarStruct, VSVersionInfo)
    nv = numeric_version()
    descs = descriptions(exe_name)
    return VSVersionInfo(
        ffi=FixedFileInfo(filevers=nv, prodvers=nv, mask=0x3F, flags=0x0, OS=0x40004, fileType=0x1,
                          subtype=0x0, date=(0, 0)),
        kids=[
            StringFileInfo([StringTable(table_id(langid), [
                StringStruct("CompanyName", AUTHOR),
                StringStruct("FileDescription", descs.get(lang, description or "wiip")),
                StringStruct("FileVersion", ".".join(map(str, nv[:3]))),
                StringStruct("InternalName", exe_name.removesuffix(".exe")),
                StringStruct("LegalCopyright", COPYRIGHT),
                StringStruct("OriginalFilename", exe_name),
                StringStruct("ProductName", "wiip"),
                StringStruct("ProductVersion", VERSION),
                StringStruct("Comments", REPO_URL),
            ]) for lang, langid in LANGS.items()]),
            VarFileInfo([VarStruct("Translation", [x for langid in LANGS.values() for x in (langid, 1200)])]),
        ],
    )
