"""Audio-Kette: Noise Gate -> EQ -> Kompressor -> De-Esser -> Limiter.

Blockweise Verarbeitung mit numpy/scipy. Regelgrössen (Gate, Kompressor,
De-Esser, Limiter) werden pro Block bestimmt und innerhalb des Blocks linear
interpoliert, damit keine Sprünge entstehen. Der Limiter arbeitet mit einem
Block Vorschau (Lookahead) und kann daher die Decke sicher halten.
"""
import copy
import math

import numpy as np
from scipy.signal import sosfilt

FS = 48000
CEIL_DB = -1.0
SPEC_FMAX = 4000
SPEC_BINS = 256
FFT_N = 2048

DEFAULT_STATE = {
    "bypass": False,
    "gate": {"on": True, "thr": -45, "range": 25, "attack": 1, "hold": 150, "release": 200},
    "eq": {"on": True, "bands": [
        {"id": "HPF", "type": "hp", "f": 120, "q": 0.71, "g": 0},
        {"id": "LOW", "type": "peak", "f": 250, "q": 1.0, "g": -4},
        {"id": "MID", "type": "peak", "f": 1000, "q": 1.0, "g": 0},
        {"id": "PRES", "type": "peak", "f": 2000, "q": 1.2, "g": 3.5},
        {"id": "LPF", "type": "lp", "f": 2900, "q": 0.71, "g": 0},
    ]},
    "comp": {"on": True, "thr": -26, "ratio": 4, "attack": 5, "release": 100, "makeup": 8},
    "deess": {"on": True, "freq": 3000, "thr": -32, "range": 4},
}

RANGES = {
    "gate": {"thr": (-80, -10), "range": (0, 60), "attack": (0.1, 20), "hold": (0, 500), "release": (10, 1000)},
    "comp": {"thr": (-50, 0), "ratio": (1, 12), "attack": (0.1, 50), "release": (10, 500), "makeup": (0, 24)},
    "deess": {"freq": (1500, 8000), "thr": (-60, 0), "range": (0, 12)},
}
BAND_F = {"hp": (20, 400), "lp": (1800, 4000), "peak": (100, 3900)}
BAND_G = (-15, 15)
BAND_Q = (0.3, 8)


def _clamp(v, lo, hi):
    return max(lo, min(hi, float(v)))


def sanitize_state(s):
    """Fehlende Werte mit Defaults auffüllen und alles auf gültige Bereiche begrenzen."""
    out = copy.deepcopy(DEFAULT_STATE)
    if not isinstance(s, dict):
        return out
    out["bypass"] = bool(s.get("bypass", False))
    for mod, keys in RANGES.items():
        src = s.get(mod) or {}
        if "on" in src:
            out[mod]["on"] = bool(src["on"])
        for k, (lo, hi) in keys.items():
            if k in src:
                try:
                    out[mod][k] = _clamp(src[k], lo, hi)
                except (TypeError, ValueError):
                    pass
    eq = s.get("eq") or {}
    if "on" in eq:
        out["eq"]["on"] = bool(eq["on"])
    bands = eq.get("bands")
    if isinstance(bands, list) and len(bands) == len(out["eq"]["bands"]):
        for dst, src in zip(out["eq"]["bands"], bands):
            if not isinstance(src, dict):
                continue
            try:
                if "f" in src:
                    dst["f"] = _clamp(src["f"], *BAND_F[dst["type"]])
                if "g" in src:
                    dst["g"] = _clamp(src["g"], *BAND_G)
                if "q" in src:
                    dst["q"] = _clamp(src["q"], *BAND_Q)
            except (TypeError, ValueError):
                pass
    return out


def apply_set(state, path, value):
    """Einen Parameter per Pfad setzen ('comp.thr', 'eq.bands.3.g', 'bypass').
    Gibt den tatsächlich gesetzten Wert zurück oder wirft ValueError."""
    p = str(path).split(".")
    if p == ["bypass"]:
        state["bypass"] = bool(value)
        return state["bypass"]
    if len(p) == 2 and p[0] in ("gate", "comp", "deess", "eq") and p[1] == "on":
        state[p[0]]["on"] = bool(value)
        return state[p[0]]["on"]
    if len(p) == 2 and p[0] in RANGES and p[1] in RANGES[p[0]]:
        state[p[0]][p[1]] = _clamp(value, *RANGES[p[0]][p[1]])
        return state[p[0]][p[1]]
    if len(p) == 4 and p[0] == "eq" and p[1] == "bands" and p[3] in ("f", "g", "q"):
        i = int(p[2])
        bands = state["eq"]["bands"]
        if not 0 <= i < len(bands):
            raise ValueError("band index")
        b = bands[i]
        rng = {"f": BAND_F[b["type"]], "g": BAND_G, "q": BAND_Q}[p[3]]
        b[p[3]] = _clamp(value, *rng)
        return b[p[3]]
    raise ValueError(f"unbekannter Pfad: {path}")


