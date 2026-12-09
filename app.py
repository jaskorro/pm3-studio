"""PM3 - studio — graphical front-end for the Proxmark3 Iceman client.

Run with no arguments to open the application::

    python app.py

Useful development flags::

    python app.py --selftest            build all pages, render one frame, exit
    python app.py --page console        open a specific page
"""
from __future__ import annotations

import os
import sys
import time
import traceback
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))


def _enable_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # type: ignore[attr-defined]
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()  # type: ignore[attr-defined]
    except Exception:
        pass


def _install_excepthook(log_file: Path) -> None:
    def hook(exc_type, exc, tb):  # noqa: ANN001
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            with log_file.open("a", encoding="utf-8") as fh:
                fh.write("\n" + "=" * 70 + "\n" + text)
        except Exception:
            pass
        try:
            import tkinter.messagebox as mb

            error_text = str(exc) or exc_type.__name__
            try:
                from pm3gui import i18n
                from pm3gui.config import Settings

                i18n.set_language(Settings.load().language)
                title = i18n.tr("PM3 Studio — ошибка")
                message = i18n.tr(
                    "Произошла непредвиденная ошибка:\n\n{error}\n\n"
                    "Подробности записаны в:\n{log}"
                ).format(error=error_text, log=log_file)
            except Exception:
                title = "PM3 Studio — ошибка"
                message = (
                    "Произошла непредвиденная ошибка:\n\n"
                    + error_text
                    + f"\n\nПодробности записаны в:\n{log_file}"
                )
            mb.showerror(title, message)
        except Exception:
            pass
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = hook


def _trace(message: str) -> None:
    """Append a startup breadcrumb; the windowed exe has no console at all."""
    try:
        from pm3gui.config import DATA_DIR

        path = DATA_DIR / "startup.log"
        try:
            if path.stat().st_size > 128_000:
                path.unlink()
        except OSError:
            pass
        with path.open("a", encoding="utf-8") as fh:
            fh.write(time.strftime("%Y-%m-%d %H:%M:%S ") + message + "\n")
    except Exception:
        pass


def uninstall(quiet: bool = False) -> int:
    """Remove shortcuts and the installation folder (``--uninstall``)."""
    import subprocess
    import winreg

    import tkinter as tk
    from tkinter import messagebox

    from pm3gui import __app_name__, i18n
    from pm3gui.config import Settings

    i18n.set_language(Settings.load().language)

    root = tk.Tk()
    root.withdraw()
    if not quiet:
        ok = messagebox.askyesno(
            __app_name__,
            i18n.tr(
                "Удалить установленную программу?\n\n"
                "Ярлыки и папка программы будут удалены.\n"
                "Дампы, настройки и журналы в %APPDATA%\\PM3Studio останутся."
            ),
            parent=root,
        )
        if not ok:
            root.destroy()
            return 0

    exe = Path(sys.executable).resolve()
    base = exe.parent
    links = [
        Path(os.environ.get("USERPROFILE", "")) / "Desktop" / f"{__app_name__}.lnk",
        Path(os.environ.get("APPDATA", ""))
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / f"{__app_name__}.lnk",
    ]
    for link in links:
        try:
            if link.is_file():
                link.unlink()
        except OSError:
            pass
    try:
        winreg.DeleteKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Uninstall\PM3-Studio",
        )
    except OSError:
        pass

    # The running exe locks its own file, so remove the folder from a detached
    # shell that waits for this process to exit.
    try:
        subprocess.Popen(
            f'cmd /c ping 127.0.0.1 -n 3 >nul & rmdir /s /q "{base}"',
            shell=True,
            creationflags=0x08000000,
        )
    except Exception:
        pass
    try:
        root.destroy()
    except tk.TclError:
        pass
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    _trace(f"start argv={args!r} frozen={bool(getattr(sys, 'frozen', False))}")
    if "--uninstall" in args:
        return uninstall(quiet="--quiet" in args)
    selftest = "--selftest" in args
    smoke = "--smoke" in args
    page = ""
    port = ""
    for i, arg in enumerate(args):
        if arg == "--page" and i + 1 < len(args):
            page = args[i + 1]
        elif arg.startswith("--page="):
            page = arg.split("=", 1)[1]
        elif arg == "--port" and i + 1 < len(args):
            port = args[i + 1]
        elif arg.startswith("--port="):
            port = arg.split("=", 1)[1]
    if "--no-autoconnect" in args or selftest or smoke:
        os.environ["PM3GUI_NO_AUTOCONNECT"] = "1"

    _enable_dpi_awareness()

    import tkinter as tk

    from pm3gui.config import DATA_DIR
    from pm3gui.ui.mainwindow import MainWindow

    _install_excepthook(DATA_DIR / "error.log")

    root = tk.Tk()
    root.withdraw()
    _trace("tk ready")
    window = MainWindow(root)
    _trace("window built")
    if page and page in window.pages:
        window.show_page(page)
    if selftest:
        ok = _run_selftest(window, root, DATA_DIR / "selftest.log")
        _teardown(window, root)
        _trace(f"selftest done ok={ok}")
        return 0 if ok else 1
    if smoke:
        ok = _run_smoke(window, root, port or "COM6", DATA_DIR / "selftest.log")
        _teardown(window, root)
        _trace(f"smoke done ok={ok}")
        return 0 if ok else 1

    root.deiconify()
    root.lift()
    try:
        root.after(120, window.pages[window.current_page].focus_set)
    except Exception:
        pass
    root.mainloop()
    _trace("mainloop exited")
    return 0


