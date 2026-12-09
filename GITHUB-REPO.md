# GitHub repository description

Ready-to-publish text for the **PM3Studio-GitHub** source folder.
Repository name suggestion: **`pm3-studio`** (alternative: `PM3-Studio`).

## About / short description (English)

> Windows GUI for Proxmark3 (Iceman): HF/LF tags, MIFARE, dumps, sniffer,
> firmware updates and all 915 client commands. English and Russian UI.

Shorter variant for the GitHub “About” field (fits the 350-character limit):

> Graphical Windows front-end for the Proxmark3 (Iceman) client: HF/LF,
> MIFARE, dumps, sniffer, firmware update wizard and the complete command
> catalogue. English by default, Russian available.

## Описание репозитория (русский)

> Графическая оболочка для Proxmark3 (Iceman) под Windows: HF/LF-метки,
> MIFARE, дампы, сниффер, мастер прошивки и все 915 команд клиента.
> Интерфейс на английском (по умолчанию) и русском.

## Topics

```
proxmark3
proxmark3-gui
rfid
nfc
mifare
iceman
proxmark
lf-rfid
hf-rfid
windows
tkinter
python
gui
```

## Repository settings

| Field | Value |
|---|---|
| Name | `pm3-studio` |
| Description | Windows GUI for Proxmark3 (Iceman): HF/LF, MIFARE, dumps, sniffer, firmware updates and all 915 client commands. English and Russian UI. |
| Website | leave empty or link to the release page |
| License | MIT |
| Default branch | `main` |
| Releases | attach `PM3-Studio-1.0.1-win64.zip` |
| Topics | see the list above |

## Release 1.0.1 — release notes (English)

Title: **PM3 - studio 1.0.1 — Windows GUI for Proxmark3**

Body:

```markdown
Graphical front-end for the Proxmark3 (Iceman) client on Windows.

### Highlights
- English interface by default; Russian is available in
  **Settings → Interface → Interface language** and is applied without restart.
- Read/write HF 13.56 MHz and LF 125 kHz tags: MIFARE Classic/Ultralight/DESFire,
  ISO 14443-A/B, ISO 15693, FeliCa, iCLASS, LEGIC, EM4100, HID, Indala,
  AWID, ioProx, T55xx, Hitag and more.
- Tag scanner with parsed UID/ATQA/SAK and scan history.
- MIFARE key recovery (`chk`, `autopwn`, darkside/nested/hardnested),
  dump/restore, block writes, Magic cards.
- Dump browser with sector layout, search, import and writing back to a card.
- HF/LF sniffer with trace and sample saving.
- Step-by-step firmware update wizard with version comparison and verification.
- Live antenna tuning for LF and HF.
- Searchable catalogue of all 915 client commands, raw console, favourites.
- Automatic dumps after successful reads; persistent client session; live log.

### Downloads
- `PM3-Studio-1.0.1-win64.zip` — extract all files into one folder.

### Requirements
- Windows 10/11 (64-bit)
- Proxmark3 running Iceman firmware
- ProxSpace installed (default `D:\ProxSpace`)
- Python is **not** required

### Install
1. Extract the archive; keep `PM3-Studio.exe`, `PM3-Studio-Setup.exe`,
   `README-USER.txt` and `README-ПОЛЬЗОВАТЕЛЬ.txt` together.
2. Run `PM3-Studio-Setup.exe` (English by default, Russian selectable).
3. Connect the Proxmark3 over USB and start **PM3 - studio**.

### Notes
- The application does not replace `proxmark3.exe`; it starts the client and
  keeps one persistent session.
- Dumps, settings and logs are stored in `%APPDATA%\PM3Studio`.
- Firmware flashing is performed at your own risk; follow the wizard and do not
  disconnect USB while writing.

MIT License.
```

## Release 1.0.1 — описание релиза (русский)

Заголовок: **PM3 - studio 1.0.1 — графическая оболочка для Proxmark3**

```markdown
Графическая оболочка для клиента Proxmark3 (Iceman) под Windows.

### Возможности
- Интерфейс по умолчанию английский; русский включается в
  **Настройки → Интерфейс → Язык интерфейса** без перезапуска.
- Чтение и запись HF 13.56 МГц и LF 125 кГц: MIFARE Classic/Ultralight/DESFire,
  ISO 14443-A/B, ISO 15693, FeliCa, iCLASS, LEGIC, EM4100, HID, Indala,
  AWID, ioProx, T55xx, Hitag и другие.
- Сканер меток с разбором UID/ATQA/SAK и историей.
- Подбор ключей MIFARE (`chk`, `autopwn`, darkside/nested/hardnested),
  dump/restore, запись блоков, Magic-карты.
- Браузер дампов с разбивкой по секторам, поиском, импортом и записью на карту.
- HF/LF-сниффер с сохранением трасс и сэмплов.
- Мастер прошивки по шагам со сверкой версий и проверкой результата.
- Живая настройка антенн LF и HF.
- Поиск по каталогу из 915 команд клиента, консоль, избранное.
- Автосохранение дампов после успешного чтения, постоянная сессия, живой журнал.

### Загрузка
- `PM3-Studio-1.0.1-win64.zip` — распакуйте все файлы в одну папку.

### Требования
- Windows 10/11 (64-bit)
- Proxmark3 с прошивкой Iceman
- Установленный ProxSpace (по умолчанию `D:\ProxSpace`)
- Python **не** требуется

### Установка
1. Распакуйте архив; файлы `PM3-Studio.exe`, `PM3-Studio-Setup.exe`,
   `README-USER.txt` и `README-ПОЛЬЗОВАТЕЛЬ.txt` должны лежать вместе.
2. Запустите `PM3-Studio-Setup.exe` (по умолчанию английский, русский
   выбирается в правом верхнем углу).
3. Подключите Proxmark3 по USB и запустите **PM3 - studio**.

### Примечания
- Программа не заменяет `proxmark3.exe`, а запускает клиент и держит одну
  постоянную сессию.
- Дампы, настройки и журналы хранятся в `%APPDATA%\PM3Studio`.
- Прошивка выполняется на ваш риск; не отключайте USB во время записи.

Лицензия MIT.
```

## Publishing checklist

The folder `..\PM3Studio-GitHub` already contains the source, docs,
screenshots, license and `.gitignore`. Publish it with:

```bat
cd ..\PM3Studio-GitHub
git init
git add .
git commit -m "PM3 - studio 1.0.1"
git branch -M main
git remote add origin https://github.com/<user>/pm3-studio.git
git push -u origin main
```

Create the release archive from `..\PM3Studio\dist` (the installer is thin, so
all four files must be in the ZIP):

```text
PM3-Studio.exe
PM3-Studio-Setup.exe
README-USER.txt
README-ПОЛЬЗОВАТЕЛЬ.txt
```

Then either upload the ZIP on the GitHub “Releases” page or use GitHub CLI:

```bat
gh release create v1.0.1 PM3-Studio-1.0.1-win64.zip ^
  --title "PM3 - studio 1.0.1" ^
  --notes-file release-notes.md
```

Replace the highlights in `release-notes.md` with the English section above.
