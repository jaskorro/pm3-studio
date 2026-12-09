"""End-to-end checks that do not need the physical device (offline client)."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pm3gui import parsing  # noqa: E402
from pm3gui.config import DATA_DIR  # noqa: E402
from pm3gui.detect import build_env, find_client, find_proxspace_root  # noqa: E402
from pm3gui.session import Pm3Session, is_interactive  # noqa: E402
from pm3gui.workflows import ALL_WORKFLOWS  # noqa: E402

failures: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    if condition:
        print(f"  ok   {name}")
    else:
        print(f"  FAIL {name} {detail}")
        failures.append(name)


# --------------------------------------------------------------------- parsing
print("parsing")
classic = """[=] --- Tag Information ---------------------------
[+] UID: 04 5A 2B 1A 2B 3C 80
[+] ATQA: 00 04
[+]  SAK: 08 [2]
[+] Possible types:
[+]    MIFARE Classic 1K
"""
info = parsing.parse_scan(classic)
check("uid", info.uid == "045A2B1A2B3C80", info.uid)
check("atqa", info.atqa == "0004", info.atqa)
check("sak", info.sak == "08", info.sak)
check("kind", info.kind == "MIFARE Classic", info.kind)
check("found", info.found)

em = """[+] EM 410x TAG ID: 0F0368568B
[+] Raw: 0F0368568B
"""
info = parsing.parse_scan(em)
check("em id", info.em_id == "0F0368568B", info.em_id)
check("em found", info.found)
check("em protocol", info.protocol == "LF 125 kHz", info.protocol)

none = "[!] No known tag found\n"
check("no tag", not parsing.parse_scan(none).found)
hf_none = "[!] No known/supported 13.56 MHz tags found\n"
info = parsing.parse_scan(hf_none)
check("no tag hf", not info.found, f"found={info.found} kind={info.kind!r}")
lf_none = "[=] Searching for auth LF and special cases...\n[=] Couldn't identify a chipset\n"
check("no tag lf", not parsing.parse_scan(lf_none).found)

ver = """[ Client ]
Iceman/master/v4.21611-suspect 2026-04-14
Compiler: MinGW-w64 16.1.0

[ Model ]
Firmware.... Iceman/master/v4.21611-suspect
Bootrom....  4.0.1

[ ARM ]
Bootrom....  4.0.1
OS........   Iceman/master/v4.21611-suspect

[ Hardware ]
--= uC: AT91SAM7S512 Rev B
--= Embedded flash memory 512K
"""
dev = parsing.parse_hw_version(ver)
check("fw", "Iceman" in dev.firmware, dev.firmware)
check("bootrom", dev.bootrom == "4.0.1", dev.bootrom)
check("chip", "AT91" in dev.chip, dev.chip)

# ------------------------------------------------------------------- workflows
print("workflows")
for wf in ALL_WORKFLOWS.values():
    vals = wf.blank_values(str(DATA_DIR / "dumps"))
    cmd = wf.render(vals)
    check(f"render {wf.id}", bool(cmd), cmd)

card = ALL_WORKFLOWS["lf_em_clone"]
vals = card.blank_values(str(DATA_DIR))
vals["id"] = "0F0368568B"
check("clone cmd", card.render(vals) == "lf em 410x clone --id 0F0368568B", card.render(vals))
vals["target"] = "--q5"
check("clone q5", "--q5" in card.render(vals), card.render(vals))

mf = ALL_WORKFLOWS["mf_dump"]
vals = mf.blank_values(str(DATA_DIR))
vals["file"] = r"C:\temp\dump.bin"
check("quoted path", '"C:\\temp\\dump.bin"' in mf.render(vals), mf.render(vals))
check("size default", "--1k" in mf.render(vals), mf.render(vals))

bad = ALL_WORKFLOWS["mf_wrbl"].blank_values(str(DATA_DIR))
bad["data"] = "0011"
check("validate hex", bool(ALL_WORKFLOWS["mf_wrbl"].validate(bad)))
bad["data"] = "00" * 16
check("validate ok", ALL_WORKFLOWS["mf_wrbl"].validate(bad) == "")

check("interactive detect", is_interactive("hf mf sim --1k"))
check("interactive detect 2", is_interactive("lf tune --mix"))
check("marker for plain", not is_interactive("hf search"))

# --------------------------------------------------------------------- session
print("offline session")
client = find_client("", find_proxspace_root("")) or r"D:\ProxSpace\pm3\client\proxmark3.exe"
if not Path(client).is_file():
    print("  skip: client not found")
else:
    session = Pm3Session()
    session.start(
        client,
        "",
        build_env(find_proxspace_root("")),
        str(DATA_DIR / "session"),
        str(DATA_DIR / "logs" / "selftest.log"),
    )
    deadline = time.time() + 25
    got_done = None
    lines = []
    while time.time() < deadline:
        try:
            ev = session.events.get(timeout=0.2)
        except Exception:
            continue
        lines.append(ev)
        if ev[0] == "done":
            got_done = ev
            break
        if ev[0] == "error":
            break
    check("session started", got_done is not None, repr(lines[-4:]))
    if got_done:
        check("session ready", session.ready)
        check("hw version output", "Client" in (got_done[2] or ""), (got_done[2] or "")[:80])

        # a command that fails offline but must still finish via marker
        session.send("hf search")
        got = None
        deadline = time.time() + 20
        while time.time() < deadline:
            try:
                ev = session.events.get(timeout=0.2)
            except Exception:
                continue
            if ev[0] == "done":
                got = ev
                break
        check("offline command finished", got is not None)
        check("no marker leaked", session._current_marker == "")
    session.shutdown()

# -------------------------------------------------------------------------- ui
print("ui")
os.environ["PM3GUI_NO_AUTOCONNECT"] = "1"
import tkinter as tk

from pm3gui.ui.mainwindow import MainWindow

root = tk.Tk()
root.geometry("1400x900+30+30")
window = MainWindow(root)
root.update_idletasks()
root.update()
check("pages registered", len(window.pages) == 11, str(len(window.pages)))
for key in window.pages:
    window.show_page(key)
    root.update_idletasks()
    root.update()
    page = window.pages[key]
    mapped = [c for c in page.winfo_children() if c.winfo_manager()]
    check(f"page {key} visible", bool(page.winfo_manager()) and page.winfo_width() > 400,
          f"{page.winfo_width()}x{page.winfo_height()} children={len(mapped)}")
    # right edge overflow inside content
    for child in page.winfo_children():
        if not child.winfo_manager():
            continue
        right = child.winfo_x() + child.winfo_width()
        if right > page.winfo_width() + 2:
            check(f"page {key} overflow {child.winfo_class()}", False, f"{right}>{page.winfo_width()}")
window.show_page("dashboard")
root.update()
check("nav count", len(window.nav_items) == 11, str(len(window.nav_items)))
for key, item in window.nav_items.items():
    if item.winfo_y() + item.winfo_height() > window.sidebar.winfo_height():
        check(f"nav {key} inside sidebar", False,
              f"{item.winfo_y()}+{item.winfo_height()} > {window.sidebar.winfo_height()}")
check("selected page", window.current_page == "dashboard")
window._closing = True
try:
    window.session.shutdown()
except Exception:
    pass
root.destroy()

print()
if failures:
    print("FAILURES:", len(failures))
    for f in failures:
        print(" -", f)
    raise SystemExit(1)
print("ALL CHECKS PASSED")
