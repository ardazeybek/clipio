"""Synthesizes the brag soundtrack: warm 120 BPM loop (C–Am–F–G) with click/chime effects on the beat grid."""
import wave
from pathlib import Path

import numpy as np

SR, BPM, LEN = 44100, 120, 21.0
BEAT = 60 / BPM
N = int(SR * LEN)
OUT = Path(__file__).resolve().parent / "comp" / "assets" / "music.wav"
rng = np.random.default_rng(7)


# Frequency of a MIDI note
def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


# Add a sound into the mix at time t (seconds)
def put(mix, t, snd, gain=1.0):
    i = int(t * SR)
    j = min(N, i + len(snd))
    if i < N:
        mix[i:j] += snd[: j - i] * gain


# Soft electric-piano tone with a decaying envelope
def keys(m, dur, bright=0.35):
    t = np.arange(int(dur * SR)) / SR
    f = hz(m)
    s = np.sin(2 * np.pi * f * t) + bright * np.sin(4 * np.pi * f * t) * np.exp(-t * 6) + 0.08 * np.sin(6 * np.pi * f * t)
    env = np.minimum(t / 0.01, 1) * np.exp(-t * 2.2)
    return s * env


# Round marimba-like pluck for the melody
def pluck(m, dur=0.6):
    t = np.arange(int(dur * SR)) / SR
    f = hz(m)
    s = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t * 30)
    return s * np.minimum(t / 0.003, 1) * np.exp(-t * 7)


# Warm sub bass note
def bass(m, dur):
    t = np.arange(int(dur * SR)) / SR
    s = np.sin(2 * np.pi * hz(m) * t) + 0.25 * np.sin(4 * np.pi * hz(m) * t)
    return s * np.minimum(t / 0.01, 1) * np.minimum(1, (dur - t) / 0.05) * np.exp(-t * 0.8)


# Soft kick drum
def kick():
    t = np.arange(int(0.35 * SR)) / SR
    f = 50 + 70 * np.exp(-t * 35)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)


# Filtered noise burst (snap or shaker)
def noise(dur, decay, smooth):
    n = rng.standard_normal(int(dur * SR))
    n = n - np.convolve(n, np.ones(smooth) / smooth, mode="same")   # high-pass
    t = np.arange(len(n)) / SR
    return n * np.exp(-t * decay)


# Paper-tap click for cursor presses (pitched to C)
def click():
    t = np.arange(int(0.12 * SR)) / SR
    return (np.sin(2 * np.pi * hz(84) * t) * 0.5 + noise(0.12, 60, 4) * 0.4) * np.exp(-t * 45)


# Rising C major chime for "done" moments
def chime(mix, t0):
    for k, m in enumerate((72, 76, 79, 84)):
        put(mix, t0 + k * BEAT / 4, pluck(m, 1.2), 0.22)


# Build the full mix and write it as 16-bit stereo WAV
def main():
    music = np.zeros(N)
    fx = np.zeros(N)
    chords = [(48, (60, 64, 67, 71)), (45, (57, 60, 64, 67)), (41, (57, 60, 65, 69)), (43, (59, 62, 67, 71))]
    melody = [76, None, 74, 72, None, 67, 69, None, 72, None, 69, 67, None, 64, 67, None]
    bars = int(LEN / (4 * BEAT)) + 1
    for b in range(bars):
        root, notes = chords[b % 4]
        t0 = b * 4 * BEAT
        put(music, t0, bass(root, 4 * BEAT - 0.02), 0.32)
        for beat in range(4):
            t = t0 + beat * BEAT
            if beat in (0, 2):
                put(music, t, kick(), 0.55 if b > 0 else 0.0)
            else:
                put(music, t, noise(0.18, 28, 3), 0.10 if b > 0 else 0.0)
            for n in notes:
                put(music, t + (0 if beat % 2 == 0 else BEAT / 2), keys(n, 1.2), 0.045)
            for h in range(2):
                put(music, t + h * BEAT / 2, noise(0.05, 90, 2), 0.035)
        if b >= 1:
            for k, m in enumerate(melody[(b % 2) * 8:(b % 2) * 8 + 8]):
                if m:
                    put(music, t0 + k * BEAT / 2, pluck(m), 0.09)
    # effects on the grid: download click, install click, done, keycaps, outro
    for t in (4.5, 8.0, 13.0):
        put(fx, t, click(), 0.5)
    for t in (10.5, 17.0):
        chime(fx, t)
    mix = music + fx * 0.8
    tt = np.arange(N) / SR
    mix *= np.minimum(1, (LEN - tt) / 1.5)          # fade out
    mix /= np.max(np.abs(mix)) / 0.8
    left = mix + np.roll(mix, 220) * 0.08            # a little width
    right = mix + np.roll(mix, 330) * 0.08
    data = (np.stack([left, right], 1) * 32000).astype(np.int16)
    with wave.open(str(OUT), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


if __name__ == "__main__":
    main()
