# PM3 - studio — README для ИИ-агента

Документ для агента, который продолжит работу над проектом. Описывает
устройство, сборку, проверки и подводные камни. Пользовательские инструкции
лежат рядом: `README-USER.txt` (английская) и `README-ПОЛЬЗОВАТЕЛЬ.txt`
(русская).

## 1. Что это

Графическая оболочка (Python + Tkinter) для консольного клиента Proxmark3
(Iceman). Приложение не общается с устройством напрямую: оно запускает
`proxmark3.exe` из ProxSpace, держит с ним один долгоживущий процесс и
передаёт команды через stdin, разбирая stdout.

- Имя: **PM3 - studio**
- Версия: **1.0.1** (`pm3gui/__init__.py`)
- Подпись в интерфейсе: **Jaskorro client v1.0.1**
- Язык по умолчанию: **английский** (`Settings.language = "en"`, `i18n.LANG = "en"`)
- Целевая ОС: Windows 10/11, Python 3.14, Tk 8.6
- Внешних зависимостей у приложения нет (только stdlib); PyInstaller нужен
  только для сборки.

## 2. Карта файлов

```
app.py                     точка входа, --selftest/--smoke/--uninstall
pm3gui/
  __init__.py              имя и версия
  config.py                пути %APPDATA%\PM3Studio, dataclass Settings
  detect.py                поиск ProxSpace/клиента, COM-порты (кэш + async)
  session.py               процесс proxmark3.exe, очередь команд, маркеры
  parsing.py               парсеры вывода (карта, hw version, hexdump)
  catalog.py               каталог команд из data/commands.json
  reader.py                распознавание команд чтения и сохранение дампов
  workflows.py             описание кнопок-сценариев (команды + поля)
  antenna.py               парсер hw tune и оценка качества антенны
  ui/
    mainwindow.py          окно, навигация, события сессии, автосохранение
    docklog.py             нижняя панель «Живой журнал» (все вкладки)
    dumpbar.py             полоса «ДАМП» с кнопкой сохранения
    console.py             LogView / ConsoleView (ANSI, история)
    forms.py               рендер Workflow в форму и запуск
    widgets.py             кнопки, карточки, скролл-фрейм, переключатели
    theme.py               палитра и шрифты
    antenna.py             диалог настройки антенны (hw tune)
    pages/                 экраны приложения
      dashboard.py scanner.py hf.py lf.py mifare.py dumps.py
      sniffer.py commands.py console.py firmware.py settings.py
tools/
  build.py                 сборка приложения (PyInstaller, onefile)
  devcheck.py              проверки с живым устройством
  selftest.py              офлайн-проверки парсеров/UI
  screenshots.py, shot.py  снимки страниц (PrintWindow)
  demo_shot.py             снимок живой сессии с меткой
  wincheck.py              запуск собранного exe и поиск окна
installer/
  setup_app.py             установщик (Tk, EN/RU, английский по умолчанию)
  README-USER.txt          инструкция пользователя (English)
  README-ПОЛЬЗОВАТЕЛЬ.txt  инструкция пользователя (русский)
  README-AI-AGENT.md       этот файл
README.md                  основная документация (English, для GitHub)
README.ru.md               то же на русском
GITHUB-REPO.md             описание репозитория, topics и релиза
assets/app.ico, app.png    иконка приложения
docs/screenshots/          скриншоты для README
```

`PM3Studio-GitHub/` — отдельная папка-экспорт с исходниками, лицензией,
`.gitignore` и документацией, готовая для `git init` и публикации.

## 3. Как работает сессия (важно)

`Pm3Session` (pm3gui/session.py) запускает клиент так:

```
proxmark3.exe COM6 -f --incognito
```

- `-f` — построчный сброс вывода, иначе пайп буферизуется.
- `--incognito` — без файла предпочтений.
- Команда пишется в stdin, а сразу за ней — `rem <маркер>`; когда в выводе
  появляется маркер, команда считается завершённой. Маркер не показывается
  в интерфейсе.
- Интерактивные команды (`hf mf sim`, `lf tune`, `hf sniff`, …) перечислены
  в `INTERACTIVE_PREFIXES`: маркер им не отправляется, а «Стоп» пишет Enter
  и только потом маркер.
- Команды до первого приглашения клиента теряются, поэтому `send()`
  возвращает False и пишет notice, пока `_got_initial` не выставлен.
- После «Стоп» на «зависшей» команде срабатывает watchdog и клиент
  перезапускается (`restart`). Поэтому перед следующей командой нужно
  дождаться `session.ready`.

## 4. UI-соглашения

- Исходные строки интерфейса пишутся по-русски; при английском языке
  `i18n` подменяет их на лету (см. раздел 7). По умолчанию включён английский.
- Шрифты и цвета — только из `ui/theme.py`.
- Любая новая страница наследует `Page` (`ui/pages/base.py`): `key`,
  `title`, `subtitle`, метод `build()`, хуки `on_show`, `on_session_event`,
  `on_last_read`, `on_settings_changed`.
