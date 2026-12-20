# wiip の Windows 向けビルド

## 手早く試す

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

```powershell
.\packaging\build.ps1 -NoSign
```

できあがるもの:

| 場所 | 内容 |
|---|---|
| `dist\wiip\wiip.exe` | 本体（コンソールなし）。`wiip.exe <コマンド>` で CLI コマンドも画面を出さずに実行できます（`wiip://` から使われます）。 |
| `dist\wiip\wiip-cli.exe` | ターミナル用のコマンドライン（`wiip-cli status`、`wiip-cli run left_half`）。 |
| `dist\wiip-<バージョン>-windows-x64.zip` | Release ページに載せるファイルです。`.sha256` も同時にできます。 |

exe のプロパティ →「詳細」に出るバージョン・制作者・著作権表示は `src/wiip/__init__.py` から取ります（`packaging/version_info.py` が読みます）。
`pyproject.toml`・`CHANGELOG.md`・`__init__.py` のバージョンが食い違っていないかは `tests/test_release.py` が確かめます。

## 署名

1. **自己署名（署名の流れを確かめるだけ）** — 自分の PowerShell で `.\packaging\new-selfsigned-cert.ps1` を実行し、
   `.\packaging\build.ps1 -CertThumbprint <拇印>` でビルドします。それでも Windows には「不明な発行元」と表示されます。
2. **SignPath Foundation（OSS 向けの無料署名）** — リポジトリを公開してから申請します。承認後は GitHub Actions の中で
   SignPath の証明書で署名するので、このリポジトリに鍵は置きません。

証明書や秘密鍵はコミットしないでください（`*.pfx`・`*.pvk`・`*.key` は `.gitignore` に入れてあり、CI も拒否します）。

### 署名の証明書の作り方（自己署名）

自己署名は「署名の流れを確かめる」ためのものです。他の PC では「不明な発行元」のままです。
すべて **自分の PowerShell**（管理者でなくてよい）で、リポジトリのフォルダから実行します。

1. 証明書を作る（秘密鍵は書き出せない設定で、自分のユーザーの証明書ストアにだけ入ります）

   ```powershell
   .\packaging\new-selfsigned-cert.ps1
   ```

   最後に表示される `Thumbprint:`（40 文字の英数字）を控えます。あとで見るときは:

   ```powershell
   Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert | Format-List Subject, Thumbprint, NotAfter
   ```

2. （任意）この PC だけで「信頼された署名」として表示させる。公開部分（`.cer`）を書き出し、
   自分のユーザーの「信頼されたルート」と「信頼された発行元」に入れます。ルートへの追加時は Windows の確認が出るので「はい」。

   ```powershell
   $c = Get-Item Cert:\CurrentUser\My\<拇印>
   Export-Certificate -Cert $c -FilePath $env:TEMP\wiip-test.cer
   Import-Certificate -FilePath $env:TEMP\wiip-test.cer -CertStoreLocation Cert:\CurrentUser\Root
   Import-Certificate -FilePath $env:TEMP\wiip-test.cer -CertStoreLocation Cert:\CurrentUser\TrustedPublisher
   ```

   `.cer` はリポジトリの外（`%TEMP%`）に置きます（`*.cer` は `.gitignore` 済み）。

3. 署名付きでビルドする（`signtool.exe` があれば使い、無ければ PowerShell の `Set-AuthenticodeSignature`。タイムスタンプは DigiCert）

   ```powershell
   .\packaging\build.ps1 -CertThumbprint <拇印>
   ```

4. 確かめる。手順 2 をしていれば `Status` が `Valid`、していなければ `UnknownError`（ルートが信頼されていない）になります。

   ```powershell
   Get-AuthenticodeSignature .\dist\wiip\wiip.exe, .\dist\wiip\wiip-cli.exe | Format-List Path, Status, SignerCertificate
   ```

   エクスプローラーで exe を右クリック →「プロパティ」→「デジタル署名」タブにも出ます。

5. やめるとき（証明書を消す。ルートに入れた場合はそれも）

   ```powershell
   Remove-Item Cert:\CurrentUser\My\<拇印>
   Remove-Item Cert:\CurrentUser\Root\<拇印>
   Remove-Item Cert:\CurrentUser\TrustedPublisher\<拇印>
   ```

> `.ps1` のスクリプトが画面に出すメッセージは英語です。Windows PowerShell 5.1 は BOM なしのファイルを ANSI として読むため、
> 文字化けを避けてスクリプトは ASCII だけにしています。

### SignPath（OSS 向けの無料署名）への申請（公開後）

1. リポジトリを公開し、v1.0.0 の Release（未署名でよい）を出す。
2. https://signpath.org/ の申請フォームから OSS プロジェクトとして申請する（リポジトリ URL・ライセンス MIT・ビルドが GitHub Actions で再現できることを示す）。
3. 承認後、SignPath の指示に沿って GitHub Actions に署名ステップを足す（秘密鍵は SignPath 側にあり、このリポジトリには置かない）。
4. 自動更新（F18）の署名者の許可リストに SignPath の証明書を加える。

## リリースのチェックリスト

1. `src/wiip/__init__.py` と `pyproject.toml` のバージョンを決め（例: `1.0.0`）、CHANGELOG の見出しに日付を入れる。
2. `.venv\Scripts\python.exe -m pytest` と `-m win32` が通ることを確かめる。
3. `.\packaging\build.ps1 -CertThumbprint <拇印>` で署名付きビルドを作る。
4. まっさらなユーザープロファイルで `dist\wiip\wiip.exe` を起動し、使い方の案内・トレイ・ラジアルメニュー・設定を確かめる。
5. 非公開側と公開側の両方のリポジトリに `vX.Y.Z` のタグを付け、zip とその SHA-256 を添えて GitHub の Release を作る。

## exe のバージョン情報（言語）

`wiip.exe` と `wiip-cli.exe` のバージョン情報は、8 言語（en-US・ja・zh-CN・es・de・fr・ko・pt-BR）の文字列表を持っています
（`version_info.py`。説明文は `descriptions.json`）。ファイルバージョンは `1.0.0`（`__version__` の数字の部分）、
製品バージョンは `__version__` そのものです。

Windows のファイルのプロパティ画面は文字列表を 1 つしか表示しません（OS の表示言語にいちばん合うもの。無ければ en-US）。
そのため、全言語が同時に並んで見えるわけではありません。「言語」欄も 1 つだけ表示されます。