def biquad(kind, f, q, g=0.0, fs=FS):
    """RBJ-Biquad als normierte SOS-Zeile [b0 b1 b2 1 a1 a2]."""
    f = min(f, fs * 0.45)
    w0 = 2 * math.pi * f / fs
    c, al = math.cos(w0), math.sin(w0) / (2 * q)
    if kind == "peak":
        A = 10 ** (g / 40)
        b = [1 + al * A, -2 * c, 1 - al * A]
        a = [1 + al / A, -2 * c, 1 - al / A]
    elif kind == "hp":
        b = [(1 + c) / 2, -(1 + c), (1 + c) / 2]
        a = [1 + al, -2 * c, 1 - al]
    elif kind == "lp":
        b = [(1 - c) / 2, 1 - c, (1 - c) / 2]
        a = [1 + al, -2 * c, 1 - al]
    elif kind == "bp":  # konstante 0-dB-Spitze
        b = [al, 0.0, -al]
        a = [1 + al, -2 * c, 1 - al]
    else:
        raise ValueError(kind)
    return [b[0] / a[0], b[1] / a[0], b[2] / a[0], 1.0, a[1] / a[0], a[2] / a[0]]


def eq_sos(bands, fs=FS):
    """HP/LP doppelt (24 dB/Okt), Glocken einfach – wie in der GUI dargestellt."""
    rows = []
    for b in bands:
        row = biquad(b["type"], b["f"], b["q"], b.get("g", 0.0), fs)
        rows += [row, row] if b["type"] in ("hp", "lp") else [row]
    return np.array(rows, dtype=np.float64)


def _db(x):
    return 20.0 * math.log10(max(float(x), 1e-9))


def _coef(n, ms, fs):
    return 1.0 - math.exp(-n / max(fs * ms / 1000.0, 1e-6))


