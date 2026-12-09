PM3 - studio 1.0.1
Graphical front-end for Proxmark3 (Jaskorro client)
================================================================

CONTENTS
  1. What this is
  2. Installation
  3. First launch
  4. Main sections
  5. Dumps: saving and deleting
  6. Antenna tuning
  7. Where data is stored
  8. Troubleshooting
  9. Uninstalling


1. WHAT THIS IS
----------------------------------------------------------------
PM3 - studio is a Windows application that replaces the console Proxmark3
client with a convenient window. It starts proxmark3.exe from ProxSpace,
keeps one persistent session and presents the output in a readable form.

You need an installed ProxSpace (usually D:\ProxSpace) and a Proxmark3
connected over USB. The client itself is not bundled.

Any hardware supported by the Iceman client works: HF 13.56 MHz,
LF 125 kHz, MIFARE Classic/Ultralight/DESFire, iCLASS, FeliCa,
ISO 15693 and more. All 915 client commands are available in the
"All commands" section.

The interface is English by default. Russian is available in
Settings -> Interface -> "Interface language"; the change is applied
after pressing "Save" and does not require a restart.


2. INSTALLATION
----------------------------------------------------------------
1) Run PM3-Studio-Setup.exe.
2) Change the installation folder if needed (default:
   %LOCALAPPDATA%\Programs\PM3-Studio).
3) Keep "Desktop shortcut" and "Start menu shortcut" selected.
4) Press "Install".

The installer is English by default as well; use the language selector in
the top-right corner to switch it to Russian.

Administrator rights are not required: the application is installed into
the user profile. Installation takes a few seconds. Your antivirus may
scan the new file on first launch, which is normal.


3. FIRST LAUNCH
----------------------------------------------------------------
1) Connect the Proxmark3 over USB. A COM port appears in the system.
2) Start PM3 - studio.
3) The application finds proxmark3.exe and the Proxmark3 port
   (VID 9AC4 / 2D2D) automatically and connects in 2-5 seconds.
4) The header shows "COM6 · ready"; the live journal at the bottom shows
   the exchange with the client.

If the port was not detected, choose it manually in the header list.
If the client was not found, set the path in
"Settings -> Client proxmark3.exe" (usually
D:\ProxSpace\pm3\client\proxmark3.exe) and the ProxSpace root folder.


4. MAIN SECTIONS
----------------------------------------------------------------
Dashboard          device state, versions, quick actions
Tag scanner        hf search / lf search with parsed results and history
HF · 13.56 MHz     read and write 13.56 MHz cards
LF · 125 kHz       read and write 125 kHz tags (EM4100, T55xx, HID...)
MIFARE             keys, autopwn, dump/restore, block writes, DESFire
Dumps              saved files, preview and writing back to a card
Sniffer            capture HF/LF traffic and save traces
All commands       searchable reference of every client command
Console            raw commands, history, autocompletion
Firmware           step-by-step firmware update wizard
Settings           paths, port, folders, language, scale, autosave, antenna

The "Live journal" at the bottom is visible on every tab and shows the
client output. It can be collapsed to a single line (the newest line stays
visible).

INTERFACE LANGUAGE
  Settings -> "Interface" -> "Interface language": English or Russian.
  The language is applied immediately after pressing "Save"; no restart is
  needed.


4.1. STEP-BY-STEP FIRMWARE UPDATE
----------------------------------------------------------------
The "Firmware" section follows the Iceman instructions:

  Step 1. Connection. Connect the device over USB and press "Connect".
  Step 2. Version check. The application reads hw version and compares the
          client and firmware versions. If the client is newer, an update
          warning is shown.
  Step 3. Images. fullimage.elf and bootrom.elf are located automatically
          in D:\ProxSpace\pm3\armsrc\obj and pm3\bootrom\obj. You can also
          choose them manually.
  Step 4. Flashing. Press "Flash device" and confirm. Progress and the
          complete flasher output are shown. After writing, the device
          reboots and the application reconnects automatically; the
          "Verify after flashing" button compares the versions again.

  Important:
  • Do not disconnect USB during writing (1-2 minutes).
  • After flashing, the device may appear on a different COM port; select
    it in the port list.
  • The bootrom is flashed only for bootloader recovery and requires a
    separate checkbox (dangerous).


