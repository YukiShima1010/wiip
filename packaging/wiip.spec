# PyInstaller spec for wiip (one folder, two executables sharing the same runtime).
# Build with packaging/build.ps1, not directly.
# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path

HERE = Path(SPECPATH)
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from version_info import VERSION, version_resource  # noqa: E402

ICON = str(ROOT / "assets" / "icons" / "ico" / "black.ico")
DATAS = [(str(ROOT / "src" / "wiip" / "resources"), "wiip/resources"),
         (str(ROOT / "LICENSE"), "."),
         (str(HERE / "THIRD-PARTY-NOTICES.txt"), ".")]
# Qt modules wiip does not use (keeps the download small)
EXCLUDES = ["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQml", "PySide6.QtQuick",
            "PySide6.QtPdf", "PySide6.QtMultimedia", "PySide6.Qt3DCore", "PySide6.QtCharts", "PySide6.QtDataVisualization",
            "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtOpenGL", "PySide6.QtSvg", "PySide6.QtBluetooth",
            "PySide6.QtPositioning", "PySide6.QtSerialPort", "PySide6.QtDesigner", "pynput", "pytest", "radial_mock"]

common = dict(pathex=[str(ROOT / "src")], datas=DATAS, excludes=EXCLUDES, noarchive=False, optimize=1)
a_gui = Analysis([str(HERE / "entry_gui.py")], **common)
a_cli = Analysis([str(HERE / "entry_cli.py")], **common)

# Drop Qt pieces that only unused modules/plugins pull in (software OpenGL, QML/Quick, PDF image plugin, translations).
DROP = ("opengl32sw.dll", "qt6quick", "qt6qml", "qt6pdf", "qpdf.dll", "qt6virtualkeyboard", "qtvirtualkeyboardplugin")


def _keep(entry) -> bool:
    name = entry[0].replace("\\", "/").lower()
    base = name.rsplit("/", 1)[-1]
    return not (base.startswith(DROP) or "/translations/" in name)


for _a in (a_gui, a_cli):
    _a.binaries = [b for b in _a.binaries if _keep(b)]
    _a.datas = [d for d in _a.datas if _keep(d)]

pyz_gui = PYZ(a_gui.pure)
pyz_cli = PYZ(a_cli.pure)

exe_gui = EXE(pyz_gui, a_gui.scripts, [], exclude_binaries=True, name="wiip", icon=ICON, console=False,
              version=version_resource("wiip.exe", "wiip - window manager"), upx=False)
exe_cli = EXE(pyz_cli, a_cli.scripts, [], exclude_binaries=True, name="wiip-cli", icon=ICON, console=True,
              version=version_resource("wiip-cli.exe", "wiip - command line"), upx=False)

coll = COLLECT(exe_gui, a_gui.binaries, a_gui.datas, exe_cli, a_cli.binaries, a_cli.datas,
               strip=False, upx=False, name="wiip")