class Chain:
    def __init__(self, state=None, fs=FS):
        self.fs = fs
        self.state = sanitize_state(state or DEFAULT_STATE)
        self._dirty = True
        self.st = None
        self.eq = None
        self.eq_zi = None
        self.ds = None
        self.ds_zi = np.zeros((1, 2))
        self.g_gate = 1.0
        self.gr_comp = 0.0
        self.gr_ds = 0.0
        self.g_lim = 1.0
        self.need_prev = 1.0
        self.delay = None
        self.t = 0
        self.last_above = -10**12
        self.ceil = 10 ** (CEIL_DB / 20)
        self.xruns = 0
        self._ring_n = FFT_N * 2
        self.ring_pre = np.zeros(self._ring_n)
        self.ring_post = np.zeros(self._ring_n)
        self.ring_pos = 0
        self._reset_meters()
        self._win = np.hanning(FFT_N)
        self._win_norm = 2.0 / self._win.sum()
        self._fft_f = np.fft.rfftfreq(FFT_N, 1.0 / fs)
        self._spec_f = (np.arange(SPEC_BINS) + 0.5) * SPEC_FMAX / SPEC_BINS

    # -- Parameter ---------------------------------------------------------
    def set_state(self, state):
        self.state = sanitize_state(state)
        self._dirty = True

    def _prepare(self):
        self._dirty = False
        st = copy.deepcopy(self.state)
        sos = eq_sos(st["eq"]["bands"], self.fs)
        if self.eq_zi is None or self.eq_zi.shape[0] != sos.shape[0]:
            self.eq_zi = np.zeros((sos.shape[0], 2))
        self.eq = sos
        self.ds = np.array([biquad("bp", st["deess"]["freq"], 1.4, fs=self.fs)])
        self.st = st

    # -- Verarbeitung --------------------------------------------------------
    def process(self, x):
        x = np.asarray(x, dtype=np.float64)
        n = len(x)
        if self._dirty or self.st is None:
            self._prepare()
        st, fs = self.st, self.fs
        dry = x
        in_pk = float(np.max(np.abs(x))) if n else 0.0
        self._ring_write(self.ring_pre, x)

        # 1) Noise Gate (Detektor auf dem Eingang)
        G = st["gate"]
        lvl = _db(in_pk)
        if lvl > G["thr"]:
            self.last_above = self.t + n
        open_ = (self.t + n - self.last_above) < G["hold"] * fs / 1000.0
        target = 1.0 if (open_ or not G["on"]) else 10 ** (-G["range"] / 20)
        tc = G["attack"] if target > self.g_gate else G["release"]
        g_new = self.g_gate + (target - self.g_gate) * _coef(n, tc, fs)
        y = x * np.linspace(self.g_gate, g_new, n)
        self.g_gate = g_new

        # 2) EQ
        if st["eq"]["on"]:
            y, self.eq_zi = sosfilt(self.eq, y, zi=self.eq_zi)

        # 3) Kompressor (RMS-Detektor, 6 dB Soft-Knee)
        C = st["comp"]
        rms = float(np.sqrt(np.mean(y * y))) if n else 0.0
        over = _db(rms) + 3.0 - C["thr"]
        k = 6.0
        slope = 1.0 - 1.0 / C["ratio"]
        if not C["on"] or over <= -k / 2:
            gr_t = 0.0
        elif over < k / 2:
            gr_t = slope * (over + k / 2) ** 2 / (2 * k)
        else:
            gr_t = slope * over
        tc = C["attack"] if gr_t > self.gr_comp else C["release"]
        gr_new = self.gr_comp + (gr_t - self.gr_comp) * _coef(n, tc, fs)
        mk = C["makeup"] if C["on"] else 0.0
        y = y * 10 ** ((mk - np.linspace(self.gr_comp, gr_new, n)) / 20)
        self.gr_comp = gr_new

        # 4) De-Esser (Split-Band: Bandpass-Anteil wird abgesenkt)
        D = st["deess"]
        band, self.ds_zi = sosfilt(self.ds, y, zi=self.ds_zi)
        brms = float(np.sqrt(np.mean(band * band))) if n else 0.0
        dov = _db(brms) + 3.0 - D["thr"]
        red_t = min(D["range"], max(0.0, dov * 0.6)) if D["on"] else 0.0
        tc = 1.0 if red_t > self.gr_ds else 60.0
        red_new = self.gr_ds + (red_t - self.gr_ds) * _coef(n, tc, fs)
        gds = 10 ** (-np.linspace(self.gr_ds, red_new, n) / 20)
        y = y + (gds - 1.0) * band
        self.gr_ds = red_new

        # Bypass: trockenes Signal, aber gleiche Laufzeit durch den Limiter-Puffer
        byp = st["bypass"]
        cur = dry if byp else y

        # 5) Limiter mit 1 Block Lookahead
        if self.delay is None or len(self.delay) != n:
            self.delay = np.zeros(n)
        pk = float(np.max(np.abs(cur))) if n else 0.0
        need = 1.0 if (byp or pk <= self.ceil) else self.ceil / pk
        rel = self.g_lim + (1.0 - self.g_lim) * _coef(n, 50.0, fs)
        g_t = min(need, self.need_prev, rel)
        ramp = np.linspace(self.g_lim, g_t, n)
        out = self.delay * ramp
        lim_db = -_db(min(self.g_lim, g_t))
        self.g_lim, self.need_prev = g_t, need
        self.delay = cur.copy()
        np.clip(out, -self.ceil, self.ceil, out=out)

        self.t += n
        self._ring_write(self.ring_post, out)
        m = self._m
        m["in"] = max(m["in"], in_pk)
        m["out"] = max(m["out"], float(np.max(np.abs(out))) if n else 0.0)
        if not byp:
            m["gate"] = max(m["gate"], -_db(self.g_gate))
            m["comp"] = max(m["comp"], self.gr_comp)
            m["deess"] = max(m["deess"], self.gr_ds)
            m["limit"] = max(m["limit"], lim_db)
        return out.astype(np.float32)

    # -- Meter & Spektrum ----------------------------------------------------
    def _reset_meters(self):
        self._m = {"in": 0.0, "out": 0.0, "gate": 0.0, "comp": 0.0, "deess": 0.0, "limit": 0.0}

    def read_meters(self):
        m = self._m
        self._reset_meters()
        return {
            "type": "meters",
            "in": round(_db(m["in"]), 1), "out": round(_db(m["out"]), 1),
            "gate": round(m["gate"], 1), "comp": round(m["comp"], 1), "deess": round(m["deess"], 1),
            "limit": m["limit"] > 0.1, "xruns": self.xruns,
        }

    def _ring_write(self, ring, x):
        """Schreibt ab ring_pos. Die Position rückt erst nach dem Post-Puffer vor,
        damit Pre und Post dieselbe Stelle belegen."""
        x = x[-self._ring_n:]
        n = len(x)
        idx = (self.ring_pos + np.arange(n)) % self._ring_n
        ring[idx] = x
        if ring is self.ring_post:
            self.ring_pos = (self.ring_pos + n) % self._ring_n

    def _last(self, ring):
        idx = (self.ring_pos - FFT_N + np.arange(FFT_N)) % self._ring_n
        return ring[idx]

    def _spec(self, sig):
        mag = np.abs(np.fft.rfft(sig * self._win)) * self._win_norm
        dbv = 20 * np.log10(np.maximum(mag, 1e-7))
        return np.round(np.interp(self._spec_f, self._fft_f, dbv), 1)

    def spectrum(self):
        return {"type": "spectrum",
                "pre": self._spec(self._last(self.ring_pre)).tolist(),
                "post": self._spec(self._last(self.ring_post)).tolist()}
