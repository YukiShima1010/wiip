# wiip

<div align="center">

<img src="assets/icons/black.png" alt="wiip" width="160">

**Hold a key, flick the mouse, and the window lands where you pointed.**


**キーを押しながらマウスを払うだけで、ウィンドウが狙った場所へ。**

<p align="center">
  <a href="https://github.com/YukiShima1010/wiip/actions/workflows/ci.yml"><img src="https://github.com/YukiShima1010/wiip/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/Python-3776AB.svg?logo=python&style=flat&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Qt%20for%20Python-41CD52.svg?logo=qt&style=flat&logoColor=white" alt="Qt for Python (PySide6)">
  <img src="https://img.shields.io/badge/Windows%2011-0078D4.svg?logo=windows11&style=flat&logoColor=white" alt="Windows 11">
  <a href="https://buymeacoffee.com/yukishima1010"><img src="https://img.shields.io/badge/Buy%20me%20a%20coffee-FFDD00?logo=buymeacoffee&logoColor=000" alt="Buy Me a Coffee"></a>
</p>

[English](#english) • [日本語](#日本語) • [Releases](https://github.com/YukiShima1010/wiip/releases) • [Issues](https://github.com/YukiShima1010/wiip/issues) • [Security](SECURITY.md)

[Setup Guide](docs/setup/GETTING_STARTED.md) / [セットアップガイド](docs/setup/GETTING_STARTED.ja.md)

</div>

---

## English

### Features

Every feature can be turned on or off in Settings → Features.

- **Radial menu** — hold the trigger (default **Win + Alt + Left Ctrl**), move the mouse toward a direction and release. Halves, quarters, maximize and more; the 8 slots are configurable.
- **Keyboard shortcuts** — while holding the trigger, press a key (←/→ cycle halves and thirds, ↑/↓ top/bottom half, U/I/J/K quarters, Enter maximize, C center, Z undo …). Every action can be rebound.
- **Cycles** — press the same key again to step through sizes (½ → ⅔ → ⅓).
- **Stash** — tuck a window into a screen edge and bring it back.
- **Drag snap** — drag a window to an edge or corner to snap it.
- **CLI and URL** — `wiip-cli run left_half` (from a terminal), or an opt-in `wiip://run/left_half` URL scheme.
- **Themes** — 7 built-in themes, a theme editor with live preview, JSON import/export.
- **Languages** — English, 日本語, 简体中文, Español, Deutsch, Français, 한국어, Português (Brasil). Everything except English and Japanese is machine-translated and may contain errors; corrections are welcome.

wiip has no telemetry and never downloads or installs anything by itself. Its only network use is an optional update check: at startup and once a day it asks GitHub whether a newer release exists, sends no usage data, and just tells you (you download the new version yourself). You can turn it off in Settings → General.

### Requirements

- Windows 11 (22H2 or later recommended; the frosted glass needs 22H2+).
- For running from source: Python 3.12.

### Install

1. Download `wiip-<version>-windows-x64.zip` from [Releases](https://github.com/YukiShima1010/wiip/releases).
2. Check the SHA-256 printed on the release page (optional): `Get-FileHash .\wiip-*.zip`
3. Extract it anywhere (for example `%LOCALAPPDATA%\Programs\wiip`) and run `wiip.exe`.
4. A short welcome tour starts on first launch. Settings are in the tray icon menu.

New to wiip? The **[Getting started guide](docs/setup/GETTING_STARTED.md)** walks through installing, the radial menu, every shortcut, and troubleshooting.

The zip contains two programs: `wiip.exe` (the app) and `wiip-cli.exe` (the command line for terminals; you can ignore it if you don't use a terminal).

To uninstall, quit wiip from the tray, turn off "Start at sign-in" first if you enabled it, and delete the folder. Settings live in `%APPDATA%\wiip`.

> If Windows SmartScreen warns about an unknown publisher, choose **More info → Run anyway** only if the file's SHA-256 matches the release page.

### Run from source（for developers）

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pip install -e . --no-deps
.venv\Scripts\python.exe -m wiip --debug
```

Tests: `.venv\Scripts\python.exe -m pytest` (integration tests that drive real windows: `-m win32`).
Build: `.\packaging\build.ps1` (see [packaging/README.md](packaging/README.md)).

### Project structure

```
wiip/
├─ .github/                 # CI (GitHub Actions), issue / PR templates
├─ assets/icons/            # App icons (12 variants, PNG / ICO / SVG sources)
├─ docs/setup/              # Getting started guide (English / 日本語 as separate files)
├─ packaging/               # PyInstaller spec, build / signing scripts, version info
├─ tests/                   # pytest (unit, offscreen UI, and -m win32 integration tests)
├─ tools/                   # Helper scripts (icon generation)
├─ CHANGELOG.md  LICENSE  SECURITY.md  pyproject.toml  requirements*.txt
└─ src/wiip/
   ├─ app.py                # Wires everything together; startup / shutdown
   ├─ cli.py                # `wiip-cli` command line
   ├─ core/                 # Pure logic: geometry, directions, actions, shortcuts, cycles (no Qt / ctypes)
   ├─ engine/               # Runs an action on the foreground window
   ├─ input/                # Keyboard routing for the trigger and shortcuts
   ├─ features/             # Radial menu, stash, drag snap, CLI server, …
   ├─ platform/             # Win32 access via ctypes: hooks, windows, monitors, DWM, registry
   ├─ ipc/                  # Named-pipe link between wiip.exe and wiip-cli.exe
   ├─ update/               # Update notice (checks GitHub; downloads nothing)
   ├─ theme/  i18n/         # Themes and the 8 languages
   ├─ config/               # Settings schema, load / save, migrations
   ├─ ui/                   # Frosted-glass windows, overlays, settings, welcome tour, tray
   └─ resources/            # Locale JSON files, theme JSON files, icons
```

### Tech stack

| Category | Technology | Version |
| --- | --- | --- |
| **Language** | Python | `>=3.12` |
| **GUI** | PySide6 (Qt for Python) | `6.12.1` |
| **Numerics** | numpy | `2.5.5` |
| **Windows integration** | ctypes (Win32 hooks, DWM, registry) | standard library |
| **Packaging** | PyInstaller | `6.22.3` |
| **Tests** | pytest | `9.2.0` |
| **Lint** | ruff | `0.14.10` |
| **CI** | GitHub Actions (Windows runner) | — |
| **Code signing** | SignPath Foundation (planned) | — |

### Contributing

Bug reports and ideas are welcome in [Issues](https://github.com/YukiShima1010/wiip/issues).
Security problems: see [SECURITY.md](SECURITY.md) — please do not open a public issue.

### Support

If wiip saves you time, you can [buy me a coffee](https://buymeacoffee.com/yukishima1010) ☕

### Disclaimer

wiip moves, resizes, minimizes and closes other applications' windows, and uses low-level keyboard and mouse hooks to detect its trigger key (it does not record keystrokes). Use it at your own risk. The author is not liable for any damage or data loss caused by using wiip. wiip is an independent project and is not affiliated with Loop or its authors.

### Developer

**YukiShima1010**

- GitHub: [@YukiShima1010](https://github.com/YukiShima1010)
- Repository: [wiip](https://github.com/YukiShima1010/wiip)

### Credits and license

- wiip is inspired by [Loop](https://github.com/MrKai77/Loop) for macOS by MrKai77. It is an independent implementation: no Loop code, icons or text are used.
- Built with [PySide6 / Qt](https://www.qt.io/qt-for-python) (LGPL-3.0) and [numpy](https://numpy.org/) (BSD-3-Clause).
- © 2026 YukiShima1010. Released under the [MIT License](LICENSE).

---

## 日本語

### できること

すべての機能は「設定 → 機能」で ON/OFF できます。

- **ラジアルメニュー** — トリガー（既定は **Win + Alt + 左 Ctrl**）を押したまま、マウスを配置したい方向へ動かして離します。半分・4 分割・最大化などに配置でき、8 方向の割り当ては変更できます。
- **キーボードショートカット** — トリガーを押したままキーを押します（←/→ で半分と 3 分割を切り替え、↑/↓ で上下半分、U/I/J/K で 4 分割、Enter で最大化、C で中央、Z で元に戻す …）。すべて割り当てを変更できます。
- **サイクル** — 同じキーを続けて押すと大きさが切り替わります（½ → ⅔ → ⅓）。
- **スタッシュ** — ウィンドウを画面の端にしまい、また呼び戻せます。
- **ドラッグスナップ** — ウィンドウを画面の端や角へドラッグすると配置されます。
- **CLI と URL** — ターミナルから `wiip-cli run left_half`、または任意で登録できる `wiip://run/left_half`。
- **テーマ** — 内蔵テーマ 7 種、プレビュー付きのテーマ編集、JSON の読み込み・書き出し。
- **言語** — 日本語・English・简体中文・Español・Deutsch・Français・한국어・Português (Brasil)。English と日本語以外は機械翻訳のため誤りがあるかもしれません。修正は歓迎します。

wiip にテレメトリはなく、勝手にダウンロードやインストールをすることもありません。ネットワークを使うのは更新の確認だけです（任意）。起動時と 1 日 1 回、GitHub に新しい版があるか問い合わせ、あれば知らせます。利用状況は送りません。新しい版は自分でダウンロードして入れ替えます。「設定 → 一般」で OFF にできます。

### 動作環境

- Windows 11（22H2 以降を推奨。磨りガラスは 22H2 以降で有効）
- ソースから動かす場合は Python 3.12

### インストール

1. [Releases](https://github.com/YukiShima1010/wiip/releases) から `wiip-<version>-windows-x64.zip` をダウンロードします。
2. （任意）リリースページの SHA-256 と照合します: `Get-FileHash .\wiip-*.zip`
3. 好きな場所（例: `%LOCALAPPDATA%\Programs\wiip`）に展開し、`wiip.exe` を起動します。
4. 初回は使い方の案内（ハロー）が始まります。設定はタスクトレイのアイコンから開けます。

使い方を詳しく知りたい方は **[はじめてガイド](docs/setup/GETTING_STARTED.ja.md)** をどうぞ。インストール・円形メニュー・ショートカット一覧・困ったときの対処をまとめています。

zip には 2 つのプログラムが入っています。`wiip.exe`（アプリ本体）と `wiip-cli.exe`（ターミナル用のコマンドライン。ターミナルを使わない方は無視して構いません）。

アンインストールは、「サインイン時に起動」を ON にしていたら OFF にしてから、トレイで wiip を終了し、フォルダを削除します。設定は `%APPDATA%\wiip` にあります。

> SmartScreen で「不明な発行元」と表示された場合は、SHA-256 がリリースページと一致するときだけ「詳細情報 → 実行」を選んでください。

### ソースから動かす（開発者向け）

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pip install -e . --no-deps
.venv\Scripts\python.exe -m wiip --debug
```

テスト: `.venv\Scripts\python.exe -m pytest`（実際のウィンドウを動かす結合テストは `-m win32`）
ビルド: `.\packaging\build.ps1`（[packaging/README.md](packaging/README.md) を参照）

### プロジェクト構成

```
wiip/
├─ .github/                 # CI（GitHub Actions）、Issue・PR のテンプレート
├─ assets/icons/            # アプリのアイコン（12 種。PNG・ICO・SVG の元データ）
├─ docs/setup/              # はじめてガイド（日本語・English）
├─ packaging/               # PyInstaller の設定、ビルド・署名のスクリプト、バージョン情報
├─ tests/                   # pytest（単体・画面なしの UI・`-m win32` の結合テスト）
├─ tools/                   # 補助スクリプト（アイコンの生成）
├─ CHANGELOG.md  LICENSE  SECURITY.md  pyproject.toml  requirements*.txt
└─ src/wiip/
   ├─ app.py                # 全体の組み立て、起動・終了
   ├─ cli.py                # `wiip-cli` コマンドライン
   ├─ core/                 # 純粋なロジック（座標・方向・操作・ショートカット・サイクル。Qt・ctypes は使わない）
   ├─ engine/               # 前面のウィンドウに操作を実行
   ├─ input/                # トリガーとショートカットのキー処理
   ├─ features/             # ラジアルメニュー・スタッシュ・ドラッグスナップ・CLI サーバーなど
   ├─ platform/             # ctypes による Win32 の呼び出し（フック・ウィンドウ・モニター・DWM・レジストリ）
   ├─ ipc/                  # wiip.exe と wiip-cli.exe をつなぐ名前付きパイプ
   ├─ update/               # 更新のお知らせ（GitHub に問い合わせるだけで、何もダウンロードしない）
   ├─ theme/  i18n/         # テーマと 8 言語
   ├─ config/               # 設定のスキーマ・読み書き・移行
   ├─ ui/                   # 磨りガラスの窓・オーバーレイ・設定・使い方の案内・トレイ
   └─ resources/            # 言語・テーマの JSON、アイコン
```

### 技術スタック

| カテゴリ | 技術 | バージョン |
| --- | --- | --- |
| **言語** | Python | `>=3.12` |
| **GUI** | PySide6（Qt for Python） | `6.12.1` |
| **数値計算** | numpy | `2.5.5` |
| **Windows 連携** | ctypes（Win32 のフック・DWM・レジストリ） | 標準ライブラリ |
| **パッケージング** | PyInstaller | `6.22.3` |
| **テスト** | pytest | `9.2.0` |
| **静的解析** | ruff | `0.14.10` |
| **CI** | GitHub Actions（Windows ランナー） | — |
| **コード署名** | SignPath Foundation（予定） | — |

### 不具合・要望

[Issues](https://github.com/YukiShima1010/wiip/issues) へお願いします。
セキュリティの問題は [SECURITY.md](SECURITY.md) の方法で非公開で報告してください。

### 応援

気に入っていただけたら、[コーヒーをおごって](https://buymeacoffee.com/yukishima1010)いただけると励みになります ☕

### 免責事項

wiip は、ほかのアプリのウィンドウを移動・サイズ変更・最小化・閉じる操作をします。また、トリガーキーを検出するためにキーボードとマウスの低レベルフックを使います（入力したキーを記録することはありません）。自己責任でお使いください。wiip の使用によって生じた損害やデータの損失について、作者は一切責任を負いません。wiip は独立したプロジェクトで、Loop およびその作者とは関係ありません。

### 開発者

**YukiShima1010**

- GitHub: [@YukiShima1010](https://github.com/YukiShima1010)
- リポジトリ: [wiip](https://github.com/YukiShima1010/wiip)

### クレジットとライセンス

- wiip は MrKai77 さんの macOS 用 [Loop](https://github.com/MrKai77/Loop) に着想を得た独立実装です。Loop のコード・アイコン・文言は使っていません。
- [PySide6 / Qt](https://www.qt.io/qt-for-python)（LGPL-3.0）と [numpy](https://numpy.org/)（BSD-3-Clause）を使っています。
- [MIT ライセンス](LICENSE)で公開しています。

`© 2026 YukiShima1010`
