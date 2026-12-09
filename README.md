# PM3 - studio

A graphical Windows front-end for the **Proxmark3 (Iceman)** client: read and
write HF/LF tags, work with MIFARE Classic/Ultralight/DESFire, recover keys,
browse dumps, capture traffic, update firmware and use every client command
without typing into a console.

Jaskorro client v1.0.1 · English interface by default, Russian available

![PM3 - studio](docs/screenshots/dashboard.png)

## Requirements

| Component | Requirement |
|---|---|
| Proxmark3 | any clone or original running Iceman firmware |
| ProxSpace | `D:\ProxSpace` by default (the path can be changed in Settings) |
| Client | `D:\ProxSpace\pm3\client\proxmark3.exe` — the GUI starts it automatically |
| OS | Windows 10/11; Python is not required (bundled into the `.exe`) |

PM3 - studio does **not** replace the Proxmark3 client. It starts
`proxmark3.exe`, keeps one persistent session and sends commands through
stdin/stdout, so it works with any hardware supported by the client itself.

## Install and run

1. Download `PM3-Studio-Setup.exe` together with `PM3-Studio.exe`,
   `README-USER.txt` and `README-ПОЛЬЗОВАТЕЛЬ.txt` (they must be in the same
   folder — the installer is intentionally thin).
2. Run the installer. English is selected by default; use the language
   selector in the top-right corner for Russian.
3. Connect the Proxmark3 over USB and start **PM3 - studio**.
4. The application finds `proxmark3.exe` and the Proxmark3 COM port
   (VID `9AC4` / `2D2D`) automatically and connects in 2–5 seconds. If the
   port is not detected, select it in the window header.

No device at hand? Choose **“No device (offline)”** in the port list: the
command reference, dump browser and file tools remain available.

## Language

The application and the installer start in **English**. Switch the interface
at **Settings → Interface → Interface language**; the change is applied
immediately after **Save** and does not require a restart. The choice is
stored in `%APPDATA%\PM3Studio\settings.json`.

Settings written by earlier 1.0.x builds (which defaulted to Russian) are
migrated to English once; later user choices are preserved.

## Sections

| Section | What it does |
|---|---|
| **Dashboard** | device state, client/firmware/FPGA versions, quick actions, last read |
| **Tag scanner** | `hf search` / `lf search`, parsed result (type, UID, ATQA, SAK), scan history, dump |
| **HF · 13.56 MHz** | ISO 14443-A/B, ISO 15693, FeliCa, iCLASS, LEGIC, Topaz, NFC Type 1/2/4, read and write |
| **LF · 125 kHz** | EM4100, HID, Indala, AWID, ioProx, T55xx, Hitag and other protocols |
| **MIFARE** | `info`, `chk`, `autopwn`, darkside/nested/hardnested, dump/restore, block writes, Magic cards, Ultralight/NTAG, DESFire |
| **Dumps** | preview `.bin`/`.json`/`.eml` with sector layout, search, import, write a dump back to a card |
| **Sniffer** | `hf sniff`, `hf 14a sniff`, `hf iclass sniff`, `lf sniff`, save traces and samples |
| **All commands** | catalogue of 915 client commands: search, categories, help, history, favourites, run |
| **Console** | raw commands, Tab autocompletion, history, “Stop” (sends Enter) |
| **Firmware** | update wizard: connect, compare client and firmware versions, locate `fullimage.elf`/`bootrom.elf`, flash with progress and verify |
| **Settings** | client and ProxSpace paths, port, folders, language, scale, confirmations, dump autosave, antenna tuning |

## Highlights

- **Live journal at the bottom.** Client output is visible on every tab; collapse
  it to one line (the newest line stays visible) and expand it back.
- **Automatic dumps.** Every successful read (`hf search`, `hf 14a info`,
  `lf em 410x read`, `hf mf info`, etc.) is saved to the dump folder as `.json`
  + `.txt` with the full client output. Scanner, HF, LF and MIFARE pages also
  have a **Save dump** bar that is enabled after a successful read.
- **Files written by the client.** After `hf mf dump -f …` the application
  notices new `.bin`/`.json`/`.eml` files, shows a notification and refreshes
  the dump list.
- **Step-by-step firmware update.** Connect → compare versions → choose images
  (`fullimage.elf` / `bootrom.elf` are found in ProxSpace automatically) →
  flash with progress and verify afterwards.
