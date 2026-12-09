"""Antenna tuning dialog: measures the coil and guides the trimmer."""
from __future__ import annotations

import time
import tkinter as tk

from .. import antenna
from . import theme
from .widgets import Button

BG = theme.SURFACE
GAUGE_BG = theme.SURFACE2
COLORS = {
    "ok": theme.GREEN,
    "marginal": theme.YELLOW,
    "unusable": theme.RED,
    "": theme.MUTED,
}

LF_HINT = (
    "Возьмите пластиковую отвёртку и медленно вращайте подстроечный конденсатор "
    "на LF-антенне (синий или жёлтый квадратик). Добейтесь максимума напряжения: "
    "индикатор должен стать зелёным. Метка и металл рядом с антенной мешают замеру."
)
HF_HINT = (
    "У HF-антенны нет подстроечника — проверяется исправность. Норма 8–20 В; "
    "если меньше, проверьте подключение антенного разъёма, уберите карты и "
    "металл рядом с платой и повторите замер."
)

#: How many measurement iterations one press performs (each is a few ms).
ITERATIONS = 40


class TuneDialog(tk.Toplevel):
    """Live antenna measurement built on the client's ``tune`` commands."""

    def __init__(self, parent: tk.Misc, app, band: str = "lf") -> None:
        super().__init__(parent, bg=theme.BG)
        self.title("Настройка антенны — PM3 - studio")
        self.app = app
        self.band = band if band in ("lf", "hf") else "lf"
        self.auto = tk.BooleanVar(value=False)
        self._busy = False
        self._closed = False
        self._count = 0
        self._peak = 0.0
        self._last_auto = 0.0
        self._started_at = 0.0
        self._poll_id = None
        self._after_id = None
        self._max = {"lf": 0.0, "hf": 0.0}
        self._readings: dict[str, antenna.TuneReading] = {}

        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())

        head = tk.Frame(self, bg=theme.BG)
        head.pack(fill="x", padx=18, pady=(16, 8))
        tk.Label(
            head, text="Настройка антенны", bg=theme.BG, fg=theme.TEXT,
            font=theme.FONTS["h1"], anchor="w",
        ).pack(side="left")

        switch = tk.Frame(self, bg=theme.BG)
        switch.pack(fill="x", padx=18)
        self.band_buttons: dict[str, Button] = {}
        for key, label in (("lf", "LF · 125 кГц"), ("hf", "HF · 13.56 МГц")):
            btn = Button(
                switch, label, command=lambda k=key: self.set_band(k),
                kind="primary" if key == self.band else "secondary", small=True,
            )
            btn.pack(side="left", padx=(0, 8))
            self.band_buttons[key] = btn

        card = tk.Frame(self, bg=BG, highlightbackground=theme.BORDER, highlightthickness=1)
        card.pack(fill="x", padx=18, pady=(12, 10))

        self.value_label = tk.Label(
            card, text="— В", bg=BG, fg=theme.MUTED, font=theme.FONTS["display"], anchor="w"
        )
        self.value_label.pack(fill="x", padx=16, pady=(12, 0))
        self.state_label = tk.Label(
            card, text="нет данных", bg=BG, fg=theme.MUTED, font=theme.FONTS["small"], anchor="w"
        )
        self.state_label.pack(fill="x", padx=16)

        self.gauge = tk.Canvas(card, height=20, bg=GAUGE_BG, highlightthickness=0, bd=0, width=460)
        self.gauge.pack(fill="x", padx=16, pady=(10, 6))
        self._fill = self.gauge.create_rectangle(0, 0, 0, 20, fill=theme.GREEN, outline="")
        self.gauge.bind("<Configure>", lambda _e: self._redraw())

        self.detail = tk.Label(
            card, text="", bg=BG, fg=theme.MUTED2, font=theme.FONTS["tiny"], anchor="w",
            justify="left", wraplength=440,
        )
        self.detail.pack(fill="x", padx=16, pady=(0, 12))

        self.hint = tk.Label(
            self, text="", bg=theme.BLUE_DARK, fg="#bcd9ff", font=theme.FONTS["small"],
            anchor="w", justify="left", wraplength=500, padx=12, pady=9,
        )
        self.hint.pack(fill="x", padx=18, pady=(0, 10))

        controls = tk.Frame(self, bg=theme.BG)
        controls.pack(fill="x", padx=18, pady=(0, 16))
        self.measure_btn = Button(controls, "Измерить", command=self.measure, kind="primary")
        self.measure_btn.pack(side="left")
        tk.Checkbutton(
            controls, text="Измерять непрерывно", variable=self.auto,
            bg=theme.BG, fg=theme.TEXT, activebackground=theme.BG,
            activeforeground=theme.TEXT, selectcolor=theme.SURFACE2,
            font=theme.FONTS["small"], bd=0, highlightthickness=0,
            command=self._auto_changed,
        ).pack(side="left", padx=(12, 0))
        Button(controls, "Закрыть", command=self.close, kind="ghost").pack(side="right")

        self.status = tk.Label(
            self, text="", bg=theme.BG, fg=theme.MUTED2, font=theme.FONTS["tiny"], anchor="w"
        )
        self.status.pack(fill="x", padx=18, pady=(0, 12))

        self.protocol("WM_DELETE_WINDOW", self.close)
        self.set_band(self.band)
        try:
            self.grab_set()
        except tk.TclError:
            pass
        self._tick()

    # ------------------------------------------------------------------ bands
    def set_band(self, band: str) -> None:
        self.band = band
        for key, btn in self.band_buttons.items():
            btn.set_kind("primary" if key == band else "secondary")
        self.hint.configure(text=LF_HINT if band == "lf" else HF_HINT)
        self._show(self._readings.get(band))

    # ------------------------------------------------------------------ state
    def _connected(self) -> bool:
        return self.app.session.state in ("ready", "busy")

    def _tick(self) -> None:
        if self._closed:
            return
        connected = self._connected()
        self.measure_btn.set_enabled(connected and not self._busy)
        if not connected:
            self.status.configure(text="Устройство не подключено — измерения недоступны")
        elif self._busy:
            self.status.configure(text="Измерение…")
        else:
            self.status.configure(
                text=f"Измерений: {self._count} · максимум {self._max[self.band]:.2f} В"
            )
        if (
            self.auto.get()
            and connected
            and not self._busy
            and time.time() - self._last_auto > 1.2
        ):
            self.measure()
        self._after_id = self.after(500, self._tick)

    # ------------------------------------------------------------------ measure
    def measure(self) -> bool:
        if self._busy or not self._connected():
            return False
        self._busy = True
        self._peak = 0.0
        self._started_at = time.time()
        self.measure_btn.set_enabled(False)
        cmd = f"{self.band} tune -n {ITERATIONS} --value"
        if not self.app.send(cmd, on_done=self._on_done, force_marker=True):
            self._busy = False
            self.app.notify("Не удалось запустить измерение", error=True)
            return False
        self._poll_progress()
        return True

    def _poll_progress(self) -> None:
        if not self._busy or self._closed:
            return
        value = antenna.parse_progress(self.app.session.last_progress)
        if value > self._peak:
            self._peak = value
            self._show(antenna.make_reading(self.band, value))
        if time.time() - self._started_at > 20:
            # Never leave the client stuck in a continuous loop.
            self.app.session.stop()
        self._poll_id = self.after(150, self._poll_progress)

    def _on_done(self, cmd: str, output: str, stopped: bool) -> None:
        self._busy = False
        self._last_auto = time.time()
        if self._poll_id:
            try:
                self.after_cancel(self._poll_id)
            except tk.TclError:
                pass
            self._poll_id = None
        if self._closed:
            return
        live = antenna.parse_progress(self.app.session.last_progress)
        value = max(self._peak, live)
        reading = antenna.make_reading(self.band, value)
        reading.raw = output or self.app.session.last_progress
        self._readings[self.band] = reading
        self._count += 1
        if value > self._max[self.band]:
            self._max[self.band] = value
        self._show(reading)

    # ------------------------------------------------------------------ paint
    def _show(self, reading: "antenna.TuneReading | None") -> None:
        band = self.band
        if reading is None:
            self.value_label.configure(text="— В", fg=theme.MUTED)
            self.state_label.configure(text="нет данных", fg=theme.MUTED)
            self.detail.configure(text="")
            self._redraw(0.0, "")
            return
        volts = reading.lf_value() if band == "lf" else reading.hf_volts
        ratio, state, label = reading.quality(band)
        color = COLORS.get(state, theme.MUTED)
        self.value_label.configure(text=f"{volts:.2f} В", fg=color)
        self.state_label.configure(text=label, fg=color)
        if band == "lf":
            detail = f"125 кГц: {volts:.2f} В"
        else:
            detail = f"13.56 МГц: {volts:.2f} В"
        if self._max[band] > 0:
            detail += f" · максимум {self._max[band]:.2f} В"
        self.detail.configure(text=detail)
        self._redraw(ratio, color)

    def _redraw(self, ratio: float | None = None, color: str | None = None) -> None:
        width = max(10, self.gauge.winfo_width())
        if ratio is None:
            ratio, color = getattr(self, "_ratio", 0.0), getattr(self, "_color", theme.GREEN)
        self._ratio, self._color = ratio, color
        self.gauge.coords(self._fill, 0, 0, int(width * max(0.0, min(1.0, ratio))), 20)
        self.gauge.itemconfigure(self._fill, fill=color or theme.GREEN)

    # ------------------------------------------------------------------ close
    def _auto_changed(self) -> None:
        if self.auto.get() and not self._busy and self._connected():
            self.measure()

    def close(self) -> None:
        self._closed = True
        for ident in (self._after_id, self._poll_id):
            if ident:
                try:
                    self.after_cancel(ident)
                except tk.TclError:
                    pass
        self._after_id = self._poll_id = None
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()
