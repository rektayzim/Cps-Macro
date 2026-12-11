# CPS Macro

A lightweight, zero-dependency **Hold-to-Click** auto clicker for Windows with low-latency timing.

Built with Python 3, Tkinter, and direct Win32 API calls (`SetWindowsHookExW` / `SendInput`). No installer required — double-click `CPSMacro.exe` and the UI opens immediately.

## Features

- **Hold-to-Click Engine:** When enabled, holds down the left mouse button to click continuously at the target rate and stops the instant you release it.
- **High-Precision Timing:** Uses `perf_counter` with hybrid sleep/spin-wait for stable 1–100 CPS output (quick presets: `10`, `15`, `20`, `30`, `50`).
- **Random Jitter:** Adjustable `0% – 30%` interval variance for more natural click timing.
- **Live CPS Counter:** Real-time measured clicks per second and status indicator (`KAPALI` / `HAZIR` / `TIKLIYOR`).
- **Customizable Hotkey:** Defaults to `F6` and can be rebound to any key from the UI (`ESC` to cancel).
- **Safe UI Guard:** Automatically pauses clicking whenever the cursor is over the CPS Macro window.
- **Persistent Settings:** Preferences are saved automatically to `%APPDATA%\CPSMacro\config.json`.

## Download & Usage

Download **`CPSMacro.exe`** from the [Releases](https://github.com/rektayzim/CPSMacro/releases) page and run it directly — no installation needed.

You can verify the download integrity with `SHA256SUMS.txt`.

## Running & Building from Source

### Run directly with Python (Python 3.10+ on Windows)

No third-party packages required:

```powershell
pythonw cps_macro.pyw
```

### Build standalone EXE

Requirements: Python 3.12+, `pyinstaller`.

```powershell
.\build.ps1
```

Outputs a single-file `CPSMacro.exe` and `SHA256SUMS.txt` in `dist/`.

## License

[GPL3](LICENSE) — © 2026 rektayzim
