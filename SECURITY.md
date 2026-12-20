# Security Policy / セキュリティポリシー

[English](#english) | [日本語](#日本語)

## English

### Supported versions

| Version | Supported |
|---|---|
| 1.0.x (latest release) | ✅ Security fixes |
| < 1.0 (pre-releases, rc) | ❌ Please update to the latest release |

Only the latest release receives fixes. wiip only notifies you about new releases (it does not update itself): download the newest build from [Releases](https://github.com/YukiShima1010/wiip/releases).

Supported OS: Windows 11 (22H2 or later). Windows 10 may work but is not tested.

### Reporting a vulnerability

**Please do not open a public issue for security problems.**

1. Open the repository's **Security** tab → **Report a vulnerability** ([direct link](https://github.com/YukiShima1010/wiip/security/advisories/new)). This creates a private report that only the maintainer can see.
2. Include, if you can: the wiip version (Settings → About), Windows version/build, steps to reproduce, the impact, and a proof of concept.
3. Please do not include personal data you do not want to share.

What to expect (this is a one-person hobby project, so these are targets, not guarantees):

- Acknowledgement within **7 days**.
- An assessment and a plan within **30 days**.
- A fix released as soon as practical; you will be credited in the advisory and CHANGELOG unless you prefer otherwise.
- Please give us a reasonable time to fix the issue before public disclosure (we suggest 90 days).

### Scope

In scope:

- The wiip application and its official builds published on this repository's Releases page.
- Its local IPC (named pipe / `wiip://` URL handler), its CLI, config/theme JSON import, and the keyboard/mouse hooks.

Out of scope:

- Builds obtained from anywhere other than this repository's Releases page.
- Issues that need an attacker who already runs code as the same user or as administrator.
- Vulnerabilities in Windows, Python, Qt/PySide6 or numpy themselves (please report them upstream). We will update dependencies when a fix is available.

### How wiip treats your data

- wiip has no telemetry and sends no usage data. Its only network access is the optional update check: at startup and once a day it makes a plain HTTPS request to the GitHub API (`api.github.com`) for the latest release, with a `wiip/<version>` User-Agent and nothing else. It never downloads or runs anything; it only opens the release page in your browser when you click. Turn it off in Settings → General (“Check for updates”). Your browser also opens links you click (GitHub, Buy Me a Coffee).
- Settings, themes and logs are stored locally in `%APPDATA%\wiip`.
- wiip installs low-level keyboard and mouse hooks to detect its trigger key. It does not record or store keystrokes.

### Verifying a download

Each release lists the SHA-256 of its files. Check with:

```powershell
Get-FileHash .\wiip-<version>-windows-x64.zip -Algorithm SHA256
```

Release executables are code-signed when a signature is available; the signer is shown in the file's Properties → Digital Signatures.

---

## 日本語

### サポート対象のバージョン

| バージョン | サポート |
|---|---|
| 1.0.x（最新のリリース） | ✅ セキュリティ修正の対象 |
| 1.0 未満（rc などのプレリリース） | ❌ 最新のリリースに更新してください |

修正の対象は最新のリリースだけです。wiip は新しい版を知らせるだけで、自分では更新しません。[Releases](https://github.com/YukiShima1010/wiip/releases) から最新版を取得してください。

対応 OS は Windows 11（22H2 以降）です。Windows 10 でも動く可能性はありますが、確認していません。

### 脆弱性の報告方法

**セキュリティの問題は、公開の Issue に書かないでください。**

1. リポジトリの **Security** タブ → **Report a vulnerability**（[直接開く](https://github.com/YukiShima1010/wiip/security/advisories/new)）から報告してください。制作者だけが読める非公開の報告になります。
2. 可能なら次を添えてください: wiip のバージョン（設定 → 情報）、Windows のバージョンとビルド番号、再現手順、影響、再現コード。
3. 共有したくない個人情報は含めないでください。

対応の目安（個人で開発しているため、保証ではなく目標です）:

- **7 日以内**に受け付けの返信をします。
- **30 日以内**に評価と対応方針をお知らせします。
- できるだけ早く修正版を出します。希望がなければ、アドバイザリと CHANGELOG に報告者としてお名前を載せます。
- 公表は、修正のための期間（目安 90 日）をいただいてからにしてください。

### 対象範囲

対象:

- wiip 本体と、このリポジトリの Releases で配布する公式ビルド。
- ローカルの IPC（名前付きパイプ・`wiip://` URL）、CLI、設定・テーマ JSON の読み込み、キーボード・マウスのフック。

対象外:

- このリポジトリの Releases 以外から入手したビルド。
- 攻撃者がすでに同じユーザーや管理者としてコードを実行できることが前提の問題。
- Windows・Python・Qt/PySide6・numpy そのものの脆弱性（それぞれの開発元に報告してください）。修正版が出たら依存ライブラリを更新します。

### データの扱い

- wiip にテレメトリはなく、利用状況は送りません。ネットワークを使うのは、任意の更新確認だけです。起動時と 1 日 1 回、GitHub の API（`api.github.com`）へ最新リリースを問い合わせる通常の HTTPS 要求を送ります（User-Agent は `wiip/<バージョン>` のみ）。何かをダウンロード・実行することはなく、クリックしたときにリリースページをブラウザで開くだけです。「設定 → 一般」の「更新を確認する」で OFF にできます。そのほか、クリックしたリンク（GitHub・Buy Me a Coffee）をブラウザで開きます。
- 設定・テーマ・ログは `%APPDATA%\wiip` にだけ保存します。
- トリガーキーを検出するため、キーボードとマウスの低レベルフックを使います。入力したキーを記録・保存することはありません。

### ダウンロードしたファイルの確認

各リリースにファイルの SHA-256 を載せています。次のコマンドで確認できます。

```powershell
Get-FileHash .\wiip-<version>-windows-x64.zip -Algorithm SHA256
```

署名がある場合、実行ファイルはコード署名されています。署名者はファイルのプロパティ →「デジタル署名」で確認できます。
