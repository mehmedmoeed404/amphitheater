"""
Generates simple placeholder sound effects into assets/sounds/ so the game has
audio feedback straight away. Replace any of them with real files
(swing / hit / block / ko / win, .wav .ogg or .mp3) - same filename, no code change.

    python tools/make_placeholder_sounds.py
"""
import math
import os
import random
import struct
import wave

RATE = 22050
OUT = os.path.join("assets", "sounds")


def save(name, samples):
    os.makedirs(OUT, exist_ok=True)
    with wave.open(os.path.join(OUT, name + ".wav"), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(
            struct.pack("<h", int(max(-1, min(1, s)) * 32000)) for s in samples
        ))


def env(i, n, power=2):
    return (1 - i / n) ** power


def swing():                     # filtered noise "whoosh"
    n, last, out = int(RATE * 0.16), 0.0, []
    for i in range(n):
        last += 0.35 * (random.uniform(-1, 1) - last)
        out.append(last * math.sin(math.pi * i / n) * 0.7)
    return out


def hit():                       # low thump + noise crack
    n, out = int(RATE * 0.16), []
    for i in range(n):
        thump = math.sin(2 * math.pi * (140 - 90 * i / n) * i / RATE)
        out.append((thump * 0.8 + random.uniform(-1, 1) * 0.4) * env(i, n, 3))
    return out


def block():                     # metallic clang
    n, out = int(RATE * 0.25), []
    for i in range(n):
        t = i / RATE
        tone = sum(math.sin(2 * math.pi * f * t) for f in (620, 930, 1480, 2210)) / 4
        out.append(tone * env(i, n, 3) * 0.7)
    return out


def ko():                        # falling tone + thud
    n, out = int(RATE * 0.55), []
    for i in range(n):
        f = 320 - 230 * i / n
        out.append(math.sin(2 * math.pi * f * i / RATE) * env(i, n, 1.5) * 0.7)
    return out


def win():                       # little rising arpeggio
    out = []
    for f in (392, 494, 587, 784):
        n = int(RATE * 0.13)
        out += [math.sin(2 * math.pi * f * i / RATE) * env(i, n, 1.5) * 0.6
                for i in range(n)]
    return out


if __name__ == "__main__":
    random.seed(1)
    for name, fn in (("swing", swing), ("hit", hit), ("block", block),
                     ("ko", ko), ("win", win)):
        save(name, fn())
        print("wrote", name + ".wav")
