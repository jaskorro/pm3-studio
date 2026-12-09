"""Live checks against the physical Proxmark3 (default COM6).

Run:  python tools/devicetest.py [COMx]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pm3gui import parsing  # noqa: E402
from pm3gui.config import DATA_DIR  # noqa: E402
from pm3gui.detect import build_env, find_client, find_proxspace_root  # noqa: E402
from pm3gui.session import Pm3Session  # noqa: E402

PORT = sys.argv[1] if len(sys.argv) > 1 else "COM6"

failures: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    print(("  ok   " if condition else "  FAIL ") + name + (" " + detail if detail else ""))
    if not condition:
        failures.append(name)


def wait_done(session: Pm3Session, timeout: float) -> tuple | None:
    deadline = time.time() + timeout
    tail: list[str] = []
    while time.time() < deadline:
        try:
            ev = session.events.get(timeout=0.25)
        except Exception:
            continue
        if ev[0] == "line":
            tail.append(ev[1])
            tail = tail[-12:]
        elif ev[0] in ("done", "error", "exit"):
            if ev[0] != "done":
                print("    event:", ev)
            return ev
    print("    timeout, tail:", "\n      ".join(tail))
    return None


def main() -> int:
    root = find_proxspace_root("")
    client = find_client("", root)
    print(f"root={root}\nclient={client}\nport={PORT}\n")
    if not client:
        print("client not found")
        return 1

    session = Pm3Session()
    session.start(
        client,
        PORT,
        build_env(root),
        str(DATA_DIR / "session"),
        str(DATA_DIR / "logs" / "devicetest.log"),
    )
    print("[1] connect + hw version")
    ev = wait_done(session, 40)
    check("connected", ev is not None and ev[0] == "done", repr(ev)[:120])
    if ev is None or ev[0] != "done":
        session.shutdown()
        return 1
    output = ev[2]
    dev = parsing.parse_hw_version(output)
    check("firmware parsed", bool(dev.firmware), dev.firmware)
    check("chip parsed", bool(dev.chip), dev.chip)
    check("bootrom parsed", bool(dev.bootrom), dev.bootrom)
    check("session ready", session.ready)

    for label, cmd, timeout in (
        ("[2] lf search", "lf search", 70),
        ("[3] hf search", "hf search", 90),
        ("[4] hw status", "hw status", 30),
    ):
        print(label)
        check(f"sent {cmd}", session.send(cmd))
        ev = wait_done(session, timeout)
        check(f"finished {cmd}", ev is not None and ev[0] == "done", repr(ev)[:120])
        if ev and ev[0] == "done":
            text = ev[2]
            info = parsing.parse_scan(text)
            print(f"    output {len(text)} B, tag found={info.found} kind={info.kind!r}")
            print("    " + "\n    ".join([ln for ln in text.splitlines() if ln.strip()][:6]))
        check("marker cleared", session._current_marker == "")

    print("[5] console echo")
    check("sent echo", session.send("rem devicetest-echo"))
    ev = wait_done(session, 20)
    check("echo done", ev is not None and ev[0] == "done")

    print("[6] shutdown")
    session.shutdown()
    check("stopped", not session.running)

    print()
    if failures:
        print("FAILURES:", len(failures))
        for f in failures:
            print(" -", f)
        return 1
    print("DEVICE CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
