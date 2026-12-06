"""Offline-Tests der DSP-Kette.  Aufruf:  python3 -m tests.test_dsp  (im Ordner backend)"""
import math
import time

import numpy as np

from voiceproc.dsp import FS, Chain, DEFAULT_STATE, apply_set, sanitize_state, eq_sos
from voiceproc.simsource import SpeechSim
from scipy.signal import sosfreqz

N = 256


def run(chain, sig):
    return np.concatenate([chain.process(sig[i:i + N]) for i in range(0, len(sig) - N + 1, N)])


def db(x):
    return 20 * math.log10(max(x, 1e-9))


def test_limiter_ceiling():
    c = Chain()
    c.state["comp"]["on"] = False
    c.state["gate"]["on"] = False
    c._dirty = True
    t = np.arange(FS) / FS
    loud = 0.99 * np.sin(2 * math.pi * 1000 * t) * (1 + 0.5 * np.sin(2 * math.pi * 3 * t))
    y = run(c, loud)
    assert np.max(np.abs(y)) <= 10 ** (-1 / 20) + 1e-6, np.max(np.abs(y))
    assert np.isfinite(y).all()


def test_gate_closes_on_silence():
    c = Chain()
    noise = 10 ** (-70 / 20) * np.random.default_rng(0).standard_normal(FS)
    run(c, noise)
    m = c.read_meters()
    assert m["gate"] > 15, m


def test_compressor_reduces_loud():
    c = Chain()
    t = np.arange(FS) / FS
    y = run(c, 0.3 * np.sin(2 * math.pi * 1000 * t))
    m = c.read_meters()
    assert m["comp"] > 3, m


def test_eq_matches_design():
    c = Chain()
    c.state["gate"]["on"] = c.state["comp"]["on"] = c.state["deess"]["on"] = False
    c._dirty = True
    f = 2000.0
    t = np.arange(FS) / FS
    y = run(c, 0.01 * np.sin(2 * math.pi * f * t))
    got = db(np.max(np.abs(y[FS // 2:]))) - db(0.01)
    _, h = sosfreqz(eq_sos(DEFAULT_STATE["eq"]["bands"]), worN=[f], fs=FS)
    want = db(abs(h[0]))
    assert abs(got - want) < 0.3, (got, want)


def test_bypass_is_transparent():
    c = Chain()
    c.state["bypass"] = True
    c._dirty = True
    x = 0.1 * np.random.default_rng(1).standard_normal(FS // 2)
    y = run(c, x)
    # gleiche Laufzeit: genau ein Block Verzögerung
    assert np.allclose(y[N:], x[:len(y) - N].astype(np.float32), atol=1e-6)


def test_apply_set_and_sanitize():
    s = sanitize_state({"comp": {"thr": -999}, "eq": {"bands": [{"f": 5}] * 5}})
    assert s["comp"]["thr"] == -50 and s["eq"]["bands"][0]["f"] == 20
    assert apply_set(s, "eq.bands.3.g", 99) == 15
    assert apply_set(s, "bypass", 1) is True
    try:
        apply_set(s, "__class__", 1)
        raise AssertionError("hätte abgelehnt werden müssen")
    except ValueError:
        pass


def test_speech_and_speed():
    c, sim = Chain(), SpeechSim()
    blocks = int(10 * FS / N)
    t0 = time.perf_counter()
    peak = 0.0
    for _ in range(blocks):
        x = sim.block(N)
        peak = max(peak, float(np.max(np.abs(x))))
        y = c.process(x)
    dt = time.perf_counter() - t0
    spec = c.spectrum()
    assert len(spec["pre"]) == 256 and np.isfinite(spec["post"]).all()
    rt = dt / 10.0
    print(f"  Sim-Eingang Spitze {db(peak):.1f} dBFS, Rechenzeit {rt*100:.2f} % Echtzeit "
          f"({dt/blocks*1e6:.0f} µs pro Block à {N})")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK ", name)
