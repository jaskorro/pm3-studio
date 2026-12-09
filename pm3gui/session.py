"""Persistent Proxmark3 client process and stream handling.

The client is an interactive line oriented program.  We keep one process alive
for the whole GUI session and write commands into its stdin.  Completion of a
command is detected with an *invisible* ``rem`` marker queued right after the
command; ``rem`` prints a single line which never reaches the UI.
"""
from __future__ import annotations

import codecs
import os
import queue
import re
import subprocess
import threading
import time
from collections import deque
from pathlib import Path

CREATE_NO_WINDOW = 0x08000000

# Commands which wait for the user (usually for Enter) and therefore must not be
# followed by an automatic marker.
INTERACTIVE_PREFIXES = (
    "hf mf sim",
    "hf mfu sim",
    "hf mfdes sim",
    "hf 14a sim",
    "hf 14b sim",
    "hf 15 sim",
    "hf iclass sim",
    "hf iclass tagsim",
    "hf legic sim",
    "hf felica sim",
    "hf topaz sim",
    "lf sim",
    "lf tune",
    "hf tune",
    "hw tune",
    "lf sniff",
    "hf sniff",
    "hf 14a sniff",
    "hf 15 sniff",
    "hf iclass sniff",
    "hf mf sniff",
    "hf 14a reader -@",
    "lf em 410x reader -@",
    "lf hid reader -@",
)


def is_interactive(cmd: str) -> bool:
    low = " ".join(cmd.strip().lower().split())
    return any(low == p or low.startswith(p + " ") for p in INTERACTIVE_PREFIXES)


