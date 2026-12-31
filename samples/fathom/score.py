"""FATHOM / 'In the bell' – a four-voice, sample-synthesized PAL MOD.

No audio input or sound font. The same M.K. bytes go on disk and to the player.
Note numbers are semitone offsets from ProTracker C-2, not MIDI note numbers.
"""

from dataclasses import dataclass
import math
import struct
import numpy as np

import medusa

TICKS = 5
ORDERS = 16
FRAMES = ORDERS * 64 * TICKS
PERIOD = (856, 808, 762, 720, 678, 640, 604, 570, 538, 508, 480, 453,
          428, 404, 381, 360, 339, 320, 302, 285, 269, 254, 240, 226,
          214, 202, 190, 180, 170, 160, 151, 143, 135, 127, 120, 113)
SR = 3546895 / PERIOD[12]
C = 440 * 2 ** (-9 / 12)
TAU = math.tau
sin, exp = np.sin, np.exp


@dataclass(frozen=True)
class Instrument:
    name: str
    volume: int
    pcm: bytes


def synth():
    kit = []
    rng = np.random.default_rng(114905)
    def time(n):
        return np.arange(n) / SR

    def reverb(a, wet=0.25, decay=0.14):
        # A deterministic tap cloud, with reflections on both sides of the beat.
        out = a.copy()
        for d in rng.integers(125, min(len(a), 4000), 64):
            out[d:] += (rng.choice([-1, 1]) * wet * .26 *
                        exp(-d / (decay * SR))) * a[:-d]
        return out

    def emit(name, volume, sig, model=None):
        sig = sig - np.mean(sig)
        sig[:6] *= np.linspace(0, 1, 6)
        sig[-120:] *= np.linspace(1, 0, 120)
        sig = sig * (121.0 / np.max(abs(sig)))
        if model is not None:
            pcm = medusa.embed(sig, model)
        else:
            pcm = np.rint(sig).astype(np.int8).tobytes()
        assert len(pcm) % 2 == 0 and len(name) <= 22 and 0 < volume <= 64
        kit.append(Instrument(name, volume, pcm))
        return len(kit)

    def pad(name, chord, size, bright=1, model=None):
        t = time(size)
        tone = 0
        for j, note in enumerate(chord):
            phase = TAU * C * .5 * 2**(note/12) * t
            a = phase + .07 * sin(t * 18 + j)
            body = (.76 * sin(a + j) + .46 * sin(a * .996 - j) +
                    .35 * sin(1.006 * a + 4) + .13 * sin(2.004 * a + 1))
            bell = sin(2 * a + 1.3 * sin(3 * a) * exp(-8*t))
            tone += (body + bright * .6 * bell * exp(-6*t)) / (1 + j * .21)
        tone *= (1 - exp(-t * 54)) * exp(-t * 1.8)
        return emit(name, 43, reverb(tone, .32, .31), model)

    pad("01 MEDUSA / 1024 XYZQ", (0, 7, 10, 14, 15), medusa.SAMPLE_BYTES,
        model=medusa.vertices())
    pad("02 MANTA / 1024 XYZQ", (0, 7, 11, 14, 16), medusa.SAMPLE_BYTES,
        model=medusa.manta())
    pad("03 tidal sixth", (0, 7, 9, 14, 16), 11200)
    pad("04 open fifth", (0, 7, 12, 14, 19), 10080)
    pad("05 midnight", (0, 7, 10, 15, 17), 9984, .6)

    t = time(6160)
    a = TAU * C * .25 * (t + .0009 * (1 - exp(-95*t)))
    b = (sin(a + 1.25 * exp(-16*t) * sin(2*a)) + .25 * sin(2*a) +
         .17 * sin(3.01*a) + .09 * sin(4*a))
    emit("06 keel", 57, np.tanh(b * 1.3) * exp(-2.7*t) * (1 - exp(-390*t)))
    t = time(4608)
    a = TAU * C * .25 * t
    growl = sin(a) + sum((sin(k*a + .22*sin(20*t)*k) + sin(k*a*1.012)) *
                         exp(-k*t*2.7) * .87 / k for k in range(2, 13))
    emit("07 submerged wire", 53, np.tanh(growl * 1.7) * exp(-3.5*t))

    t = time(8752)
    a = TAU * C * t + .052 * sin(t*33)
    mallet = sin(a + 1.9 * sin(3.002 * a) * exp(-17*t)) + .37 * sin(a * 2.01)
    emit("08 droplet", 44, reverb(mallet*exp(-5*t), .54, .34))
    t = time(7728)
    a = TAU * C * t + .16*sin(32*t) * (1 - exp(-4*t))
    edge = sum((sin(a*k) + sin(a*k*1.008 + .75) + sin(a*k*.993)) *
               exp(-t*k*2.3)/k for k in range(1, 10))
    emit("09 arc lamp", 47, reverb(np.tanh(edge*.84)*(1-exp(-180*t)), .34, .28))
    t = time(5592)
    a = TAU * C * t
    emit("10 dew", 37, reverb((sin(a + 2.7*exp(-20*t)*sin(a*1.99)) +
                              .23*sin(3*a))*exp(-12*t), .65, .19))

    def noise(t):
        return rng.standard_normal(len(t))

    def metal(t, length):
        n = np.diff(noise(t), prepend=0)
        return (.21*n + .1*sin(18734*t) * sin(8348*t)) * exp(-t/length)

    def boom(t):
        return (np.tanh(1.8*sin(TAU*(49*t + 1.84*(1-exp(-63*t)) +
                                       .33*(1-exp(-420*t)))))*exp(-12*t)
                + .25*noise(t)*exp(-310*t))

    t = time(2608)
    emit("11 hull", 63, boom(t))
    emit("12 hull + splash", 62, boom(t) + .83*metal(t, .054))
    t = time(3000)
    n = noise(t)
    snare = (.58*n + .56*sin(TAU*(181*t + .72*(1-exp(-110*t)))))*exp(-21*t)
    snare += metal(t, .073) + .23*n*exp(-110*abs(t-.011))
    emit("13 diving board", 61, reverb(np.tanh(1.7*snare), .3, .17))
    emit("14 breakers", 58, reverb(np.tanh(snare + .64*metal(t, .11)), .44))
    t = time(884)
    emit("15 sand", 40, np.tanh(1.8*metal(t, .022)))
    t = time(2136)
    emit("16 spray", 44, np.tanh(1.9*metal(t, .085)))
    t = time(1840)
    emit("17 knock", 47, reverb((sin(TAU*(430*t+.28*(1-exp(-330*t)))) +
                                    .28*noise(t))*exp(-61*t), .55))
    t = time(7272)
    surge = noise(t)*.22 + sin(9311*t)*sin(11283*t)*.12 + metal(t, .14)
    emit("18 whitewater", 43, reverb(np.tanh(surge*2)*exp(-4*t), .22))
    emit("19 breath in", 37, surge[::-1]*exp(4*(t-t[-1])))
    t = time(8264)
    a = TAU * (600*t - 214*t*t + .15*sin(18*t))
    emit("20 distant call", 34, reverb(sin(a) * np.sin(math.pi*t)**3, .38))
    return kit