- **Antenna tuning.** **Settings → Antenna**: live `lf tune` / `hf tune`
  measurement with a large indicator, a quality verdict and a hint about what
  to adjust. “Measure continuously” shows changes in real time.
- **Dump deletion.** Select one or several files in **Dumps** and press
  **Delete selected** (or the `Delete` key) — with confirmation.
- **Persistent session.** The client starts once; commands run without
  reconnecting, and **Stop** sends Enter, which stops `hf tune`, `lf sniff`,
  emulation and other long-running commands.
- **Output parsing.** `search` results become a tag card with UID, ATQA, SAK
  and a detected card type; `hw version` becomes a version table.
- **Safety.** Writing to a card, flashing and deleting dumps require
  confirmation; fields are validated before sending (hex length, ranges).
- **Logs.** Client sessions go to `%APPDATA%\PM3Studio\logs`, dumps to
  `%APPDATA%\PM3Studio\dumps`.

## Screenshots

| Dashboard | Scanner | All commands |
|---|---|---|
| ![](docs/screenshots/dashboard.png) | ![](docs/screenshots/scanner.png) | ![](docs/screenshots/commands.png) |

| MIFARE | Dumps | Firmware |
|---|---|---|
| ![](docs/screenshots/mifare.png) | ![](docs/screenshots/dumps.png) | ![](docs/screenshots/firmware.png) |

## Hotkeys

| Keys | Action |
|---|---|
| `Ctrl+1…9`, `Ctrl+0` | switch between sections |
| `Ctrl+K` | search all commands |
| `Ctrl+F` | focus the filter of the current section |
| `F5` | refresh the page and the port list |
| `Esc` | hide the notification |
| `Tab` / `↑` / `↓` | autocompletion and history in the console |

## Build from source

Python 3.14 with Tk is required. The application itself uses only the standard
library; PyInstaller is needed for packaging.

```bat
python -m pip install -r requirements-dev.txt
python tools\build.py --clean            :: dist\PM3-Studio.exe
python tools\build_installer.py --clean  :: dist\PM3-Studio-Setup.exe + readmes
```

The result is `dist\PM3-Studio.exe` (one file, ~12 MB, Python inside).

The installer `dist\PM3-Studio-Setup.exe` installs into
`%LOCALAPPDATA%\Programs\PM3-Studio`, creates shortcuts and registers an
uninstall entry. It does not embed the application: `PM3-Studio.exe` and the
readmes must be in the same folder as the setup executable.

Silent installation (used by automated tests):

```bat
dist\PM3-Studio-Setup.exe --silent --dir "C:\temp\PM3" --no-run
dist\PM3-Studio-Setup.exe --silent --lang ru --dir "C:\temp\PM3" --no-run
```

Uninstall via **Settings → Apps → PM3 - studio** or
`PM3-Studio.exe --uninstall`.

## Tests

```bat
python app.py --selftest       :: build all pages and check resources
python tools\selftest.py       :: parsers, workflows, UI pages
python tools\langcheck.py      :: no untranslated Russian text in English mode

python app.py --smoke --port COM6    :: with a connected device
python tools\devcheck.py --port COM6
```

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| “Proxmark3 client not found” | set the path to `proxmark3.exe` in **Settings → Connection** |
| “Device not found” | try another USB cable/port, check the COM port in Device Manager, select it manually |
| Client exits immediately | a DLL from `msys2\mingw64\bin` is missing — set the correct **ProxSpace root** |
| Port is busy | close another client copy or terminal, reconnect USB |
| Flashing does not start | `D:\ProxSpace\pm3\armsrc\obj` must contain `fullimage.elf` (build the firmware in ProxSpace) |
| “Failed to extract ... Permission denied” | antivirus or policy blocks unpacking into `%TEMP%` — add the file to exclusions or point `TEMP` to a normal folder |

Error logs: `%APPDATA%\PM3Studio\error.log` and `%APPDATA%\PM3Studio\logs`.

## Data folders

```
%APPDATA%\PM3Studio\dumps         dumps and reports
%APPDATA%\PM3Studio\logs          client session logs
%APPDATA%\PM3Studio\session       client working directory
%APPDATA%\PM3Studio\settings.json settings
```

## Documentation

- [User guide (English)](installer/README-USER.txt)
- [Руководство пользователя (русский)](installer/README-ПОЛЬЗОВАТЕЛЬ.txt)
- [README на русском](README.ru.md)
- [AI/developer notes](installer/README-AI-AGENT.md)

## License

MIT — see [LICENSE](LICENSE).
