"""Synthetic voice source for testing without a microphone and sound card."""
import math

import numpy as np
from scipy.signal import sosfilt

from .dsp import FS, biquad


class SpeechSim:
    def __init__(self, fs=FS, seed=1):
        self.fs = fs
        self.rng = np.random.default_rng(seed)
        self.t = 0.0
        self.phase = 0.0
        self.talk = True
        self.next_switch = 3.0
        self.sib = 0.0
        self.formants = [(600, 5.0, 1.0), (1500, 7.0, 0.45), (2500, 8.0, 0.22)]
        self.f_sos = [np.array([biquad("bp", f, q, fs=fs)]) for f, q, _ in self.formants]
        self.f_zi = [np.zeros((1, 2)) for _ in self.formants]
        self.s_sos = np.array([biquad("hp", 3200, 0.7, fs=fs), biquad("hp", 3200, 0.7, fs=fs)])
        self.s_zi = np.zeros((2, 2))

    def block(self, n):
        fs, t0 = self.fs, self.t
        tt = t0 + np.arange(n) / fs
        if t0 > self.next_switch:
            self.talk = not self.talk
            self.next_switch = t0 + (2 + self.rng.random() * 3.5 if self.talk else 0.7 + self.rng.random() * 1.6)
        syl = np.maximum(0, np.sin(2 * math.pi * 4.2 * tt + 1.8 * np.sin(1.3 * tt)))
        env = (syl ** 0.6) * (0.78 + 0.22 * np.sin(0.7 * tt)) if self.talk else np.zeros(n)

        f0 = 112 + 12 * math.sin(0.9 * t0)
        ph = self.phase + np.cumsum(np.full(n, f0 / fs))
        self.phase = float(ph[-1] % 1.0)
        buzz = 2 * (ph % 1.0) - 1
        voice = np.zeros(n)
        for i, (_, _, gain) in enumerate(self.formants):
            v, self.f_zi[i] = sosfilt(self.f_sos[i], buzz, zi=self.f_zi[i])
            voice += gain * v
        voice *= env * 0.45

        if self.talk and self.rng.random() < n / fs * 0.9:
            self.sib = 1.0
        sib_env = np.maximum(0, self.sib - np.arange(n) / fs * 5)
        self.sib = float(sib_env[-1]) if n else self.sib
        s, self.s_zi = sosfilt(self.s_sos, self.rng.standard_normal(n), zi=self.s_zi)
        noise = 10 ** (-66 / 20) * self.rng.standard_normal(n)
        hum = 10 ** (-62 / 20) * np.sin(2 * math.pi * 50 * tt)
        self.t = t0 + n / fs
        return (voice + 0.12 * sib_env * s + noise + hum).astype(np.float32)