class Pm3Session:
    """Owns the proxmark3.exe child process.

    Events pushed to :attr:`events` (all consumed from the Tk main thread):

    ``("state", "idle"|"starting"|"ready"|"busy"|"error")``
    ``("line", text)``                 complete output line (no EOL)
    ``("done", cmd, output, stopped)`` command finished
    ``("exit", code, message)``
    ``("notice", text)``
    """

    def __init__(self) -> None:
        self.events: "queue.Queue[tuple]" = queue.Queue()
        self.proc: subprocess.Popen[bytes] | None = None
        self.state = "idle"
        self.port = ""
        self.offline = False
        self.client_path = ""
        self._env: dict[str, str] = {}
        self._workdir = ""
        self._log = None
        self._reader: threading.Thread | None = None
        self._writer: threading.Thread | None = None
        self._write_q: "queue.Queue[tuple[bytes, float] | None]" = queue.Queue()
        self._closing = False
        self._seq = 0
        self._busy = False
        self._current_cmd = ""
        self._current_marker = ""
        self._current_interactive = False
        self._cmd_lines: list[str] = []
        self._line_buf = ""
        self._decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self._start_time = 0.0
        self._got_initial = False
        self._gen = 0
        self._pending_initial = ""
        self._initial_lock = threading.Lock()
        self.transcript: deque[str] = deque(maxlen=6000)
        self.last_version_output = ""
        self.last_progress = ""

    # ------------------------------------------------------------------ state
    @property
    def busy(self) -> bool:
        return self._busy

    @property
    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    @property
    def ready(self) -> bool:
        return self.running and self.state in ("ready", "busy") and self._got_initial

    def status_text(self) -> str:
        if self.state == "idle":
            return "Не подключено"
        if self.state == "starting":
            return "Подключение…"
        if self.offline:
            return "Офлайн-режим"
        if self.state == "busy":
            return f"{self.port} · выполняется"
        if self.state == "ready":
            return f"{self.port} · готово"
        return "Ошибка"

    # ------------------------------------------------------------------ start
    def start(
        self,
        client_path: str,
        port: str,
        env: dict[str, str],
        workdir: str,
        log_path: str,
        initial_cmd: str = "hw version",
    ) -> None:
        self.shutdown(quiet=True)
        self.client_path = client_path
        self.port = port or ""
        self.offline = not bool(port)
        self._env = dict(env)
        self._workdir = workdir
        self._closing = False
        self._got_initial = False
        self._line_buf = ""
        self.last_progress = ""
        self._decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self._seq = 0
        self._busy = False
        self._current_marker = ""
        self._cmd_lines = []
        try:
            Path(workdir).mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        try:
            self._log = open(log_path, "a", encoding="utf-8", errors="replace")
            self._log.write(
                f"\n===== PM3 - studio session {time.strftime('%Y-%m-%d %H:%M:%S')} "
                f"port={port or 'offline'} =====\n"
            )
            self._log.flush()
        except Exception:
            self._log = None

        args = [client_path]
        if port:
            args.append(port)
        args += ["-f", "--incognito"]
        try:
            self.proc = subprocess.Popen(
                args,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                bufsize=0,
                cwd=workdir,
                env=self._env,
                creationflags=CREATE_NO_WINDOW,
            )
        except Exception as exc:
            self.proc = None
            self.state = "error"
            self.events.put(("error", f"Не удалось запустить клиент: {exc}"))
            self.events.put(("state", self.state))
            return

        self._start_time = time.time()
        self._set_state("starting")
        self.events.put(
            ("notice", f"Запуск {Path(client_path).name} {'· ' + port if port else '· офлайн'}")
        )
        self._gen += 1
        gen = self._gen
        try:
            self._write_q.put_nowait(None)
        except Exception:
            pass
        self._write_q = queue.Queue()
        self._reader = threading.Thread(
            target=self._read_loop, args=(gen,), name="pm3-reader", daemon=True
        )
        self._reader.start()
        self._writer = threading.Thread(
            target=self._write_loop, args=(gen,), name="pm3-writer", daemon=True
        )
        self._writer.start()
        if initial_cmd:
            # The client discards stdin that arrives before its prompt, so the
            # command is queued and flushed once the first prompt is printed.
            self._pending_initial = initial_cmd
            self._begin_command(initial_cmd, interactive=False, started=False)
            threading.Thread(target=self._flush_initial_fallback, daemon=True).start()
        # watchdog for a client that neither starts nor exits
        threading.Thread(target=self._startup_watchdog, daemon=True).start()

    def _send_pending_initial(self) -> None:
        with self._initial_lock:
            cmd = self._pending_initial
            if not cmd:
                return
            self._pending_initial = ""
        self.events.put(("sent", cmd))
        self._write_q.put((cmd.encode("utf-8") + b"\n", 0.0))
        self._write_q.put((f"rem {self._current_marker}\n".encode("utf-8"), 0.1))

    def _flush_initial_fallback(self) -> None:
        """If no prompt was detected (e.g. unusual client build), send anyway."""
        deadline = time.time() + 6
        while time.time() < deadline:
            if not self._pending_initial or not self.running:
                return
            time.sleep(0.1)
        if self._pending_initial and self.running:
            self._send_pending_initial()

    def _startup_watchdog(self) -> None:
        deadline = time.time() + 25
        while time.time() < deadline:
            if not self.running or self._got_initial:
                return
            time.sleep(0.4)
        if self.running and not self._got_initial:
            tail = "\n".join(list(self.transcript)[-8:])
            self.events.put(("error", "Клиент не ответил за 25 секунд." + (f"\n{tail}" if tail else "")))
            self._set_state("error")

    # ----------------------------------------------------------------- output
    def _read_loop(self, gen: int) -> None:
        proc = self.proc
        assert proc is not None and proc.stdout is not None
        try:
            while True:
                chunk = os.read(proc.stdout.fileno(), 4096)
                if not chunk:
                    break
                if gen != self._gen:
                    return
                text = self._decoder.decode(chunk)
                if text:
                    self._handle_text(text)
        except Exception:
            pass
        finally:
            if gen == self._gen:
                self._finish_process()

    def _handle_text(self, text: str) -> None:
        self._line_buf += text
        # Consume complete lines; a lone \r rewrites the current line.
        while True:
            nl = self._line_buf.find("\n")
            if nl < 0:
                # Keep only the tail after a bare \r (progress rewrites), but do
                # not treat the \r of a CRLF pair as a rewrite.
                if "\r" in self._line_buf:
                    tail = self._line_buf.rsplit("\r", 1)[-1]
                    if tail:
                        self._line_buf = tail
                break
            raw = self._line_buf[:nl]
            self._line_buf = self._line_buf[nl + 1:]
            raw = raw.rstrip("\r")
            if "\r" in raw:
                raw = raw.rsplit("\r", 1)[-1]
            self._emit_line(raw)
        # Show progress lines that are complete but not newline terminated
        # (e.g. key checking bars) at most twice a second.
        if len(self._line_buf) > 300:
            self._line_buf = self._line_buf[-300:]
        # Latest live progress (``lf tune --value`` rewrites one line).
        self.last_progress = self._line_buf

    def _emit_line(self, line: str) -> None:
        # Flush the queued initial command as soon as the client is ready.
        if self._pending_initial and "pm3 -->" in line:
            self._send_pending_initial()
        # Ignore the internal markers and the prompt line that invoked them.
        if self._current_marker and self._current_marker in line:
            is_echo = "-->" in line and "rem " in line
            if is_echo:
                return
            if self._busy:
                self._finish_command(stopped=False)
            return
        if not self._got_initial and line.strip():
            # startup chatter still counts as output
            pass
        self.transcript.append(line)
        if self._log:
            try:
                self._log.write(line + "\n")
                self._log.flush()
            except Exception:
                pass
        self.events.put(("line", line))
        if self._busy:
            self._cmd_lines.append(line)

    def _finish_process(self) -> None:
        code = self.proc.poll() if self.proc else None
        was_ready = self._got_initial
        if self._busy:
            self._finish_command(stopped=True)
        self._set_state("idle" if was_ready else "error")
        msg = ""
        if code not in (0, None):
            msg = f"Клиент завершился с кодом {code}"
        elif not was_ready:
            msg = "Клиент завершился до установки соединения"
        self.events.put(("exit", code, msg))
        self.proc = None
        self._got_initial = False
        if self._log:
            try:
                self._log.write(f"===== session end (code={code}) =====\n")
                self._log.close()
            except Exception:
                pass
            self._log = None

    # ------------------------------------------------------------------ write
    def _write_loop(self, gen: int) -> None:
        while gen == self._gen:
            item = self._write_q.get()
            if item is None:
                break
            data, delay = item
            if delay:
                time.sleep(delay)
            if gen != self._gen:
                break
            proc = self.proc
            if proc is None or proc.poll() is not None or proc.stdin is None:
                continue
            try:
                proc.stdin.write(data)
                proc.stdin.flush()
            except Exception:
                break

    def _begin_command(self, cmd: str, interactive: bool, started: bool = True) -> None:
        self._busy = True
        self._current_cmd = cmd
        self._current_interactive = interactive
        self._cmd_lines = []
        self._seq += 1
        self._current_marker = f"__PM3GUI_DONE_{self._seq}__"
        if started:
            self._set_state("busy")
            self.events.put(("sent", cmd))

    def send(self, cmd: str, force_marker: bool | None = None) -> bool:
        cmd = cmd.strip()
        if not self.running:
            self.events.put(("notice", "Нет подключения"))
            return False
        if self.state == "starting" or not self._got_initial:
            # The client drops stdin written before its prompt; queueing here
            # would silently lose the command, so report it instead.
            self.events.put(("notice", "Клиент ещё запускается — подождите пару секунд"))
            return False
        if self._busy:
            self.events.put(("notice", "Дождитесь завершения текущей команды или нажмите «Стоп»"))
            return False
        interactive = is_interactive(cmd) if force_marker is None else not force_marker
        self._begin_command(cmd, interactive=interactive, started=True)
        self._write_q.put((cmd.encode("utf-8") + b"\n", 0.0))
        if not interactive:
            marker = self._current_marker
            self._write_q.put((f"rem {marker}\n".encode("utf-8"), 0.02))
        return True

    def stop(self) -> None:
        """Try to leave a continuous/interactive command."""
        if not self.running:
            return
        if not self._busy:
            self._write_q.put((b"\n", 0.0))
            return
        self._write_q.put((b"\n", 0.0))
        if self._current_interactive and self._current_marker:
            marker = self._current_marker
            self._write_q.put((f"rem {marker}\n".encode("utf-8"), 0.45))
        # If it did not help, restart the client (and with it the connection).
        threading.Thread(target=self._stop_watchdog, args=(self._seq,), daemon=True).start()
        self.events.put(("notice", "Отправлен Enter — ожидание остановки…"))

    def _stop_watchdog(self, seq: int) -> None:
        time.sleep(2.2)
        if self._busy and self._seq == seq and self.running:
            self.events.put(("notice", "Команда не остановилась — перезапуск клиента"))
            self.restart()

    def restart(self) -> None:
        client, port, env, workdir = self.client_path, self.port, self._env, self._workdir
        log_path = ""
        if self._log:
            try:
                log_path = self._log.name
            except Exception:
                log_path = ""
        self.shutdown(quiet=True)
        time.sleep(0.2)
        if client:
            self.start(client, port, env, workdir, log_path or (Path(workdir) / "session.log"))

    # ---------------------------------------------------------------- helpers
    def _set_state(self, state: str) -> None:
        if state == self.state:
            return
        self.state = state
        self.events.put(("state", state))

    def _finish_command(self, stopped: bool) -> None:
        cmd = self._current_cmd
        output = "\n".join(self._cmd_lines)
        self._busy = False
        self._current_marker = ""
        if cmd.strip().lower().startswith("hw version"):
            self.last_version_output = output
        self._got_initial = True
        self._set_state("ready")
        self.events.put(("done", cmd, output, stopped))

    def shutdown(self, quiet: bool = False) -> None:
        self._closing = True
        self._gen += 1
        proc = self.proc
        if proc is not None and proc.poll() is None:
            try:
                if proc.stdin:
                    proc.stdin.write(b"quit\n")
                    proc.stdin.flush()
            except Exception:
                pass
            for _ in range(12):
                if proc.poll() is not None:
                    break
                time.sleep(0.08)
            if proc.poll() is None:
                try:
                    proc.kill()
                except Exception:
                    pass
        self._write_q.put(None)
        self.proc = None
        self._busy = False
        self._current_marker = ""
        self._got_initial = False
        self._pending_initial = ""
        if self._log:
            try:
                self._log.close()
            except Exception:
                pass
            self._log = None
        if not quiet:
            self._set_state("idle")
