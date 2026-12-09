"""Curated GUI workflows built on top of the Proxmark3 command line."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

SIZE_OPTIONS = [
    ("MIFARE Classic 1K (S50)", "--1k"),
    ("MIFARE Classic 2K", "--2k"),
    ("MIFARE Classic 4K (S70)", "--4k"),
    ("MIFARE Mini (S20)", "--mini"),
]

KEYTYPE_OPTIONS = [("Ключ A (по умолчанию)", ""), ("Ключ B", "-b")]


@dataclass
class Field:
    key: str
    label: str
    kind: str = "text"  # text | hex | int | combo | check | savefile | openfile | dir
    default: Any = ""
    options: list[tuple[str, str]] = field(default_factory=list)
    arg: str = ""
    optional: bool = False
    placeholder: str = ""
    hint: str = ""
    width: int = 32
    hex_lens: tuple[int, ...] = ()
    min: int | None = None
    max: int | None = None

    @property
    def required(self) -> bool:
        return not self.optional and self.kind not in ("check", "combo")

    def resolved_default(self, dump_dir: str) -> Any:
        if isinstance(self.default, str):
            return (
                self.default.replace("{DUMPDIR}", dump_dir)
                .replace("{TIMESTAMP}", datetime.now().strftime("%Y%m%d_%H%M%S"))
            )
        return self.default


@dataclass
class Workflow:
    id: str
    title: str
    template: str
    fields: list[Field] = field(default_factory=list)
    desc: str = ""
    danger: bool = False
    interactive: bool = False
    note: str = ""
    group: str = ""

    def blank_values(self, dump_dir: str) -> dict[str, Any]:
        return {f.key: f.resolved_default(dump_dir) for f in self.fields}

    def render(self, values: dict[str, Any]) -> str:
        cmd = self.template
        for f in self.fields:
            raw = values.get(f.key, "")
            token = "{" + f.key + "}"
            if f.kind == "check":
                repl = f.arg if raw else ""
            elif raw is None or str(raw).strip() == "":
                repl = ""
            elif f.arg:
                repl = f.arg.replace("{value}", str(raw).strip())
            elif f.kind in ("savefile", "openfile", "dir"):
                repl = f'"{str(raw).strip()}"'
            else:
                repl = str(raw).strip()
            cmd = cmd.replace(token, repl)
        cmd = re.sub(r"[ \t]+", " ", cmd).strip()
        return cmd

    def validate(self, values: dict[str, Any]) -> str:
        for f in self.fields:
            raw = values.get(f.key, "")
            text = str(raw).strip()
            if f.kind == "check":
                continue
            if not text:
                if f.required:
                    return f"Заполните поле «{f.label}»"
                continue
            if f.kind in ("hex",):
                clean = re.sub(r"\s+", "", text).replace("0x", "").replace("0X", "")
                if not re.fullmatch(r"[0-9A-Fa-f]+", clean):
                    return f"«{f.label}»: ожидаются шестнадцатеричные символы"
                if len(clean) % 2:
                    return f"«{f.label}»: нечётное количество hex-символов"
                if f.hex_lens and len(clean) not in f.hex_lens:
                    variants = ", ".join(str(x) for x in f.hex_lens)
                    return f"«{f.label}»: длина должна быть {variants} hex-символов"
            elif f.kind == "int":
                try:
                    num = int(text, 10)
                except ValueError:
                    return f"«{f.label}»: нужно целое число"
                if f.min is not None and num < f.min:
                    return f"«{f.label}»: минимум {f.min}"
                if f.max is not None and num > f.max:
                    return f"«{f.label}»: максимум {f.max}"
        return ""


def _size(default: str = "--1k") -> Field:
    return Field("size", "Тип карты", "combo", default=default, options=SIZE_OPTIONS)


def _keytype(default: str = "") -> Field:
    return Field("keytype", "Тип ключа", "combo", default=default, options=KEYTYPE_OPTIONS)


def _key(optional: bool = True) -> Field:
    return Field(
        "key",
        "Ключ (12 hex)",
        "hex",
        default="",
        arg="-k {value}",
        optional=optional,
        hex_lens=(12,),
        placeholder="FFFFFFFFFFFF",
        hint="6 байт, например FFFFFFFFFFFF",
    )


def _password() -> Field:
    return Field(
        "pwd",
        "Пароль T55xx (8 hex)",
        "hex",
        default="",
        arg="-p {value}",
        optional=True,
        hex_lens=(8,),
        placeholder="11223344",
        hint="Только если карта защищена паролем",
    )


def _save_dump(name: str, filename: str = "{DUMPDIR}/hf-mf-{TIMESTAMP}-dump.bin") -> Field:
    return Field(
        "file",
        name,
        "savefile",
        default=filename,
        arg='-f "{value}"',
        placeholder="C:\\...\\dump.bin",
    )


def _open_file(name: str, hint: str = "") -> Field:
    return Field(
        "file",
        name,
        "openfile",
        default="",
        arg='-f "{value}"',
        placeholder="Выберите файл…",
        hint=hint,
    )


# --------------------------------------------------------------------------- HF
HF_WORKFLOWS: list[Workflow] = [
    Workflow(
        "hf_search",
        "Найти HF-метку",
        "hf search",
        desc="Автоматически определяет протокол и тип карты на 13.56 МГц.",
        group="Поиск",
    ),
    Workflow(
        "hf_14a_info",
        "Информация ISO 14443-A",
        "hf 14a info",
        desc="UID, ATQA, SAK, поддержка ISO 14443-4 и определение типа карты.",
        group="ISO 14443",
    ),
    Workflow(
        "hf_14a_reader",
        "Читать ISO 14443-A",
        "hf 14a reader",
        desc="Непрерывное чтение UID карт ISO 14443-A.",
        group="ISO 14443",
    ),
    Workflow(
        "hf_14b_reader",
        "Читать ISO 14443-B",
        "hf 14b reader",
        desc="Чтение карт ISO 14443-B (например, некоторые проездные).",
        group="ISO 14443",
    ),
    Workflow(
        "hf_15_info",
        "Информация ISO 15693",
        "hf 15 info {scan} {opt}",
        fields=[
            Field("scan", "Сканировать все метки", "check", arg="-*"),
            Field("opt", "Установить OPTION-флаг", "check", arg="-o"),
        ],
        desc="Данные ISO 15693 / ICODE / Tag-it.",
        group="ISO 15693",
    ),
    Workflow(
        "hf_felica_reader",
        "Читать FeliCa",
        "hf felica reader",
        desc="Японские карты FeliCa (Suica и др.).",
        group="Другие протоколы",
    ),
    Workflow(
        "hf_iclass_info",
        "Информация iCLASS",
        "hf iclass info",
        desc="Picopass / iCLASS: UID, конфигурация, ключи.",
        group="Другие протоколы",
    ),
    Workflow(
        "hf_legic_reader",
        "Читать LEGIC",
        "hf legic reader",
        desc="Чтение LEGIC prime / advant.",
        group="Другие протоколы",
    ),
    Workflow(
        "hf_topaz_reader",
        "Читать Topaz",
        "hf topaz reader",
        desc="NFC Type 1 / Topaz / Jewel.",
        group="Другие протоколы",
    ),
    Workflow(
        "hf_fudan_reader",
        "Читать Fudan",
        "hf fudan reader",
        desc="Карты на базе Fudan FM11RF08.",
        group="Другие протоколы",
    ),
    Workflow(
        "hf_mfu_info",
        "Информация Ultralight / NTAG",
        "hf mfu info {key}",
        fields=[
            Field(
                "key",
                "Ключ (необязательно)",
                "hex",
                default="",
                arg="-k {value}",
                optional=True,
                placeholder="AABBCCDD",
                hint="4 байта для NTAG/EV1, 16 байт для UL-C/AES",
            )
        ],
        desc="Определение типа NTAG / MIFARE Ultralight и защит.",
        group="NFC-метки",
    ),
    Workflow(
        "hf_mfdes_info",
        "Информация DESFire",
        "hf mfdes info",
        desc="UID и параметры карты MIFARE DESFire.",
        group="NFC-метки",
    ),
    Workflow(
        "nfc_type2_read",
        "NDEF: NFC Type 2",
        "nfc type2 read",
        desc="Чтение NDEF-сообщений с NTAG / Ultralight.",
        group="NFC / NDEF",
    ),
    Workflow(
        "nfc_type4a_read",
        "NDEF: NFC Type 4A",
        "nfc type4a read",
        desc="Чтение NDEF с ISO 14443-A Type 4.",
        group="NFC / NDEF",
    ),
    Workflow(
        "nfc_type4b_read",
        "NDEF: NFC Type 4B",
        "nfc type4b read",
        desc="Чтение NDEF с ISO 14443-B Type 4.",
        group="NFC / NDEF",
    ),
    Workflow(
        "nfc_mf_cread",
        "NDEF: MIFARE Classic",
        "nfc mf cread",
        desc="Чтение NDEF с MIFARE Classic.",
        group="NFC / NDEF",
    ),
    Workflow(
        "hf_tune",
        "Настройка антенны HF",
        "hf tune {style}",
        fields=[
            Field(
                "style",
                "Вид индикации",
                "combo",
                default="--mix",
                options=[("Смешанный", "--mix"), ("Полоса", "--bar"), ("Значения", "--value")],
            )
        ],
        desc="Непрерывное измерение резонанса HF-антенны. Остановите кнопкой «Стоп».",
        interactive=True,
        group="Сервис",
    ),
    Workflow(
        "hf_14a_raw",
        "Сырые байты ISO 14443-A",
        "hf 14a raw {field} {keep} {crc} {data}",
        fields=[
            Field("field", "Активировать поле и выбрать карту", "check", default=True, arg="-s"),
            Field("keep", "Оставить поле включённым", "check", arg="-k"),
            Field("crc", "Добавить CRC", "check", arg="-c"),
            Field(
                "data",
                "Байты (hex)",
                "hex",
                placeholder="26",
                hint="Например 26 — REQA, 9320 — WUPA",
            ),
        ],
        desc="Продвинутый режим: отправка произвольных байтов на карту.",
        group="Продвинутое",
    ),
    Workflow(
        "hf_14a_apdu",
        "APDU-команда",
        "hf 14a apdu {select} {tlv} -d {data}",
        fields=[
            Field("select", "Выбрать карту и включить поле", "check", default=True, arg="-s"),
            Field("tlv", "Декодировать TLV", "check", arg="--tlv"),
            Field(
                "data",
                "APDU (hex)",
                "hex",
                default="00A404000E325041592E5359532E444446303100",
                hint="Полный APDU, например SELECT PPSE",
            ),
        ],
        desc="Обмен APDU с картой ISO 14443-4 (ISO 7816-4).",
        group="Продвинутое",
    ),
]


# --------------------------------------------------------------------------- LF
LF_READERS = [
    ("em", "EM4100 / EM4200"),
    ("hid", "HID Prox"),
    ("indala", "Indala"),
    ("awid", "AWID"),
    ("io", "ioProx"),
    ("pac", "PAC"),
    ("presco", "Presco"),
    ("pyramid", "Pyramid"),
    ("viking", "Viking"),
    ("noralsy", "Noralsy"),
    ("paradox", "Paradox"),
    ("securakey", "SecuraKey"),
    ("gproxii", "GProx II"),
    ("keri", "Keri"),
    ("motorola", "Motorola"),
    ("nedap", "NEDAP"),
    ("nexwatch", "NexWatch"),
    ("jablotron", "Jablotron"),
]

LF_WORKFLOWS: list[Workflow] = [
    Workflow(
        "lf_search",
        "Найти LF-метку",
        "lf search {unknown} {cont}",
        fields=[
            Field("unknown", "Искать неизвестные протоколы", "check", arg="-u"),
            Field("cont", "Продолжать после первого совпадения", "check", arg="-c"),
        ],
        desc="Универсальный поиск меток на 125 кГц.",
        group="Поиск",
    ),
    Workflow(
        "lf_em_read",
        "Читать EM4100",
        "lf em 410x reader {invert} {amp} {clk}",
        fields=[
            Field("invert", "Инвертировать сигнал", "check", arg="-i"),
            Field("amp", "Усилить сигнал", "check", arg="-a"),
            Field(
                "clk",
                "Тактовая частота",
                "combo",
                default="",
                options=[
                    ("Авто", ""),
                    ("RF/16", "--clk 16"),
                    ("RF/32", "--clk 32"),
                    ("RF/40", "--clk 40"),
                    ("RF/64", "--clk 64"),
                ],
                optional=True,
            ),
        ],
        desc="Чтение EM410x ID (5 байт).",
        group="Чтение",
    ),
    Workflow(
        "lf_hid_read",
        "Читать HID Prox",
        "lf hid reader",
        desc="Чтение HID Prox (26/34/35/37 бит).",
        group="Чтение",
    ),
    Workflow(
        "lf_indala_read",
        "Читать Indala",
        "lf indala reader",
        desc="Чтение Indala (PSK/FSK).",
        group="Чтение",
    ),
    Workflow(
        "lf_awid_read",
        "Читать AWID",
        "lf awid reader",
        desc="Чтение AWID.",
        group="Чтение",
    ),
    Workflow(
        "lf_io_read",
        "Читать ioProx",
        "lf io reader",
        desc="Чтение Kantech ioProx.",
        group="Чтение",
    ),
    Workflow(
        "lf_hitag_info",
        "Информация Hitag",
        "lf hitag info",
        desc="Информация по Hitag 1/2/S/µ.",
        group="Чтение",
    ),
    Workflow(
        "lf_t55xx_detect",
        "Определить T55xx",
        "lf t55xx detect {pwd} {all}",
        fields=[_password(), Field("all", "Перебрать все downlink-режимы", "check", arg="--all")],
        desc="Определение модуляции и конфигурации T55x7 / T5555 / Q5.",
        group="T55xx",
    ),
    Workflow(
        "lf_t55xx_info",
        "Конфигурация T55xx",
        "lf t55xx info {pwd}",
        fields=[_password()],
        desc="Чтение и расшифровка конфигурационного блока.",
        group="T55xx",
    ),
    Workflow(
        "lf_t55xx_read",
        "Прочитать блок T55xx",
        "lf t55xx read {block} {pwd}",
        fields=[
            Field("block", "Блок", "int", default="0", arg="-b {value}", min=0, max=7),
            _password(),
        ],
        desc="Чтение одного блока (по умолчанию страница 0).",
        group="T55xx",
    ),
    Workflow(
        "lf_t55xx_dump",
        "Считать дамп T55xx",
        "lf t55xx dump {pwd} {file}",
        fields=[_password(), Field("file", "Файл дампа", "savefile", default="{DUMPDIR}/lf-t55xx-{TIMESTAMP}-dump.bin", arg='-f "{value}"')],
        desc="Дамп страницы 0 (блоки 0–7) в bin/json.",
        group="T55xx",
    ),
    Workflow(
        "lf_t55xx_write",
        "Записать блок T55xx",
        "lf t55xx write {block} {data} {pwd}",
        fields=[
            Field("block", "Блок", "int", default="1", arg="-b {value}", min=0, max=7),
            Field("data", "Данные (8 hex)", "hex", default="", arg="-d {value}", hex_lens=(8,), placeholder="11223344"),
            _password(),
        ],
        desc="Запись 4 байт в блок T55xx. Блок 0 — конфигурация: легко испортить метку.",
        danger=True,
        note="Запись блока 0 может сделать метку нечитаемой.",
        group="T55xx",
    ),
    Workflow(
        "lf_t55xx_wipe",
        "Стереть T55xx",
        "lf t55xx wipe {pwd}",
        fields=[_password()],
        desc="Обнуляет блоки 1–7 и записывает конфигурацию по умолчанию.",
        danger=True,
        note="Данные метки будут потеряны.",
        group="T55xx",
    ),
    Workflow(
        "lf_em_clone",
        "Клонировать EM4100",
        "lf em 410x clone --id {id} {target}",
        fields=[
            Field(
                "id",
                "EM4100 ID (10 hex)",
                "hex",
                default="",
                hex_lens=(10,),
                placeholder="0F0368568B",
                hint="5 байт идентификатора",
            ),
            Field(
                "target",
                "Тип метки-приёмника",
                "combo",
                default="",
                options=[
                    ("T55x7 (по умолчанию)", ""),
                    ("Q5 / T5555", "--q5"),
                    ("EM4305 / EM4469", "--em"),
                    ("Hitag S", "--hts"),
                ],
            ),
        ],
        desc="Записывает EM4100 ID в перезаписываемую метку.",
        danger=True,
        note="Содержимое метки-приёмника будет перезаписано.",
        group="Запись / клонирование",
    ),
    Workflow(
        "lf_tune",
        "Настройка антенны LF",
        "lf tune {style}",
        fields=[
            Field(
                "style",
                "Вид индикации",
                "combo",
                default="--mix",
                options=[("Смешанный", "--mix"), ("Полоса", "--bar"), ("Значения", "--value")],
            )
        ],
        desc="Непрерывное измерение резонанса LF-антенны. Остановите кнопкой «Стоп».",
        interactive=True,
        group="Сервис",
    ),
]

for _proto, _name in LF_READERS:
    if _proto == "em":
        continue  # dedicated form above
    LF_WORKFLOWS.append(
        Workflow(
            f"lf_{_proto}_reader",
            f"Читать {_name}",
            f"lf {_proto} reader",
            desc=f"Чтение меток {_name}.",
            group="Другие протоколы",
        )
    )


# ----------------------------------------------------------------------- MIFARE
MF_WORKFLOWS: list[Workflow] = [
    Workflow(
        "mf_info",
        "Информация о карте",
        "hf mf info {keytype} {key} {nack}",
        fields=[_keytype(), _key(), Field("nack", "Проверка NACK", "check", arg="-n")],
        desc="Тип карты, UID, ATQA/SAK, уязвимости, количество секторов.",
        group="Диагностика",
    ),
    Workflow(
        "mf_chk",
        "Проверить ключи",
        "hf mf chk {size} {keytype} {key} {dict} {nodefault}",
        fields=[
            _size(),
            _keytype(),
            _key(),
            Field("dict", "Словарь ключей", "openfile", default="", arg='-f "{value}"', optional=True, placeholder="Выберите .dic/.txt"),
            Field("nodefault", "Только указанные ключи", "check", arg="--no-default"),
        ],
        desc="Проверяет ключи A/B по словарю и встроенному списку.",
        group="Ключи",
    ),
    Workflow(
        "mf_fchk",
        "Быстрая проверка ключей",
        "hf mf fchk {size} {keytype} {key} {dict}",
        fields=[
            _size(),
            _keytype(),
            _key(),
            Field("dict", "Словарь ключей", "openfile", default="", arg='-f "{value}"', optional=True),
        ],
        desc="Ускоренный перебор ключей (fchk).",
        group="Ключи",
    ),
    Workflow(
        "mf_autopwn",
        "Autopwn — подобрать все ключи",
        "hf mf autopwn {size} {dict} {suffix}",
        fields=[
            _size(),
            Field("dict", "Словарь ключей", "openfile", default="", arg='-f "{value}"', optional=True),
            Field("suffix", "Суффикс имён файлов", "text", default="", arg="--suffix {value}", optional=True, placeholder="например home"),
        ],
        desc="Автоматически перебирает fchk/chk/darkside/nested/hardnested и сохраняет дамп и ключи.",
        group="Ключи",
    ),
    Workflow(
        "mf_darkside",
        "Darkside-атака",
        "hf mf darkside {block} {keytype}",
        fields=[
            Field("block", "Целевой блок", "int", default="0", arg="--blk {value}", min=0, max=255, optional=True),
            Field("keytype", "Целевой ключ", "combo", default="", options=KEYTYPE_OPTIONS),
        ],
        desc="Атака на карты без известного ключа. Может занять минуты.",
        group="Ключи",
    ),
    Workflow(
        "mf_nested",
        "Nested-атака",
        "hf mf nested {size} {block} {keytype} {key} {tblock}",
        fields=[
            _size(),
            Field("block", "Известный блок", "int", default="0", arg="--blk {value}", min=0, max=255),
            _keytype(),
            _key(optional=False),
            Field("tblock", "Целевой блок", "int", default="4", arg="--tblk {value}", min=0, max=255, optional=True),
        ],
        desc="Восстановление ключей при известном ключе от одного блока.",
        group="Ключи",
    ),
    Workflow(
        "mf_hardnested",
        "Hardnested-атака",
        "hf mf hardnested {size} {block} {keytype} {key} --tblk {tblock} {tkeytype} {tkey}",
        fields=[
            _size(),
            Field("block", "Известный блок", "int", default="0", arg="--blk {value}", min=0, max=255),
            _keytype(),
            _key(optional=False),
            Field("tblock", "Целевой блок", "int", default="4", arg="--tblk {value}", min=0, max=255),
            Field("tkeytype", "Целевой ключ", "combo", default="--ta", options=[("Ключ A", "--ta"), ("Ключ B", "--tb")]),
            Field("tkey", "Известный целевой ключ", "hex", default="", arg="--tk {value}", optional=True, hex_lens=(12,)),
        ],
        desc="Атака на карты с защитой от nested. Может работать долго.",
        group="Ключи",
    ),
    Workflow(
        "mf_dump",
        "Считать дамп",
        "hf mf dump {size} {file} {key}",
        fields=[_size(), _save_dump("Файл дампа (bin)"), _key()],
        desc="Читает карту и сохраняет дамп .bin/.json. Нужны известные ключи.",
        group="Чтение / запись",
    ),
    Workflow(
        "mf_restore",
        "Записать дамп на карту",
        "hf mf restore {size} {file} {key} {ka} {force}",
        fields=[
            _size(),
            _open_file("Файл дампа", "bin / eml / json"),
            Field("key", "Файл ключей", "openfile", default="", arg='-k "{value}"', optional=True, placeholder="необязательно"),
            Field("ka", "Аутентификация ключами из файла", "check", arg="--ka"),
            Field("force", "Игнорировать предупреждения ACL", "check", arg="--force"),
        ],
        desc="Восстанавливает дамп на карту, включая UID и секторные трейлеры.",
        danger=True,
        note="Необратимо перезаписывает карту. Убедитесь, что вставлена нужная метка.",
        group="Чтение / запись",
    ),
    Workflow(
        "mf_eload",
        "Загрузить дамп в эмулятор",
        "hf mf eload {size} {file}",
        fields=[_size(), _open_file("Файл дампа", "bin / eml / json")],
        desc="Загружает дамп в память эмулятора Proxmark3.",
        group="Эмуляция",
    ),
    Workflow(
        "mf_sim",
        "Симулировать карту",
        "hf mf sim {size} {uid} {reads}",
        fields=[
            _size(),
            Field("uid", "UID (необязательно)", "hex", default="", arg="-u {value}", optional=True, placeholder="01020304"),
            Field("reads", "Остановить после N чтений", "int", default="0", arg="-n {value}", optional=True, min=0, max=10000),
        ],
        desc="Эмуляция MIFARE Classic из памяти эмулятора. Сначала загрузите дамп.",
        interactive=True,
        note="Работает до нажатия «Стоп». Сначала выполните «Загрузить дамп в эмулятор».",
        group="Эмуляция",
    ),
    Workflow(
        "mf_rdbl",
        "Прочитать блок",
        "hf mf rdbl {block} {keytype} {key} {verbose}",
        fields=[
            Field("block", "Номер блока", "int", default="0", arg="--blk {value}", min=0, max=255),
            _keytype(),
            _key(),
            Field("verbose", "Подробный вывод", "check", arg="-v"),
        ],
        desc="Чтение одного 16-байтного блока.",
        group="Чтение / запись",
    ),
    Workflow(
        "mf_wrbl",
        "Записать блок",
        "hf mf wrbl {block} {keytype} {key} {data} {force}",
        fields=[
            Field("block", "Номер блока", "int", default="1", arg="--blk {value}", min=0, max=255),
            _keytype(),
            _key(),
            Field("data", "Данные (32 hex)", "hex", default="", arg="-d {value}", hex_lens=(32,), placeholder="000102…0F"),
            Field("force", "Игнорировать предупреждения", "check", arg="--force"),
        ],
        desc="Запись 16 байт в блок. Блок 0 содержит UID — легко испортить карту.",
        danger=True,
        note="Неверные данные в блоке 0 могут сделать карту нечитаемой.",
        group="Чтение / запись",
    ),
    Workflow(
        "mf_wipe",
        "Стереть карту",
        "hf mf wipe {keyfile} {gen2}",
        fields=[
            Field("keyfile", "Файл ключей", "openfile", default="", arg='-f "{value}"', optional=True, placeholder="необязательно"),
            Field("gen2", "Разрешить запись блока 0 (GEN2)", "check", arg="--gen2"),
        ],
        desc="Заполняет карту нулями и ключами FF FF FF FF FF FF.",
        danger=True,
        note="Все данные карты будут уничтожены.",
        group="Сервис",
    ),
    Workflow(
        "mf_csetuid",
        "Сменить UID (Magic-карта)",
        "hf mf csetuid {uid} {atqa} {sak} {wipe}",
        fields=[
            Field("uid", "Новый UID (4/7 байт)", "hex", default="", arg="-u {value}", hex_lens=(8, 14), placeholder="01020304"),
            Field("atqa", "ATQA (4 hex)", "hex", default="", arg="-a {value}", optional=True, hex_lens=(4,), placeholder="0004"),
            Field("sak", "SAK (2 hex)", "hex", default="", arg="-s {value}", optional=True, hex_lens=(2,), placeholder="08"),
            Field("wipe", "Стереть карту перед записью", "check", arg="-w"),
        ],
        desc="Установка UID/ATQA/SAK на Magic Gen1a карте.",
        danger=True,
        group="Сервис",
    ),
    Workflow(
        "mf_cload",
        "Залить дамп на Magic-карту",
        "hf mf cload {size} {file}",
        fields=[_size(), _open_file("Файл дампа", "bin / eml / json")],
        desc="Запись полного дампа на Magic Gen1a карту.",
        danger=True,
        note="Содержимое карты будет полностью перезаписано.",
        group="Сервис",
    ),
]


# ------------------------------------------------------- Ultralight / DESFire
UL_WORKFLOWS: list[Workflow] = [
    Workflow(
        "mfu_dump",
        "Считать дамп Ultralight / NTAG",
        "hf mfu dump {key} {file}",
        fields=[
            Field("key", "Ключ (необязательно)", "hex", default="", arg="-k {value}", optional=True, placeholder="AABBCCDD"),
            Field("file", "Файл дампа", "savefile", default="{DUMPDIR}/hf-mfu-{TIMESTAMP}-dump.bin", arg='-f "{value}"'),
        ],
        desc="Сохраняет память NTAG / MIFARE Ultralight в bin/json.",
        group="Ultralight / NTAG",
    ),
    Workflow(
        "mfu_restore",
        "Записать дамп Ultralight / NTAG",
        "hf mfu restore {file} {key}",
        fields=[
            _open_file("Файл дампа", "bin / json"),
            Field("key", "Ключ (необязательно)", "hex", default="", arg="-k {value}", optional=True),
        ],
        desc="Восстанавливает память NTAG / Ultralight из файла.",
        danger=True,
        note="Содержимое метки будет перезаписано.",
        group="Ultralight / NTAG",
    ),
    Workflow(
        "mfu_sim",
        "Симулировать Ultralight / NTAG",
        "hf mfu sim {uid}",
        fields=[Field("uid", "UID (необязательно)", "hex", default="", arg="-u {value}", optional=True, placeholder="01020304")],
        desc="Эмуляция из памяти эмулятора (сначала hf mfu eload).",
        interactive=True,
        group="Ultralight / NTAG",
    ),
    Workflow(
        "mfdes_getuid",
        "DESFire: получить UID",
        "hf mfdes getuid",
        desc="Чтение UID карты DESFire.",
        group="DESFire",
    ),
]


# -------------------------------------------------------------------- sniffer
SNIFF_WORKFLOWS: list[Workflow] = [
    Workflow("sniff_hf", "Сниффер HF", "hf sniff", desc="Захват обмена на 13.56 МГц. Остановите кнопкой «Стоп».", interactive=True, group="HF"),
    Workflow("sniff_hf_14a", "Сниффер ISO 14443-A", "hf 14a sniff", desc="Захват трафика ISO 14443-A.", interactive=True, group="HF"),
    Workflow("sniff_iclass", "Сниффер iCLASS", "hf iclass sniff", desc="Захват трафика Picopass / iCLASS.", interactive=True, group="HF"),
    Workflow("sniff_lf", "Сниффер LF", "lf sniff", desc="Захват сигнала 125 кГц. Настройте параметры через «lf config».", interactive=True, group="LF"),
]


ALL_WORKFLOWS: dict[str, Workflow] = {
    w.id: w for w in (HF_WORKFLOWS + LF_WORKFLOWS + MF_WORKFLOWS + UL_WORKFLOWS + SNIFF_WORKFLOWS)
}


def quick_workflows(workflows: list[Workflow]) -> list[Workflow]:
    return [w for w in workflows if not w.fields]


def form_workflows(workflows: list[Workflow]) -> list[Workflow]:
    return [w for w in workflows if w.fields]