5. DUMPS: SAVING AND DELETING
----------------------------------------------------------------
Saving:
  • Every successful tag read (hf search, lf search, hf 14a info,
    lf em 410x read, etc.) is saved automatically to the dump folder as
    .json + .txt with the complete client output.
  • The "Scanner", "HF", "LF", "MIFARE" and "Console" tabs have a "DUMP"
    bar with a "Save dump" button. It is enabled after a successful read
    and creates an extra copy.
  • Autosave can be disabled in Settings -> "Save a dump automatically
    after a successful read".

  Important: "lf t55xx dump" writes a file only when ALL blocks of the tag
  have been read. This is impossible for simple EM4100 tags, so the client
  silently writes nothing; the application reports this and offers to save
  the read result with the button.

Deleting:
  1) Open the "Dumps" section.
  2) Select one or more files (Ctrl+click for multiple).
  3) Press "Delete selected" (or the Delete key).
  4) Confirm the deletion.

  Files are deleted without the Recycle Bin and cannot be restored.
  Writing to a card and deleting always require confirmation.


6. ANTENNA TUNING
----------------------------------------------------------------
Settings -> "Antenna" block:

  "Tune LF antenna" runs hw tune and shows the coil voltage with a large
  indicator. Turn the trimmer capacitor on the LF antenna with a plastic
  screwdriver until the indicator turns green (usually 20-30 V). Enable
  "Measure continuously" to see changes in real time.

  "Check HF antenna" measures 13.56 MHz. The HF antenna has no trimmer:
  if the voltage is below 20 V, check the antenna connector, remove cards
  and metal near the board.

  A tag lying on the antenna distorts the measurement; remove it before
  tuning.


7. WHERE DATA IS STORED
----------------------------------------------------------------
  %APPDATA%\PM3Studio\dumps         dumps and reports
  %APPDATA%\PM3Studio\logs          client session logs
  %APPDATA%\PM3Studio\error.log     application errors
  %APPDATA%\PM3Studio\settings.json settings

These files remain after uninstalling; delete them manually if needed.


8. TROUBLESHOOTING
----------------------------------------------------------------
"Proxmark3 client not found"
    Set the path to proxmark3.exe in Settings (usually
    D:\ProxSpace\pm3\client\proxmark3.exe).

"Device not found"
    Check the USB cable and the COM port in Device Manager, then choose
    the port manually in the window header.

The client exits immediately after start
    A DLL from ProxSpace is missing: set the correct "ProxSpace root"
    (the folder containing msys2 and pm3).

Port is busy
    Close another client copy or terminal, then reconnect USB.

"Failed to extract ... Permission denied" when starting the .exe
    The antivirus does not allow the application to unpack into the
    temporary folder. Add the file to the antivirus exclusions or
    reinstall the application.

Flashing does not start
    D:\ProxSpace\pm3\armsrc\obj must contain fullimage.elf - build the
    firmware in ProxSpace.

Error details: %APPDATA%\PM3Studio\logs and error.log.


9. UNINSTALLING
----------------------------------------------------------------
Option 1: Windows Settings -> Apps -> PM3 - studio -> Uninstall.
Option 2: "Start" -> right-click PM3 - studio -> Uninstall.
Option 3: in the installation folder run
          PM3-Studio.exe --uninstall

Shortcuts and the program folder are removed. Dumps and settings in
%APPDATA% remain.

----------------------------------------------------------------
PM3 - studio 1.0.1 · Jaskorro client · Proxmark3 (Iceman)