def _safe_print(text: str) -> None:
    try:
        if sys.stdout is not None:
            print(text)
    except Exception:
        pass


def _write_log(path: Path, lines: list[str]) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except Exception:
        pass


def _run_selftest(window, root, log_path: Path) -> bool:
    """Build every page and check bundled resources, then write a report."""
    from pm3gui.config import bundled_path

    lines: list[str] = []
    ok = True

    def report(name: str, condition: bool, detail: str = "") -> None:
        nonlocal ok
        ok = ok and condition
        lines.append(("ok   " if condition else "FAIL ") + name + (" " + detail if detail else ""))

    root.update_idletasks()
    # Pages are only really laid out once the window is mapped; on some
    # systems a withdrawn window keeps its children at 1x1.
    root.deiconify()
    for _ in range(6):
        root.update()

    def settle(page) -> None:
        """Give Tk a few more frames when a page has not been mapped yet."""
        for _ in range(20):
            root.update_idletasks()
            root.update()
            if page.winfo_width() > 400:
                return
            time.sleep(0.02)

    report("pages", len(window.pages) == 11, str(len(window.pages)))
    report("catalog", len(window.catalog.commands) > 900, str(len(window.catalog.commands)))
    report("commands.json", bundled_path("data", "commands.json").is_file())
    report("icon", bundled_path("assets", "app.ico").is_file())
    report("client", bool(window.client_path), window.client_path or "<not found>")
    report("proxspace", bool(window.proxspace_root), window.proxspace_root or "<not found>")
    for key, page in window.pages.items():
        window.show_page(key)
        settle(page)
        if page.winfo_width() <= 1:
            # A page that was already current is not re-packed by show_page();
            # force a fresh geometry pass before judging it.
            page.pack_forget()
            page.pack(fill="both", expand=True)
            settle(page)
        width = max(page.winfo_width(), page.winfo_reqwidth())
        report(
            f"page {key}",
            bool(page.winfo_manager()) and width > 400,
            f"{page.winfo_width()}x{page.winfo_height()}",
        )
    lines.append("SELFTEST " + ("PASSED" if ok else "FAILED"))
    root.withdraw()
    _write_log(log_path, lines)
    _safe_print("\n".join(lines))
    return ok


def _run_smoke(window, root, port: str, log_path: Path) -> bool:
    """Connect to the real device and run one scan through the full UI stack."""
    from pm3gui.config import bundled_path
    from pm3gui.parsing import parse_hw_version

    lines: list[str] = []
    ok = True

    def report(name: str, condition: bool, detail: str = "") -> None:
        nonlocal ok
        ok = ok and condition
        lines.append(("ok   " if condition else "FAIL ") + name + (" " + detail if detail else ""))

    def pump(seconds: float, until=None) -> bool:
        end = time.time() + seconds
        while time.time() < end:
            root.update()
            time.sleep(0.02)
            if until is not None and until():
                return True
        return until is None

    report("bundled catalog", bundled_path("data", "commands.json").is_file())
    window.settings.port = port
    window.refresh_ports_async()
    pump(2.0)
    window.connect()
    connected = pump(45.0, lambda: window.session.ready and window.device_info is not None)
    report("connected", connected, window.session.status_text())
    if not connected:
        lines.append("SMOKE FAILED")
        _write_log(log_path, lines)
        _safe_print("\n".join(lines))
        return False
    report("port", window.session.port == port, window.session.port)
    info = window.device_info or parse_hw_version(window.session.last_version_output)
    report("firmware", bool(info and info.firmware), info.firmware if info else "")
    report("chip", bool(info and info.chip), info.chip if info else "")

    result: dict[str, object] = {}

    def on_done(cmd: str, output: str, stopped: bool) -> None:
        result["cmd"] = cmd
        result["output"] = output
        result["stopped"] = stopped

    report("send scan", window.send("hf search", on_done=on_done))
    finished = pump(120.0, lambda: "cmd" in result)
    report("scan finished", finished)
    if finished:
        from pm3gui import parsing
        from pm3gui.catalog import strip_ansi

        text = strip_ansi(str(result.get("output", "")))
        info2 = parsing.parse_scan(text)
        report("scan output", bool(text.strip()) and not bool(result.get("stopped")), str(len(text)) + " B")
        lines.append(f"scan found={info2.found} kind={info2.kind!r} uid={info2.uid!r}")

    lines.append("SMOKE " + ("PASSED" if ok else "FAILED"))
    _write_log(log_path, lines)
    _safe_print("\n".join(lines))
    return ok


def _teardown(window, root) -> None:
    window._closing = True
    try:
        window.session.shutdown()
    except Exception:
        pass
    try:
        root.destroy()
    except Exception:
        pass


if __name__ == "__main__":
    raise SystemExit(main())

