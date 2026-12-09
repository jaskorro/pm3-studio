"""Antenna tuning helpers built on the client's ``hw tune`` output."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .catalog import strip_ansi

KV_RE = re.compile(r"(\d{2,3}[.,]\d{2})\s*kHz\s*(optimal)?\s*\.*\s*(-?\d+[.,]\d+)\s*V", re.I)
HF_RE = re.compile(r"13[.,]56\s*MHz\s*\.*\s*(-?\d+[.,]\d+)\s*V", re.I)
LF_STATE_RE = re.compile(r"LF antenna\s*\.*\s*(ok|marginal|unusable)", re.I)
HF_STATE_RE = re.compile(r"HF antenna\s*\(\s*(ok|marginal|unusable)\s*\)", re.I)

# Thresholds follow the client's own judgement (LF marginal < 10 V, HF < 5 V)
# with a little headroom. Values are volts.
LF_MIN_OK = 15.0
LF_MIN_USABLE = 8.0
HF_MIN_OK = 8.0
HF_MIN_USABLE = 5.0
LF_GAUGE_MAX = 30.0
HF_GAUGE_MAX = 15.0

STATE_LABELS = {"ok": "хорошо", "marginal": "на пределе", "unusable": "непригодна"}


def _num(text: str) -> float:
    try:
        return float(text.replace(",", "."))
    except ValueError:
        return 0.0


@dataclass
class TuneReading:
    raw: str = ""
    lf_volts: float = 0.0
    lf_freq: str = ""
    lf_optimal: float = 0.0
    lf_optimal_freq: str = ""
    hf_volts: float = 0.0
    lf_state: str = ""
    hf_state: str = ""

    @property
    def has_lf(self) -> bool:
        return self.lf_optimal > 0 or self.lf_volts > 0

    @property
    def has_hf(self) -> bool:
        return self.hf_volts > 0

    def lf_value(self) -> float:
        return self.lf_optimal or self.lf_volts

    def quality(self, band: str) -> tuple[float, str, str]:
        """Return (0..1 ratio, state key, human label)."""
        if band == "lf":
            volts, state = self.lf_value(), self.lf_state
            best = LF_GAUGE_MAX
            ok_from, usable_from = LF_MIN_OK, LF_MIN_USABLE
        else:
            volts, state = self.hf_volts, self.hf_state
            best = HF_GAUGE_MAX
            ok_from, usable_from = HF_MIN_OK, HF_MIN_USABLE
        if not state:
            if volts >= ok_from:
                state = "ok"
            elif volts >= usable_from:
                state = "marginal"
            else:
                state = "unusable"
        ratio = max(0.0, min(1.0, volts / best)) if volts else 0.0
        return ratio, state, STATE_LABELS.get(state, state)


PROGRESS_RE = re.compile(
    r"(\d+)\s*mV\s*/\s*(\d+)\s*V\s*/\s*(\d+)\s*Vmax", re.I
)


def parse_progress(text: str) -> float:
    """Voltage from the live line of ``lf tune --value`` / ``hf tune --value``.

    The trailing "Vmax" column is a sentinel before the first sample (71 V for
    LF, 65 V for HF), so only the current mV value is used; the peak is tracked
    by the caller.
    """
    clean = strip_ansi(text)
    matches = list(PROGRESS_RE.finditer(clean))
    if not matches:
        return 0.0
    return int(matches[-1].group(1)) / 1000.0


def make_reading(band: str, volts: float) -> TuneReading:
    reading = TuneReading()
    if band == "lf":
        reading.lf_volts = volts
        reading.lf_optimal = volts
    else:
        reading.hf_volts = volts
    return reading


def parse_tune(text: str) -> TuneReading:
    clean = strip_ansi(text)
    reading = TuneReading(raw=clean)
    best = 0.0
    for m in KV_RE.finditer(clean):
        freq, optimal, volts = m.group(1), bool(m.group(2)), _num(m.group(3))
        if optimal:
            reading.lf_optimal = volts
            reading.lf_optimal_freq = freq
        elif volts > best:
            best = volts
            reading.lf_freq = freq
    reading.lf_volts = best
    m = HF_RE.search(clean)
    if m:
        reading.hf_volts = _num(m.group(1))
    m = LF_STATE_RE.search(clean)
    if m:
        reading.lf_state = m.group(1).lower()
    m = HF_STATE_RE.search(clean)
    if m:
        reading.hf_state = m.group(1).lower()
    return reading