def arrange():
    """Compose with one trigger per cell. Instrument changes are always explicit."""
    song = np.zeros((ORDERS, 64, 4, 4), np.uint8)

    def hit(i, r, ch, ins, note=0, vol=None, fx=0, value=0):
        assert 0 <= i < ORDERS and 0 <= r < 64 and -12 <= note <= 23
        if vol is not None:
            assert 0 <= vol <= 64
            fx, value = 12, vol
        period = PERIOD[12+note] if ins else 0
        song[i, r, ch] = (ins & 0xf0 | period >> 8, period & 255,
                          (ins & 15) << 4 | fx, value)

    # Eight bars. Shapes are voiced in the samples so the other three voices
    # are available for independent bass, melody and an evolving break.
    harmony = [(1, 2), (2, -2), (5, -5), (3, 0),
               (1, 2), (2, 5), (2, -2), (4, 0)]
    bridge = [(5, -5), (2, -2), (1, 2), (3, 0),
              (2, -2), (1, -3), (5, -5), (4, -3)]
    # Each phrase has its own contour and rests. Echoes can hand off across
    # the stereo pair. The final pair of phrases resolves into the low D.
    themes = [
        [(3, 9), (9, 16), (14, 17), (22, 14), (29, 9)],
        [(0, 7), (6, 9), (11, 14), (18, 12), (21, 9), (28, 4)],
        [(0, 2), (3, 9), (6, 16), (10, 17), (12, 16), (15, 9),
         (19, 14), (22, 17), (25, 21), (29, 16)],
        [(0, 19), (4, 17), (7, 14), (10, 10), (14, 9), (17, 12),
         (20, 16), (26, 19), (30, 12)],
        [(0, 14), (3, 17), (8, 21), (13, 16), (16, 17), (19, 14),
         (24, 9), (27, 10), (30, 12)],
        [(1, 14), (4, 10), (7, 7), (12, 9), (17, 4), (20, 12),
         (23, 9), (26, 7), (30, 4)],
        [(0, 5), (6, 9), (12, 7), (19, 4), (24, 9), (29, 16)],
        [(0, 14), (5, 9), (9, 5), (14, 4), (18, 2), (27, -3)]
    ]
    drumline = [
        "K.h.s.g.k.H.s.hh", "K.h.s.kh.hK.s.gH", "K.hhS.gk..HhS.gh", "K.hkS..h.kH.SgsH",
        "K..hS.gh..kH.gsh", "K.H.S..kkhH.Sghh", "K.hhS.gH.hK.S.gK", "K.h.S.kkgHs.Ssss",
    ]
    for i in range(ORDERS):
        for bar in range(4):
            row = 16 * bar
            j = (i % 2)*4 + bar
            pad, root = (bridge if i in (6, 7, 10, 11) else harmony)[j]
            if i == 15:
                pad, root = [(2, -2), (4, 0), (1, 2), (1, 2)][bar]
            if i == 6 and bar < 2:
                pad, root = (1, 2)
            if i == 0 and bar == 0:
                hit(0, 0, 3, 1, 2, fx=15, value=TICKS)
            elif not (i == 15 and bar == 3):
                hit(i, row, 3, pad, root, (45 if i in (0, 1, 6, 14, 15) else 38))
            if i in (3, 4, 5, 8, 9, 10, 11, 12, 13):
                hit(i, row+10, 3, pad, root+12, 25 if bar % 2 else 32)
                if bar % 2:
                    hit(i, row+13, 3, pad, root+12, 15)
            if i in (0, 6) and bar < 2:
                if bar == 0:
                    hit(i, row+1, 1, 20, -5 if i == 0 else 2, 22)
            elif i in (0, 1, 6, 7, 14, 15):
                if not (i == 15 and bar == 3):
                    hit(i, row, 1, 6, root, 44)
                    if i not in (0, 15):
                        hit(i, row+10, 1, 6, root+7, 27)
            else:
                notes = [(0, 0), (6, 0), (10, 12), (13, 7)]
                if j % 2:
                    notes = [(0, 0), (3, 7), (7, 0), (9, 0), (12, 12)]
                if i in (10, 11):
                    notes = [(0, 0), (3, 0), (6, 12), (8, 7), (11, 0), (14, 12)]
                for k, n in notes:
                    hit(i, row+k, 1, 7 if (i >= 4 and n == 12) or i == 11 else 6,
                        root + n, 56 if n == 0 else 43)
            if i in (0, 6, 15):
                continue
            if i in (1, 14, 7):
                beat = ("K...h...s..h..g." if bar & 1 else "K..h..h.S...h..h")
            else:
                beat = drumline[(j + (i in (4, 5))*2 + (i in (10, 11))*4) % 8]
            for k, kind in enumerate(beat):
                if kind == '.':
                    continue
                ins = dict(K=12, k=11, S=14, s=13, H=16, h=15, g=17)[kind]
                vol = dict(K=64, k=57, S=61, s=59, H=40, h=29, g=25)[kind]
                if kind == "s" and k not in (4, 8, 12):
                    vol = 31
                if kind == 'h' and k & 1:
                    vol -= 11
                hit(i, row+k, 0, ins, (k%3-1)*2 if kind in 'hg' else 0, vol)

        if i in (2, 4, 8, 10, 12, 14):
            hit(i, 0, 3, 18, 3, 44)
        if i in (1, 3, 5, 7, 9, 11, 13):
            hit(i, 56, 3, 19, 2, 36)
            for r in range(57, 64):
                hit(i, r, 3, 0, fx=1, value=1)
        if i in (3, 7, 11, 13):
            for k in range(8):
                hit(i, 56+k, 0, 13, (k//2)*3-2, 16+6*k)
        if i in (5, 9):
            for q in range(4):
                hit(i, 60+q, 1, 0, fx=2, value=7)
        if i in (0, 6):
            hit(i, 30, 0, 17, -7, 29)
            hit(i, 41, 0, 17, -5, 25)
            hit(i, 60, 0, 17, 4, 28)
        for half in range(2):
            motif = (0, 1, 2, 2, 4, 5, 6, 3, 2, 4, 5, 3, 4, 2, 0, 6)[i]
            if half:
                motif = (1, 0, 3, 5, 3, 7, 1, 2, 5, 3, 2, 5, 5, 7, 1, 7)[i]
            ins = 8 if i in (0, 1, 6, 7, 14, 15) else 10 if i in (2, 3, 10) else 9
            if i in (5, 11, 13) and half:
                ins = 8
            if i == 6 and half == 0:
                continue
            phrase = themes[motif]
            for idx, (offset, note) in enumerate(phrase):
                r = half*32 + offset
                if i == 15 and r >= 52:
                    continue
                if i == 0 and r < 8:
                    continue
                if i in (10, 11) and idx in (0, 4):
                    note -= 12
                if i in (2, 3, 7):
                    note -= 12
                vol = (40, 31, 43, 35, 39, 30)[idx%6] - (6 if i == 0 else 0)
                hit(i, r, 2, ins, note, vol)
                gap = phrase[idx+1][0]-offset if idx+1 < len(phrase) else 32-offset
                if gap >= 5:
                    hit(i, r+3, 2, ins, note, max(8, vol//3))
                if gap >= 4 and ins == 9:
                    hit(i, r+2, 2, 0, fx=1, value=1)
                if i in (0, 6, 15) and r + 3 < 63:
                    hit(i, r+3, 0, 10, note, 15)
        if i == 15:
            hit(i, 48, 2, 8, 2, 36)
            hit(i, 48, 3, 1, 2, 28)
            for r in range(54, 64):
                for ch in (0, 1, 2, 3):
                    hit(i, r, ch, 0, vol=2*(63-r))
    return song.tobytes()


def compose():
    kit = synth()
    mod = bytearray(b"FATHOM - In the bell")
    assert len(mod) == 20
    for i in range(31):
        s = kit[i] if i < len(kit) else Instrument("", 0, b"")
        mod += struct.pack(">22sHBBHH", s.name.encode(), len(s.pcm)//2, 0, s.volume, 0, 1)
    mod += bytes([ORDERS, 127]) + bytes(range(ORDERS)).ljust(128, b"\0") + b"M.K."
    assert len(mod) == 1084
    mod += arrange()
    for s in kit:
        mod += s.pcm
    return bytes(mod)
