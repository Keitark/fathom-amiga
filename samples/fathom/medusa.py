"""Model authoring. Each creature lives in the PCM of one instrument."""

import math
import numpy as np

COUNT = 1024
SAMPLE_BYTES = COUNT * 16


def vertices():
    """Four signed coordinates per light, the fourth bends the tentacles."""
    p = []
    tau = math.tau
    s, c = math.sin, math.cos

    # A translucent bell with eight scallops and radiating luminous ribs.
    def dome(t, a):
        r = 67 * s(t * 1.72) * (1 + 0.038 * c(a * 8))
        y = -65 + 46 * (1 - c(t * 1.62)) + 4.8 * c(a * 8) * t**4
        return r * c(a), y, r * s(a), -7 * t * t

    for j in range(16):
        for k in range(1, 16):
            p.append(dome(k / 16, j * tau / 16 + 0.13 * k / 16))
    for n, t in [(144, 1), (100, 0.89), (52, 0.39)]:
        for j in range(n):
            p.append(dome(t, j * tau / n))
    # The oral arms coil through the skirt. A travelling bend is orthogonal
    # to the normal model rotation and is projected in the fourth column.
    for j in range(8):
        a = tau * (j + 0.17) / 8
        for k in range(44):
            t = k / 43
            r = 53 - 24 * t + 6 * s(6.7 * t + a * 3)
            v = a + t * 0.47 + 0.15 * s(t * 13 + a)
            p.append((r * c(v) + 10 * s(9 * t) * t,
                      -22 + t * (84 + 9 * c(a * 3.0)), r * s(v),
                      t * (35 * s(7 * t + a * .8) + 12)))
    for j in range(4):
        for k in range(34):
            t = k / 33
            a = j * tau / 4 + 5.2 * t
            r = 13 + 5 * c(25 * t)
            p.append((r * c(a), -43 + t * 93, r * s(a), t * 27 * s(8 * t)))
    v = np.rint(p).astype(np.int16)
    assert v.shape == (COUNT, 4) and abs(v).max() < 80
    # Interleave ribs, rim and arms to distribute work across both half-passes.
    return v[(np.arange(COUNT) * 373 + 101) % COUNT].astype(np.int8)


def manta():
    """A second model in the same basis. Q is the wing flex, strongest at the tips."""
    p = []
    s,c = math.sin,math.cos

    def membrane(u,v):
        a=abs(u)
        fore=-23+16*s(a*2.6)-8*a**4
        aft=fore+(1-a)**.82*(50-18*s(a*math.pi))
        return (76*u, fore*(1-v)+aft*v, (1-a)*11*s(v*math.pi)-6*a**2,
                a*a*53 + 4*s(v*math.pi)*a)

    for side in [-1,1]:
        for j in range(110):
            p.append(membrane(side*j/110,0))
            p.append(membrane(side*(j+1)/110,1))
        for j in range(12):
            for v in range(1,15):
                p.append(membrane(side*(j+1)/13, v/15))
        # Cephalic fins and the arch over each eye.
        for i in range(44):
            t=i/43
            p.append((side*(10-5*s(3*t)+t*3),-18-21*s(t*math.pi),
                      5*c(2*t),-6*t))
        for i in range(24):
            a=i*math.tau/24
            p.append((side*(13+2.5*c(a)),-13+2*s(a),8,1))
        for i in range(20):
            p.append(membrane(side*(i/28),.46+.055*s(i*.69)))
    for j in range(72):
        t=j/71
        p.append((4*s(5.1*t)*t,25+50*t,3-5*t,-14*t))
    v=np.rint(p).astype(np.int16)
    assert v.shape==(COUNT,4) and abs(v).max()<80
    return v[(np.arange(COUNT)*601+111)%COUNT].astype(np.int8)


def embed(sound, model):
    """Nearest signed 8-bit code with two specified LSBs. No separate sidecar."""
    data = np.frombuffer(model.tobytes(), np.uint8)
    pairs = ((data[:, None] >> np.array([6, 4, 2, 0])) & 3).ravel()
    assert len(pairs) == len(sound) == SAMPLE_BYTES
    pcm = np.clip(np.rint((sound - pairs) / 4), -32, 31) * 4 + pairs
    return pcm.astype(np.int8).tobytes()


def extract(pcm):
    a = np.frombuffer(pcm, np.uint8).reshape(-1, 4) & 3
    return (a @ np.array([64, 16, 4, 1], np.uint8)).view(np.int8).reshape(-1, 4)
