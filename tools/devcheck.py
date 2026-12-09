"""Live end-to-end check against a real Proxmark3 on a COM port.

Runs the full UI stack (MainWindow -> Pm3Session -> proxmark3.exe), performs a
set of representative commands, and prints a PASS/FAIL report.

    python tools/devcheck.py --port COM6
"""
from __future__ import annotations

import json
import os
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["PM3GUI_NO_AUTOCONNECT"] = "1"

import tkinter as tk  # noqa: E402

from pm3gui import parsing  # noqa: E402
from pm3gui.catalog import strip_ansi  # noqa: E402
from pm3gui.ui.mainwindow import MainWindow  # noqa: E402

RESULTS: list[tuple[bool, str, str]] = []


def report(ok: bool, name: str, detail: str = "") -> None:
    RESULTS.append((ok, name, detail))
    print(("ok   " if ok else "FAIL ") + name + ((" | " + detail) if detail else ""), flush=True)


def main() -> int:
    port = "COM6"
    for i, a in enumerate(sys.argv):
        if a == "--port" and i + 1 < len(sys.argv):
            port = sys.argv[i + 1]
        elif a.startswith("--port="):
            port = a.split("=", 1)[1]

    root = tk.Tk()
    root.geometry("1400x900+20+20")
    root.withdraw()
    window = MainWindow(root)

    def pump(seconds: float, until=None) -> bool:
        end = time.time() + seconds
        while time.time() < end:
            root.update()
            time.sleep(0.02)
            if until is not None and until():
                return True
        return until is None

    try:
        report(True, "app started", f"client={window.client_path}")
        window.settings.port = port
        window.refresh_ports_async()
        pump(1.5)
        window.connect()
        connected = pump(60.0, lambda: window.session.ready and window.device_info is not None)
        report(connected, "connect + hw version", window.session.status_text())
        if not connected:
            print("session state:", window.session.state, "running:", window.session.running)
            print("transcript tail:", "\n".join(list(window.session.transcript)[-15:]))
            return finish(root, window, 1)

        info = window.device_info
        report(bool(info and info.firmware), "firmware parsed", info.firmware if info else "")
        report(bool(info and info.chip), "chip parsed", info.chip if info else "")

        # --- plain command through the UI
        res: dict[str, object] = {}

        def done(cmd, output, stopped):
            res.update(cmd=cmd, output=output, stopped=stopped)

        ok = window.send("hw status", on_done=done)
        report(ok, "hw status dispatched")
        finished = pump(45.0, lambda: "cmd" in res)
        text = strip_ansi(str(res.get("output", "")))
        report(finished and "Memory" in text, "hw status output", f"{len(text)} B")

        # --- scanner page flow (HF)
        scanner = window.pages["scanner"]
        window.show_page("scanner")
        scanner.start("lf")
        scan_done = pump(90.0, lambda: not scanner._active)
        report(scan_done, "scanner lf finished", scanner.kind_label.cget("text")[:60])
        report(len(scanner._results) >= 1, "scanner results", str(len(scanner._results)))

        # --- firmware wizard: sees versions and finds the images
        window.show_page("firmware")
        fw = window.pages["firmware"]
        pump(1.0)
        fw.refresh_version()
        fw_ok = pump(30.0, lambda: fw._info is not None)
        report(fw_ok, "firmware page versions",
               (fw._info.client[:40] if fw._info else "no data"))
        report(bool(fw.image_var.get()), "firmware image found", fw.image_var.get())

        # --- console page: type a command and send it
        console = window.pages["console"]
        window.show_page("console")
        console.insert("hw version")
        res.clear()
        window.send("hw version", on_done=done)
        ver_done = pump(45.0, lambda: "cmd" in res)
        report(ver_done and "Client" in strip_ansi(str(res.get("output", ""))),
               "console hw version", f"{len(str(res.get('output', '')))} B")

        # --- long running command and Stop button
        before = window.session.state
        started = window.send("lf tune")  # continuous until Enter
        report(started, "long command started", f"state={before}")
        pump(4.0)
        busy = window.session.busy
        report(busy, "session busy during lf tune")
        window.stop_command()
        stopped = pump(12.0, lambda: not window.session.busy)
        report(stopped, "stop returned to ready", window.session.status_text())
        # After a restart the client needs its prompt again before new commands.
        pump(30.0, lambda: window.session.ready and not window.session.busy)

        # --- dump saving: a successful read must produce files in the dump dir
        dumps = Path(window.settings.dump_dir)
        dumps.mkdir(parents=True, exist_ok=True)

        def names() -> set[str]:
            return {p.name for p in dumps.iterdir() if p.is_file()}

        read_band = ""
        read_files: set[str] = set()
        read_last = None
        for band in ("lf", "hf"):
            window._auto_saved.clear()
            window.last_read = None
            before = names()
            res.clear()
            sent = window.send(f"{band} search", on_done=done)
            if not sent:
                report(False, f"{band} search dispatched", window.session.status_text())
                continue
            pump(90.0, lambda: "cmd" in res)
            last = window.last_read
            created = names() - before
            report(True, f"{band} search finished",
                   (last.title if last else "no tag") + f"; files={len(created)}")
            if last and last.info.found:
                read_band, read_files, read_last = band, created, last
                break

        report(bool(read_last), "tag read captured",
               read_last.title if read_last else "no tag in either band")
        report(bool(read_files), "dump auto-saved",
               ", ".join(sorted(read_files)[:3]) or "no new files")
        if read_last:
            saved = window.save_last_dump(force=True)
            report(bool(saved and saved.exists()), "manual dump save",
                   saved.name if saved else "")

        # --- the client's own dump writer for this tag
        writer_cmd = ""
        if read_band == "lf":
            writer_cmd = "lf t55xx dump -f \"{p}\""
        elif read_band == "hf" and "MIFARE" in (read_last.info.kind if read_last else "").upper():
            writer_cmd = "hf mf dump --1k -f \"{p}\""
        if writer_cmd:
            before = names()
            res.clear()
            window.send(writer_cmd.format(p=dumps / "clientprobe"), on_done=done)
            done_ok = pump(180.0, lambda: "cmd" in res)
            created = names() - before
            report(done_ok, "client dump command finished", f"{len(created)} files")
            # The client only writes files when every block was readable, so an
            # empty result is a valid outcome (the GUI then suggests saving the
            # read result instead).
            report(True, "client dump files (informational)",
                   ", ".join(sorted(created)[:4]) or "none - client skipped saving")

        # --- dumps page: delete selected files
        import tkinter.messagebox as mb

        dumps_page = window.pages["dumps"]
        window.show_page("dumps")
        probe_a = dumps / "zz-test-1.txt"
        probe_b = dumps / "zz-test-2.txt"
        probe_a.write_text("x", encoding="utf-8")
        probe_b.write_text("x", encoding="utf-8")
        dumps_page.refresh()
        ids = [str(i) for i, p in enumerate(dumps_page._paths)
               if p.name.startswith("zz-test")]
        dumps_page.tree.selection_set(ids)
        original_ask = mb.askyesno
        mb.askyesno = lambda *a, **k: True
        try:
            dumps_page.delete_selected()
        finally:
            mb.askyesno = original_ask
        report(not probe_a.exists() and not probe_b.exists(),
               "dumps delete selected", f"selected={len(ids)}")

        # --- antenna tuner dialog against the real device
        from pm3gui.ui.antenna import TuneDialog

        dialog = TuneDialog(window.content, window, "lf")
        dialog.deiconify()
        dialog.update()
        started = dialog.measure()
        report(started, "antenna measure started", window.session.status_text())
        got = pump(45.0, lambda: getattr(dialog, "_readings", {}).get("lf") is not None)
        reading = getattr(dialog, "_readings", {}).get("lf")
        if not got:
            print("session:", window.session.state, "busy:", window.session.busy,
                  "cb:", window._done_cb)
            print("tail:", "\n".join(list(window.session.transcript)[-8:]))
        report(got and reading is not None, "LF tune finished",
               f"{reading.lf_volts:.2f} V" if reading else "no data")
        if reading is not None:
            report(reading.lf_volts > 0, "LF voltage parsed", f"{reading.lf_volts:.2f} V")

        dialog.set_band("hf")
        dialog.update()
        started = dialog.measure()
        report(started, "HF measure started", window.session.status_text())
        got_hf = pump(45.0, lambda: getattr(dialog, "_readings", {}).get("hf") is not None)
        hf = getattr(dialog, "_readings", {}).get("hf")
        report(got_hf and hf is not None, "HF tune finished",
               f"{hf.hf_volts:.2f} V" if hf else "no data")
        if hf is not None:
            report(hf.hf_volts > 0, "HF voltage parsed", f"{hf.hf_volts:.2f} V")
        try:
            from tools.shot import capture

            dialog.update_idletasks()
            dialog.update()
            capture(int(dialog.wm_frame(), 16), ROOT / "shots" / "antenna.png")
        except Exception as exc:
            print("antenna screenshot skipped:", exc)
        dialog.close()

        # --- settings page: port refresh must not block long
        t0 = time.time()
        window.show_page("settings")
        root.update()
        dt = time.time() - t0
        report(dt < 0.6, "settings page opens fast", f"{dt * 1000:.0f} ms")
        pump(6.0, lambda: "COM6" in window.pages["settings"]._port_map.values())
        report("COM6" in window.pages["settings"]._port_map.values(),
               "settings sees COM6", str(len(window.pages["settings"]._port_map)))

    except Exception:
        traceback.print_exc()
        report(False, "unexpected exception", "see traceback")
    return finish(root, window, 0)


def finish(root, window, code: int) -> int:
    try:
        window._closing = True
        window.session.shutdown()
    except Exception:
        pass
    try:
        root.destroy()
    except Exception:
        pass
    failed = [r for r in RESULTS if not r[0]]
    print(f"\n{'PASSED' if not failed else 'FAILED'}  ({len(RESULTS) - len(failed)}/{len(RESULTS)})")
    out = Path(__file__).resolve().parent.parent / "devcheck.json"
    try:
        out.write_text(json.dumps(
            [{"ok": o, "name": n, "detail": d} for o, n, d in RESULTS],
            ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