- Страницы регистрируются в `ui/pages/__init__.py` (PAGE_CLASSES).
- Постоянные элементы (живой журнал) живут в `MainWindow`, а не в страницах.
- Долгие операции (порты, копирование) — в отдельном потоке, результат
  возвращается через очередь и `after`, Tk из чужих потоков не трогать.
- Ошибки не должны ронять окно: обработчики оборачиваются в try/except,
  пользователю показывается `app.notify(...)` / `app.error(...)`.

## 5. Дампы

- `reader.is_read_command(cmd)` — эвристика: команда в диапазоне hf/lf/nfc
  и содержит глагол search/info/reader/read/detect/dump.
- `reader.make_result` → `ReadResult` (команда, диапазон, `CardInfo`, сырой
  вывод, время, порт).
- `reader.save_read_dump` пишет `<band>-<kind>-<id>-<timestamp>.json` и
  `.txt`; при совпадении имени добавляет `-2`, `-3`.
- `MainWindow._after_command` вызывается на каждое завершение команды:
  1) сравнивает список файлов в папке дампов (файлы клиента) и уведомляет;
  2) если команда «читающая» — запоминает `last_read`, обновляет полосы
     «ДАМП» и (при `settings.auto_save_dump`) сохраняет дамп;
  3) если это была команда `dump`, а файлов не появилось — объясняет,
     что клиент не смог прочитать все блоки.
- `MainWindow.save_last_dump(force=True)` — ручное сохранение с новым
  именем (не перезаписывает автоматически сохранённый файл).
- Ограничение клиента: `lf t55xx dump` сохраняет файл только при успешном
  чтении всех 12 блоков; на EM4100-метках это не так, поэтому файла нет.

## 6. Настройка антенны

`pm3gui/antenna.py` парсит `hw tune`:

```
125.00 kHz ........... 27.53 V
125.00 kHz optimal.... 27.53 V
LF antenna............ ok
13.56 MHz............. 21.60 V
HF antenna ( ok )
```

`TuneDialog` (ui/antenna.py) повторяет `hw tune` (авторежим — раз в ~2 с),
показывает напряжение, оценку (ok / marginal / unusable) и полосу.
Пороговые значения — константы в `pm3gui/antenna.py`.

## 7. Язык интерфейса (i18n)

Исходный текст в коде всегда русский, язык по умолчанию — английский.
`pm3gui/i18n.py` при английском языке подменяет тексты виджетов:

- `Settings.language = "en"` и `i18n.LANG = "en"` — значения по умолчанию;
- `settings_version = 2`: настройки без версии (1.0.1) один раз переводятся
  на английский и сохраняются; дальнейший выбор пользователя не трогается;
- словарь `pm3gui/data/i18n_en.json` — плоский объект «русская строка → английская»;
- `i18n.tr(text)` — точный поиск, затем правила-регэкспы для динамических строк
  (числа, статусы, «Читать …», «сохранён»), суффикс обязательного поля ` *`,
  префикс `  ·  ` и «UPPER CASE» вариант;
- `i18n.sweep(root)` — обход дерева виджетов (Label/Button/Checkbutton/
  Treeview-заголовки/заголовки окон) и подмена текста; исходная строка
  запоминается в `widget._i18n_ru`, поэтому переключение работает в обе стороны;
- `MainWindow._tick` вызывает `sweep` каждые ~600 мс при английском языке —
  так переводятся и строки, появившиеся из обработчиков событий;
- `MainWindow.apply_language()` вызывается из `apply_settings`, когда
  `settings.language` изменился; страницы получают `on_settings_changed`.

Особые случаи:

- значения `ttk.Combobox` не входят в `sweep`; в формах workflow они
  переводятся в `ui/forms.py` (`i18n.tr` + `WorkflowCard.apply_language`);
  порты и масштаб переводятся вручную в `settings.py`;
- пункты `Treeview` (категории команд, избранное) переводятся в
  `pages/commands.py` при построении и в `on_settings_changed`;
- системные сообщения консоли и нижнего журнала проходят через
  `i18n.tr` в `append_system`, а `messagebox` — через `i18n.tr` в месте вызова;
- сохранённые дампы — пользовательские данные; старые файлы с `LF 125 кГц`
  показываются как есть (при выводе подставляется `kHz`).

Как добавить перевод: дописать пару в `i18n_en.json` (ключ — точная строка из
кода, включая пробелы и «…»). Для строк с подстановкой — правило в
`i18n._RULES`. Проверка:

```bat
python tools\extract_ast.py   :: все русские строки из AST
python tools\langcheck.py     :: обход всех страниц в английском режиме
```

`langcheck.py` должен выдавать `untranslated strings: 0`.

## 8. Мастер прошивки (`ui/pages/firmware.py`)

Четыре шага, как в инструкции Iceman:

1. Подключение: кнопки connect и `hw version`.
2. Проверка версий: `parse_hw_version` → сравнение client и OS; вердикт.
3. Образы: автопоиск `pm3/armsrc/obj/fullimage.elf` и `pm3/bootrom/obj/bootrom.elf`.
4. Прошивка: `proxmark3.exe <port> --flash [--unlock-bootloader] --image … [--force]`,
   прогресс парсится из вывода (`%` или `N/M blocks`), затем автопереподключение
   и проверка версий.

Прошивка не запускается автоматически ни в одном тесте — только по кнопке с
подтверждением. Проверяйте UI через `--selftest` и скриншоты, не нажимая
«Прошить устройство» на реальном железе без необходимости.

## 9. Сборка

```bat
python -m pip install pyinstaller
python tools\build.py --clean          :: dist\PM3-Studio.exe
python tools\build_installer.py --clean :: dist\PM3-Studio-Setup.exe + readme
```

`tools/build.py` собирает `--onefile --windowed`; данные — `commands.json`
и `app.ico`. Установщик **не встраивает** приложение: `PM3-Studio.exe`,
`PM3-Studio-Setup.exe` и оба readme должны лежать в одной папке.
`tools/build_installer.py` собирает setup, кладёт в `dist/` английский и
русский readme (UTF-8 с BOM) и `README-AI-AGENT.md`.

Установщик двуязычный, по умолчанию английский; язык переключается в
правом верхнем углу. Он копирует `PM3-Studio.exe` и readme выбранного
языка, делает ярлыки (Рабочий стол, Пуск) и пишет ключ удаления в HKCU.
Тихий режим для тестов:

```bat
dist\PM3-Studio-Setup.exe --silent --dir "C:\temp\PM3test" --no-run
dist\PM3-Studio-Setup.exe --silent --lang ru --dir "C:\temp\PM3test" --no-run
```

Удаление — `PM3-Studio.exe --uninstall` (или «Параметры → Приложения»).

## 10. Проверки

| Команда | Что проверяет |
|---|---|
| `python app.py --selftest` | 11 страниц, каталог, ресурсы, пути |
| `python tools\selftest.py` | парсеры, workflow, офлайн-сессия, UI |
| `python tools\langcheck.py` | нет непереведённого русского в английском UI |
| `python tools\devcheck.py --port COM6` | подключение, команды, скан, дампы, антенна |
| `python tools\screenshots.py` | рендер всех страниц в `shots/` |
| `python app.py --smoke --port COM6` | сквозной скан через собранный код |

`devcheck.py` пишет отчёт в `devcheck.json`. Ожидаемый результат на
устройстве с EM4100: 20+ проверок PASSED.

## 11. Подводные камни окружения

- Песочница DSH не даёт запускать `proxmark3.exe` и `PM3-Studio.exe`
  (onefile распаковывается в %TEMP%), поэтому проверки с устройством
  выполняются только с `danger-full-access`.
- PyInstaller создаёт pipe для изолированного анализа — под песочницей
  падает с `PermissionError`; сборка тоже требует полных прав.
- `Start-Process -Wait` для windowed exe в песочнице зависает: процесс
  показывает диалог «Failed to extract …». Проверять запуск лучше через
  `tools/wincheck.py` или по `%APPDATA%\PM3Studio\startup.log`.
- Кириллица в выводе `python` в PowerShell выглядит как «кракозябры»
  (кодовая страница консоли), в интерфейсе и логах всё в UTF-8 — это не баг.
- `Get-Process` внутри песочницы не видит процессы, запущенные с полными
  правами.

## 12. Как добавить функцию

Новый сценарий чтения/записи:
1) добавьте `Workflow` в `pm3gui/workflows.py` (template + поля);
2) он сам появится на странице HF/LF/MIFARE (если добавлен в список);
3) если команда читает метку, проверьте `is_read_command` — дамп
   сохранится автоматически.

Новая страница:
1) `pm3gui/ui/pages/<name>.py` с классом-наследником `Page`;
2) импорт и запись в `PAGE_CLASSES` + `NAV_SECTIONS` в `mainwindow.py`;
3) проверка `python app.py --selftest` (ожидается 11 страниц — обновите
   число в selftest).

## 13. Стиль кода

- Python 3.14, `from __future__ import annotations`, type hints в новых
  функциях.
- Никаких внешних библиотек в рантайме.
- Комментарии и docstring — по-английски, пользовательские строки —
  по-русски.
- Файлы в UTF-8 без BOM, отступы 4 пробела, длина строки ~100.

## 14. Что осталось за кадром

- Прошивка (`firmware.py`) реализована, но на реальном устройстве не
  перепроверялась — не запускайте без предупреждения пользователю.
- REST/API и работа по сети не поддерживаются — только локальная сессия.
- Каталог команд (`data/commands.json`) сгенерирован из клиента
  `v4.21611`; при обновлении клиента его нужно перегенерировать
  (`tools/build_catalog.py`).
