"""Installer for PM3 - studio.

Build with ``python tools/build_installer.py``; the resulting
``PM3-Studio-Setup.exe`` sits next to the application executable and the user
guide.  The interface is available in English (default) and Russian.

Silent mode (used by the automated tests)::

    PM3-Studio-Setup.exe --silent --dir "C:\\path" --no-run
    PM3-Studio-Setup.exe --silent --lang ru --dir "C:\\path" --no-run
"""
from __future__ import annotations

import os
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
import winreg
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

APP_NAME = "PM3 - studio"
APP_VERSION = "1.0.1"
PUBLISHER = "Jaskorro"
EXE_NAME = "PM3-Studio.exe"
README_EN = "README-USER.txt"
README_RU = "README-ПОЛЬЗОВАТЕЛЬ.txt"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\PM3-Studio"
CREATE_NO_WINDOW = 0x08000000

BG = "#0e1219"
CARD = "#151b24"
FIELD = "#1c2430"
TEXT = "#e8edf5"
MUTED = "#8b98a9"
ACCENT = "#ff6b1a"
BORDER = "#26303d"

LANGUAGES = [("English", "en"), ("Русский", "ru")]

STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "window": "Install {app} {version}",
        "subtitle": "Jaskorro client v{version} · graphical front-end for Proxmark3",
        "language": "Language:",
        "folder": "Installation folder",
        "browse": "Browse…",
        "browse_title": "Choose the installation folder",
        "desktop": "Desktop shortcut",
        "startmenu": "Start menu shortcut",
        "run": "Launch after installation",
        "ready": "Ready to install",
        "copying": "Copying files…",
        "shortcuts": "Creating shortcuts…",
        "installed": "Installed to {path}",
        "install": "Install",
        "cancel": "Cancel",
        "error_title": "Installation failed",
        "full_path": "Please specify an absolute installation path",
        "done_title": "Installation complete",
        "done_text": "{app} {version} has been installed.\n\n{path}",
        "missing_payload": (
            "The file {exe} was not found next to the installer.\n"
            "Put the installer in the same folder as the application and try "
            "again."
        ),
    },
    "ru": {
        "window": "Установка {app} {version}",
        "subtitle": "Jaskorro client v{version} · графическая оболочка Proxmark3",
        "language": "Язык:",
        "folder": "Папка установки",
        "browse": "Обзор…",
        "browse_title": "Куда установить программу",
        "desktop": "Ярлык на рабочем столе",
        "startmenu": "Ярлык в меню «Пуск»",
        "run": "Запустить после установки",
        "ready": "Готово к установке",
        "copying": "Копирование файлов…",
        "shortcuts": "Создание ярлыков…",
        "installed": "Установлено в {path}",
        "install": "Установить",
        "cancel": "Отмена",
        "error_title": "Установка не удалась",
        "full_path": "Укажите полный путь к папке",
        "done_title": "Установка завершена",
        "done_text": "{app} {version} установлена.\n\n{path}",
        "missing_payload": (
            "Рядом с установщиком нет файла {exe}.\n"
            "Положите установщик в одну папку с приложением и повторите запуск."
        ),
    },
}


