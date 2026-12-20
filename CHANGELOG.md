# Changelog

All notable changes to this project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

このファイルには主な変更を記録します。形式は Keep a Changelog、バージョンはセマンティック バージョニングに従います。

## [Unreleased]

## [1.0.0] - 2026-12-20

First public release. / 最初の公開リリース。

### Added
- Radial menu: hold the trigger (default Win + Alt + Left Ctrl), move the mouse, release to place the foreground window (halves, quarters, thirds, maximize, center and more).
- Window preview, keyboard shortcuts for every action, cycle actions, and window history (undo).
- Stash: tuck windows into a screen edge and peek them back.
- Drag snap: drag a window to a screen edge or corner to snap it.
- CLI (`wiip-cli run left_half`) and an optional `wiip://` URL scheme.
- Settings window with frosted-glass UI, 7 built-in themes (default: Blue Hawaii), a theme editor, and JSON import/export.
- Feature settings as a 3-column tile grid; each tile opens a popup with its options.
- Window transparency (default 5%) with optional blur (Windows 11 22H2+).
- Welcome guide with a practice window; shortcut list.
- Languages: Japanese, English, Simplified Chinese, Spanish, German, French, Korean, Brazilian Portuguese.
- About page: version, author, update check, bug report, source code and Buy Me a Coffee links.
- Update notice: at startup and once a day wiip asks GitHub for the latest release and tells you when a newer version exists (toast, tray item, About page). It only opens the release page; nothing is downloaded or installed. Turn it off in Settings → General or in the welcome guide. No usage data is sent.

### Notes
- Languages other than English and Japanese are machine-translated and may contain errors.

---

- ラジアルメニュー: トリガー（既定は Win + Alt + 左 Ctrl）を押したままマウスを動かし、離すと前面のウィンドウを配置（半分・4 分割・3 分割・最大化・中央など）。
- ウィンドウのプレビュー、全操作のショートカット、サイクル操作、ウィンドウ履歴（元に戻す）。
- スタッシュ: ウィンドウを画面の端にしまい、のぞかせて戻す。
- ドラッグスナップ: ウィンドウを画面の端や角へドラッグして配置。
- CLI（`wiip-cli run left_half`）と、任意で登録できる `wiip://` URL スキーム。
- 磨りガラスの設定画面、内蔵テーマ 7 種（既定は Blue Hawaii）、テーマ編集、JSON の読み込み・書き出し。
- 機能の設定を 3 列のタイルに。タイルを押すとポップアップで設定を変更できる。
- ウィンドウの透過度（既定 5%）と、ぼかしの ON/OFF（Windows 11 22H2 以降）。
- 使い方ガイド（練習付き）、ショートカット一覧。
- 言語: 日本語・英語・簡体字中国語・スペイン語・ドイツ語・フランス語・韓国語・ブラジル ポルトガル語。
- 情報ページ: バージョン・制作者・更新の確認・バグ報告・ソースコード・Buy Me a Coffee。
- 更新のお知らせ: 起動時と 1 日 1 回、GitHub に最新版を問い合わせ、新しい版があればトースト・トレイ・情報ページで知らせる。リリースページを開くだけで、ダウンロードやインストールはしない。「設定 → 一般」とハローで OFF にでき、利用状況は送らない。

[Unreleased]: https://github.com/YukiShima1010/wiip/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/YukiShima1010/wiip/releases/tag/v1.0.0
