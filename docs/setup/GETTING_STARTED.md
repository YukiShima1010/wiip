# Getting started with wiip

English • [日本語](GETTING_STARTED.ja.md) • [Back to README](../../README.md)

---

wiip is a Windows 11 app that places windows where you want with a key held down and a flick of the mouse. This guide goes from download to everyday use.

### 1. Install

There is no installer — just extract the ZIP.

1. Download `wiip-<version>-windows-x64.zip` from [Releases](https://github.com/YukiShima1010/wiip/releases).
2. (Optional) Verify it. Run the following in PowerShell; the value should match the SHA-256 on the release page.

   ```powershell
   Get-FileHash .\wiip-*.zip
   ```

3. Right-click the ZIP → "Extract All…" to a folder of your choice. Recommended: `%LOCALAPPDATA%\Programs\wiip` (paste it into the Explorer address bar).
4. Double-click `wiip.exe` in the extracted folder.

> **If you see "Windows protected your PC"**
> The signature is not yet from a trusted publisher, so SmartScreen may appear. Choose "More info" → "Run anyway" only if the file's SHA-256 matches the release page.

The folder contains two programs:

| File | Purpose |
|---|---|
| `wiip.exe` | The app. This is the one you normally use |
| `wiip-cli.exe` | A command to control wiip from a terminal (advanced; ignore it if you don't need it) |

### 2. First launch

A welcome tour starts. You can pick a theme, check the trigger key and shortcuts, and practice moving real windows. At the end you can choose "Start at sign-in" and "Check for new versions". You can open the tour again from Settings → About → "View the guide again".

wiip lives in the **notification area** at the bottom right of the taskbar. If you can't see the icon, click "^" (drag it onto the bar to keep it visible).

| Action | Result |
|---|---|
| Left-click the icon | Open Settings |
| Right-click the icon | Pause, Open settings, How to use wiip, Restore stashed windows, Quit |

### 3. The basics (radial menu)

1. Hold the **trigger key** (default **Win + Alt + Left Ctrl**).
2. Move the mouse toward where you want the window. The radial menu appears and the destination is outlined.
3. Release the keys. The window in front moves there.

The default 8 directions:

| Direction | Placement |
|---|---|
| Left / Right | Left half / Right half |
| Up / Down | Top half / Bottom half |
| Corners | That quarter |

Releasing near the center does nothing (an easy way to cancel). Pressing Space while holding the trigger maximizes. You can change each direction in Settings → Features → Circle menu.

### 4. Place windows with the keyboard

Hold the trigger and press a key to place a window without the menu. Everything can be rebound in Settings → Shortcuts, and "Show active shortcuts" lists them with animated demos.

| Key | Action |
|---|---|
| ← / → | Left / Right. Press again to cycle half → ⅔ → ⅓ |
| ↑ / ↓ | Top half / Bottom half |
| U / I / J / K | Top-left / top-right / bottom-left / bottom-right quarter |
| Enter | Maximize |
| A | Almost maximize (leaves a small margin) |
| C | Center |
| 1 / 2 / 3 | Left / center / right third |
| Q / E | Left / right two-thirds |
| = / - | A little larger / smaller |
| Page Up / Page Down | Previous / next monitor |
| M | Minimize |
| H | Stash (see below) |
| Shift + H | Restore all stashed windows |
| Z | Undo the last placement |
| Backspace | Back to the original size and position |

### 5. Other features

- **Cycles** — press the same key again to step through sizes (← gives half → ⅔ → ⅓).
- **Stash** — Trigger + H tucks the window into the nearest screen edge; move the mouse to that edge to peek it back. Quitting wiip puts everything back.
- **Drag snap** — drag a window's title bar to a screen edge or corner to snap it to a half, quarter or maximize. A preview outline shows the destination before you let go.
- **Destination preview** — an outline of where the window will land (can be turned off).

Every feature can be turned on or off in Settings → Features.

### 6. Settings

| Page | What it has |
|---|---|
| Theme | Pick a look, edit themes, JSON import/export, follow the OS light/dark setting |
| Features | Turn features on/off and tune them. The "?" next to a name explains it |
| Shortcuts | Trigger key, key assignments, the shortcut list |
| Language | 日本語, English, 简体中文, Español, Deutsch, Français, 한국어, Português (Brasil) |
| Settings | Start at sign-in, toasts, icon, window transparency, padding, animation, excluded apps, export/import, update check |
| About | Version, update check, the guide, bug report, data folder |

> Languages other than Japanese and English are machine-translated. If you spot a mistake, please tell us in [Issues](https://github.com/YukiShima1010/wiip/issues).

### 7. Start with Windows

Turn on Settings → Settings → "Start at sign-in". Turn it off again if you stop using wiip.

### 8. New-version notice

At startup and once a day, wiip asks GitHub whether a newer version exists. If so, it tells you with a toast, the tray menu and Settings → About. **It never downloads or installs anything by itself.** Use "Open download page", get the new ZIP and replace the old folder (quit wiip first; your settings stay in `%APPDATA%\wiip`).

No usage data is sent. To turn it off: Settings → Settings → "Check for updates".

### 9. From the command line (advanced)

Turn on Settings → Features → "Command line (advanced)" to control wiip from a terminal:

```powershell
.\wiip-cli.exe status
.\wiip-cli.exe run left_half
.\wiip-cli.exe list actions
```

Links such as `wiip://run/left_half` also work (enable that separately on the same screen).

### 10. Troubleshooting

| Symptom | What to check |
|---|---|
| Nothing happens when I hold the trigger | Is the tray menu showing "Resume" (paused)? Is the feature on in Settings → Features? |
| One app can't be moved | Apps running as administrator can't be controlled (wiip shows a message). Running wiip as administrator works but is not recommended. Also check Settings → Settings → Excluded apps |
| No blur / no see-through | Is Windows "Settings → Personalization → Colors → Transparency effects" on? Also check Follow the OS "transparency effects" in Settings → Theme. Window transparency is adjustable in Settings → Settings |
| A stashed window is stuck | Tray → "Restore all stashed windows", or `wiip-cli rescue` (works even when wiip isn't running) |
| I want to reset settings | Export them from Settings → Settings first, then reset. Settings live in `%APPDATA%\wiip` |
| I found a bug | Settings → About → "Open Issues". Logs are in the same data folder |

### 11. Uninstall

1. If you turned on "Start at sign-in", turn it off first.
2. Right-click the tray icon → "Quit".
3. Delete the wiip folder.
4. To remove your settings too, delete `%APPDATA%\wiip`.