def installer_dir() -> Path:
    """Folder the running installer lives in (it ships next to the app exe)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def payload_dir() -> Path:
    base = getattr(sys, "_MEIPASS", None)
    return Path(base) if base else Path(__file__).resolve().parent


def _find(name: str) -> Path:
    here = installer_dir()
    base = payload_dir()
    for cand in (
        here / name,
        base / name,
        here.parent / name,
        here / "dist" / name,
    ):
        if cand.is_file():
            return cand
    return here / name


def payload_exe() -> Path:
    return _find(EXE_NAME)


def payload_readme(lang: str = "en") -> Path:
    return _find(README_RU if lang == "ru" else README_EN)


def default_target() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("USERPROFILE") or "."
    return Path(base) / "Programs" / "PM3-Studio"


def desktop_link() -> Path:
    return Path(os.environ.get("USERPROFILE", "")) / "Desktop" / f"{APP_NAME}.lnk"


def startmenu_link() -> Path:
    return (
        Path(os.environ.get("APPDATA", ""))
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / f"{APP_NAME}.lnk"
    )


def make_shortcut(link: Path, target_exe: Path) -> None:
    link.parent.mkdir(parents=True, exist_ok=True)
    script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        f"$sc = $ws.CreateShortcut('{link}'); "
        f"$sc.TargetPath = '{target_exe}'; "
        f"$sc.WorkingDirectory = '{target_exe.parent}'; "
        f"$sc.IconLocation = '{target_exe},0'; "
        f"$sc.Description = '{APP_NAME}'; "
        "$sc.Save()"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
        check=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=CREATE_NO_WINDOW,
    )


def hide_console() -> None:
    """The installer is built as a console app (valid std handles) with a GUI."""
    try:
        import ctypes

        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 0)
    except Exception:
        pass


def kill_running() -> None:
    subprocess.run(
        ["taskkill", "/F", "/IM", EXE_NAME],
        check=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=CREATE_NO_WINDOW,
    )


def register_uninstall(target_exe: Path) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(target_exe.parent))
        winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, f"{target_exe},0")
        winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'"{target_exe}" --uninstall')
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)
        try:
            size = int(target_exe.stat().st_size / 1024)
            winreg.SetValueEx(key, "EstimatedSize", 0, winreg.REG_DWORD, size)
        except OSError:
            pass


def install(target: Path, desktop: bool, startmenu: bool, lang: str = "en") -> Path:
    strings = STRINGS.get(lang, STRINGS["en"])
    src = payload_exe()
    print("payload:", src, flush=True)
    if not src.is_file():
        raise RuntimeError(strings["missing_payload"].format(exe=EXE_NAME))
    print("target:", target, flush=True)
    target.mkdir(parents=True, exist_ok=True)
    kill_running()
    dest = target / EXE_NAME
    print("copying files", flush=True)
    shutil.copy2(src, dest)
    readme = payload_readme(lang)
    if readme.is_file():
        shutil.copy2(readme, target / readme.name)
    print("creating shortcuts", flush=True)
    if desktop:
        try:
            make_shortcut(desktop_link(), dest)
        except Exception:
            pass
    if startmenu:
        try:
            make_shortcut(startmenu_link(), dest)
        except Exception:
            pass
    print("writing registry", flush=True)
    register_uninstall(dest)
    print("install done", flush=True)
    return dest


class SetupApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.lang = "en"
        self.configure(bg=BG)
        self.resizable(False, False)
        self.geometry("640x470")
        self._style = ttk.Style(self)
        try:
            self._style.theme_use("clam")
        except tk.TclError:
            pass
        self._style.configure(
            "TCombobox",
            fieldbackground=FIELD,
            background=FIELD,
            foreground=TEXT,
            arrowcolor=TEXT,
            bordercolor=BORDER,
        )
        self._style.map(
            "TCombobox",
            fieldbackground=[("readonly", FIELD)],
            foreground=[("readonly", TEXT)],
            selectbackground=[("readonly", FIELD)],
            selectforeground=[("readonly", TEXT)],
        )
        self._style.configure(
            "TProgressbar",
            troughcolor=FIELD,
            background=ACCENT,
            bordercolor=BORDER,
            lightcolor=ACCENT,
            darkcolor=ACCENT,
        )
        try:
            icon = _find("app.ico")
            if icon.is_file():
                self.iconbitmap(default=str(icon))
        except Exception:
            pass

        self.queue: "queue.Queue[tuple]" = queue.Queue()
        self._installing = False
        self._done_path: Path | None = None
        self._status_key = "ready"
        self._status_args: dict[str, str] = {}

        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=24, pady=(22, 0))
        tk.Label(header, text=APP_NAME, bg=BG, fg=ACCENT,
                 font=("Segoe UI", 22, "bold")).pack(side="left")
        lang_box = tk.Frame(header, bg=BG)
        lang_box.pack(side="right")
        self.lang_label = tk.Label(
            lang_box, text="", bg=BG, fg=MUTED, font=("Segoe UI", 9)
        )
        self.lang_label.pack(side="left", padx=(0, 6))
        self.lang_combo = ttk.Combobox(
            lang_box,
            values=[label for label, _code in LANGUAGES],
            state="readonly",
            width=10,
            font=("Segoe UI", 9),
        )
        self.lang_combo.set("English")
        self.lang_combo.pack(side="left")
        self.lang_combo.bind("<<ComboboxSelected>>", self._on_language)

        self.subtitle = tk.Label(
            self, text="", bg=BG, fg=MUTED, font=("Segoe UI", 9), anchor="w"
        )
        self.subtitle.pack(fill="x", padx=24, pady=(2, 16))

        box = tk.Frame(self, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        box.pack(fill="x", padx=24)
        self.folder_label = tk.Label(
            box, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 9)
        )
        self.folder_label.pack(anchor="w", padx=14, pady=(12, 2))
        row = tk.Frame(box, bg=CARD)
        row.pack(fill="x", padx=14, pady=(0, 12))
        self.path_var = tk.StringVar(value=str(default_target()))
        entry = tk.Entry(
            row, textvariable=self.path_var, bg=FIELD, fg=TEXT, insertbackground=TEXT,
            relief="flat", font=("Consolas", 9),
        )
        entry.pack(side="left", fill="x", expand=True, ipady=5)
        self.browse_btn = tk.Button(
            row, text="", command=self.browse, bg=FIELD, fg=TEXT, relief="flat",
            activebackground=BORDER, activeforeground=TEXT, padx=10,
        )
        self.browse_btn.pack(side="left", padx=(8, 0))

        self.desktop_var = tk.BooleanVar(value=True)
        self.startmenu_var = tk.BooleanVar(value=True)
        self.run_var = tk.BooleanVar(value=True)
        self.check_buttons: list[tuple[tk.Checkbutton, str]] = []
        for var, key in (
            (self.desktop_var, "desktop"),
            (self.startmenu_var, "startmenu"),
            (self.run_var, "run"),
        ):
            cb = tk.Checkbutton(
                self, text="", variable=var, bg=BG, fg=TEXT, selectcolor=FIELD,
                activebackground=BG, activeforeground=TEXT, font=("Segoe UI", 9),
                bd=0, highlightthickness=0, anchor="w",
            )
            cb.pack(fill="x", padx=26, pady=(8, 0))
            self.check_buttons.append((cb, key))

        self.progress = ttk.Progressbar(self, mode="determinate", maximum=100)
        self.progress.pack(fill="x", padx=24, pady=(16, 4))
        self.status = tk.Label(
            self, text="", bg=BG, fg=MUTED, font=("Segoe UI", 9), anchor="w"
        )
        self.status.pack(fill="x", padx=24)

        buttons = tk.Frame(self, bg=BG)
        buttons.pack(fill="x", padx=24, pady=(14, 20), side="bottom")
        self.install_btn = tk.Button(
            buttons, text="", command=self.start, bg=ACCENT, fg="#111111",
            activebackground="#ff8a45", activeforeground="#111111", relief="flat",
            font=("Segoe UI", 10, "bold"), padx=22, pady=6,
        )
        self.install_btn.pack(side="left")
        self.cancel_btn = tk.Button(
            buttons, text="", command=self.destroy, bg=FIELD, fg=TEXT,
            activebackground=BORDER, activeforeground=TEXT, relief="flat",
            font=("Segoe UI", 10), padx=18, pady=6,
        )
        self.cancel_btn.pack(side="right")

        self.apply_language()
        self.after(80, self._poll)

    # ------------------------------------------------------------------ i18n
    def tr(self, key: str, **kwargs: object) -> str:
        text = STRINGS.get(self.lang, STRINGS["en"]).get(key, key)
        return text.format(**kwargs) if kwargs else text

    def _on_language(self, _event=None) -> None:
        selected = self.lang_combo.get()
        self.lang = next(
            (code for label, code in LANGUAGES if label == selected), "en"
        )
        self.apply_language()

    def apply_language(self) -> None:
        self.title(self.tr("window", app=APP_NAME, version=APP_VERSION))
        self.subtitle.configure(
            text=self.tr("subtitle", version=APP_VERSION)
        )
        self.lang_label.configure(text=self.tr("language"))
        self.folder_label.configure(text=self.tr("folder"))
        self.browse_btn.configure(text=self.tr("browse"))
        for cb, key in self.check_buttons:
            cb.configure(text=self.tr(key))
        self.install_btn.configure(text=self.tr("install"))
        self.cancel_btn.configure(text=self.tr("cancel"))
        self._render_status()

    def _render_status(self) -> None:
        try:
            text = self.tr(self._status_key, **self._status_args)
        except Exception:
            text = self._status_key
        self.status.configure(text=text)

    # ------------------------------------------------------------------ ui
    def browse(self) -> None:
        path = filedialog.askdirectory(parent=self, title=self.tr("browse_title"))
        if path:
            self.path_var.set(os.path.normpath(path))

    def set_status(self, key: str, percent: int | None = None, **kwargs: str) -> None:
        self._status_key = key
        self._status_args = kwargs
        self._render_status()
        if percent is not None:
            self.progress["value"] = percent

    def start(self) -> None:
        if self._installing:
            return
        target = Path(self.path_var.get().strip() or str(default_target()))
        if not target.is_absolute():
            messagebox.showerror(
                self.tr("error_title"), self.tr("full_path"), parent=self
            )
            return
        self._installing = True
        self.install_btn.configure(state="disabled")
        self.lang_combo.configure(state="disabled")
        self.progress["value"] = 5
        threading.Thread(
            target=self._work,
            args=(
                target,
                self.desktop_var.get(),
                self.startmenu_var.get(),
                self.lang,
            ),
            daemon=True,
        ).start()

    def _work(self, target: Path, desktop: bool, startmenu: bool, lang: str) -> None:
        try:
            self.queue.put(("status", "copying", 25))
            dest = install(target, desktop, startmenu, lang)
            self.queue.put(("status", "shortcuts", 80))
            self.queue.put(("done", dest))
        except Exception as exc:  # pragma: no cover - shown to the user
            self.queue.put(("error", str(exc)))

    def _poll(self) -> None:
        try:
            while True:
                item = self.queue.get_nowait()
                if item[0] == "status":
                    self.set_status(item[1], item[2])
                elif item[0] == "done":
                    self._finish(item[1])
                elif item[0] == "error":
                    self._installing = False
                    self.install_btn.configure(state="normal")
                    self.lang_combo.configure(state="readonly")
                    self.set_status("error_title", 0)
                    messagebox.showerror(
                        self.tr("error_title"), item[1], parent=self
                    )
        except queue.Empty:
            pass
        try:
            self.after(80, self._poll)
        except tk.TclError:
            pass

    def _finish(self, dest: Path) -> None:
        self._done_path = dest
        self.set_status("installed", 100, path=str(dest.parent))
        self.install_btn.configure(state="disabled")
        if self.run_var.get():
            try:
                os.startfile(str(dest))  # noqa: S606 - intentional launch
            except Exception:
                pass
        messagebox.showinfo(
            self.tr("done_title"),
            self.tr("done_text", app=APP_NAME, version=APP_VERSION, path=str(dest)),
            parent=self,
        )
        self.destroy()


def run_silent(target: Path, run: bool, lang: str = "en") -> int:
    try:
        dest = install(target, desktop=False, startmenu=True, lang=lang)
    except Exception as exc:
        print("install failed:", exc)
        return 1
    print("installed:", dest)
    if run:
        os.startfile(str(dest))  # noqa: S606
    return 0


def parse_args(argv: list[str]) -> dict:
    opts = {"silent": False, "dir": None, "run": True, "lang": "en"}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--silent":
            opts["silent"] = True
        elif a == "--no-run":
            opts["run"] = False
        elif a == "--lang" and i + 1 < len(argv):
            opts["lang"] = "ru" if argv[i + 1].lower().startswith("ru") else "en"
            i += 1
        elif a.startswith("--lang="):
            value = a.split("=", 1)[1]
            opts["lang"] = "ru" if value.lower().startswith("ru") else "en"
        elif a == "--dir" and i + 1 < len(argv):
            opts["dir"] = argv[i + 1]
            i += 1
        elif a.startswith("--dir="):
            opts["dir"] = a.split("=", 1)[1]
        i += 1
    return opts


def main() -> int:
    hide_console()
    opts = parse_args(sys.argv[1:])
    if opts["silent"]:
        target = Path(opts["dir"] or str(default_target()))
        return run_silent(target, opts["run"], opts["lang"])
    app = SetupApp()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
