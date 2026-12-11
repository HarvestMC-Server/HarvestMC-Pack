"""welcome_music.py <out.wav>: HarvestMC's opening music ("Welcome to the Valley"), an original countryside tune in G major.

Everything is synthesised here with numpy: fingerpicked and strummed guitar (Karplus-Strong), upright bass, a flute
for the main tune, a fiddle for the middle part, glockenspiel, a soft pad and light percussion, then reverb and a
gentle master compressor. 96 BPM, about 65 seconds:
  bars 1-4   intro: pad and glockenspiel rising while the camera takes off, guitar joins, a swell into bar 5
  bars 5-12  A: guitar picking, bass, shaker, the flute tune            (the opening flight ends in bar 8)
  bars 13-20 B: fiddle tune with strums, claps and tambourine, flute doubles the second half
  bars 21-24 outro: the flute tune once more, slowing down, then a last G chord that rings out
"""
import sys, wave
import numpy as np

SR = 44100
BPM = 96.0
BEAT = 60.0 / BPM
rng = np.random.default_rng(7)

# ------------------------------------------------------------------ time: beats -> seconds, slowing over the last 2 bars
RIT_FROM, RIT_TO = 88.0, 96.0


def T(b):
    if b <= RIT_FROM:
        return b * BEAT
    x = min(b, RIT_TO) - RIT_FROM
    L = RIT_TO - RIT_FROM
    t = RIT_FROM * BEAT + BEAT * (x + 0.55 * x ** 3 / (3 * L * L))
    if b > RIT_TO:
        t += (b - RIT_TO) * BEAT * 1.55
    return t


TOTAL = T(96) + 5.5
N = int(TOTAL * SR)


def midi(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def fft_filter(x, gain_fn):
    n = len(x)
    size = 1 << int(np.ceil(np.log2(n + 1)))
    f = np.fft.rfftfreq(size, 1.0 / SR)
    return np.fft.irfft(np.fft.rfft(x, size) * gain_fn(f), size)[:n]


def add(buf, start_s, sig):
    i = int(round(start_s * SR))
    if i >= len(buf):
        return
    if i < 0:
        sig = sig[-i:]
        i = 0
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i]


def env_ar(n, attack, release, total_hold=None):
    """Attack/release envelope over n samples (seconds), release at the end."""
    e = np.ones(n)
    a = max(1, int(attack * SR))
    r = max(1, int(release * SR))
    e[:a] = np.linspace(0, 1, a) ** 1.5
    if r < n:
        e[-r:] *= np.linspace(1, 0, r) ** 2
    return e


# ------------------------------------------------------------------ instruments
def pluck(freq, dur, t60=2.5, bright=0.42, pos=0.18, mute=0.08):
    """Karplus-Strong string, generated at a rate where the period is a whole number of samples, then resampled."""
    period = int(np.ceil(SR / freq))
    s = 0.5 - 0.25 * bright
    rate = (period + s) * freq  # the loop filter delays by s samples: count it so the string is in tune
    n = int((dur + mute) * rate)
    y = np.zeros(n + period)
    # The string's shape when it is let go: a triangle peaking at the pluck position (warm, strong fundamental),
    # plus a little noise for the pick.
    x = np.arange(period) / period
    shape = np.where(x < pos, x / pos, (1 - x) / (1 - pos))
    shape -= shape.mean()
    noise = np.convolve(rng.uniform(-1, 1, period), [0.25, 0.5, 0.25], "same")
    burst = shape / np.max(np.abs(shape)) * (1 - 0.5 * bright) + noise * (0.15 + 0.5 * bright)
    y[:period] = burst
    rho = 10 ** (-3.0 / (t60 * freq))
    for k in range(1, len(y) // period):
        prev = y[(k - 1) * period: k * period]
        shifted = np.empty_like(prev)
        shifted[0] = y[(k - 1) * period - 1] if k > 1 else 0.0
        shifted[1:] = prev[:-1]
        y[k * period:(k + 1) * period] = rho * ((1 - s) * prev + s * shifted)
    y = y[:n]
    t_src = np.arange(n) / rate
    out = np.interp(np.arange(int((dur + mute) * SR)) / SR, t_src, y)
    out *= env_ar(len(out), 0.001, mute)
    return out / (np.max(np.abs(out)) + 1e-9)


def additive(freqs_fn, amps, dur, vib_rate=0.0, vib_depth=0.0, vib_delay=0.25, attack=0.05, release=0.12,
             base=440.0):
    n = int((dur + release) * SR)
    t = np.arange(n) / SR
    vib = 1.0 + vib_depth * np.sin(2 * np.pi * vib_rate * t) * np.clip((t - vib_delay) / 0.3, 0, 1)
    phase = 2 * np.pi * np.cumsum(base * vib) / SR
    out = np.zeros(n)
    for k, a in amps:
        if base * k > SR / 2 - 500:
            continue
        out += a * np.sin(k * phase + rng.uniform(0, 6.28))
    return out * env_ar(n, attack, release), n


BREATH = fft_filter(rng.normal(0, 1, N + SR * 4), lambda f: np.exp(-((f - 2800) / 1400) ** 2))
BREATH /= np.max(np.abs(BREATH))


def flute(m, dur, vel=1.0):
    f = midi(m)
    sig, n = additive(None, [(1, 1.0), (2, 0.32), (3, 0.11), (4, 0.04), (5, 0.015)], dur, 5.2, 0.005, 0.22,
                      attack=0.06, release=0.14, base=f)
    i = rng.integers(0, SR * 3)
    breath = BREATH[i:i + n] * 0.045 * env_ar(n, 0.03, 0.14)
    breath[: int(0.06 * SR)] *= 2.2  # a little chiff at the start of each note
    return (sig * 0.8 + breath) * vel


def fiddle(m, dur, vel=1.0):
    f = midi(m)
    amps = []
    for k in range(1, 40):
        fk = f * k
        w = 1 + 1.6 * np.exp(-((fk - 950) / 320) ** 2) + 1.0 * np.exp(-((fk - 2700) / 700) ** 2)
        w /= 1 + (fk / 4200) ** 4
        amps.append((k, w / k))
    sig, n = additive(None, amps, dur, 5.6, 0.0065, 0.18, attack=0.09, release=0.16, base=f)
    sig /= np.max(np.abs(sig)) + 1e-9
    i = rng.integers(0, SR * 3)
    bow = BREATH[i:i + n] * 0.035 * env_ar(n, 0.02, 0.16)
    return (sig * 0.7 + bow) * vel


def bell(m, vel=1.0, ring=2.2):
    f = midi(m)
    n = int(ring * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for ratio, a, d in ((1.0, 1.0, 1.4), (2.756, 0.42, 0.55), (5.404, 0.2, 0.28), (8.933, 0.09, 0.14)):
        if f * ratio < SR / 2 - 500:
            out += a * np.sin(2 * np.pi * f * ratio * t) * np.exp(-t / (d * ring / 2.2))
    out *= env_ar(n, 0.002, 0.3)
    return out * vel


def pad_chord(notes, dur, vel=1.0):
    n = int((dur + 1.6) * SR)
    t = np.arange(n) / SR
    left = np.zeros(n)
    right = np.zeros(n)
    for m in notes:
        for detune, side in ((-0.004, 0), (0.004, 1), (0.0, 2)):
            f = midi(m) * (1 + detune)
            v = np.zeros(n)
            for k in range(1, 9):
                if f * k < 5000:
                    v += np.sin(2 * np.pi * f * k * t + rng.uniform(0, 6.28)) / k ** 1.7
            if side == 0:
                left += v
            elif side == 1:
                right += v
            else:
                left += 0.6 * v
                right += 0.6 * v
    e = env_ar(n, 1.1, 1.6)
    s = vel / (len(notes) * 2.5)
    return left * e * s, right * e * s


def bass_note(m, dur, vel=1.0):
    f = midi(m)
    sig = pluck(f, dur, t60=1.3, bright=0.15, pos=0.3, mute=0.07) * 0.75
    n = len(sig)
    t = np.arange(n) / SR
    sub = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.9) * env_ar(n, 0.006, 0.07)
    return (sig + 0.55 * sub) * vel


def kick(vel=1.0):
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    freq = 46 + 70 * np.exp(-t / 0.035)
    out = np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-t / 0.16)
    out[:200] += rng.uniform(-0.3, 0.3, 200) * np.linspace(1, 0, 200)
    return out * vel


HISS = fft_filter(rng.normal(0, 1, SR * 6), lambda f: np.clip((f - 4500) / 2500, 0, 1) / (1 + (f / 13000) ** 4))
HISS /= np.max(np.abs(HISS))
MIDNOISE = fft_filter(rng.normal(0, 1, SR * 6), lambda f: np.exp(-((f - 2200) / 1500) ** 2))
MIDNOISE /= np.max(np.abs(MIDNOISE))


def noise_hit(src, length, attack, decay, vel):
    n = int(length * SR)
    i = rng.integers(0, len(src) - n)
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(attack, 1e-4)) * np.exp(-t / decay)
    return src[i:i + n] * e * vel


def shaker(vel=1.0):
    return noise_hit(HISS, 0.12, 0.012, 0.035, vel)


def clap(vel=1.0):
    out = np.zeros(int(0.35 * SR))
    for k, d in enumerate((0.0, 0.011, 0.022)):
        hit = noise_hit(MIDNOISE, 0.3 if k == 2 else 0.02, 0.001, 0.09 if k == 2 else 0.006, 1.0)
        i = int(d * SR)
        out[i:i + len(hit)] += hit
    t = np.arange(len(out)) / SR
    out += 0.25 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.03)
    return out * vel


def tambourine(vel=1.0):
    n = int(0.25 * SR)
    t = np.arange(n) / SR
    jingle = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) for f in (5300, 6800, 7900, 9400)) / 4
    return (noise_hit(HISS, 0.25, 0.003, 0.06, 0.6) + 0.5 * jingle * np.exp(-t / 0.07)) * vel


def crash(vel=1.0, length=2.6):
    n = int(length * SR)
    i = rng.integers(0, len(HISS) - n) if len(HISS) > n else 0
    src = np.resize(HISS, n)
    t = np.arange(n) / SR
    return src * np.minimum(1, t / 0.004) * np.exp(-t / 0.9) * vel


def riser(length):
    n = int(length * SR)
    t = np.linspace(0, 1, n)
    low = np.resize(MIDNOISE, n)
    high = np.resize(HISS, n)
    return (low * (1 - t) * 0.7 + high * t * 0.6) * (t ** 2.2) * 0.8


# ------------------------------------------------------------------ the music
CHORDS = {  # guitar bass strings (two), treble strings (three), pad notes, bass root and fifth
    "G": ([43, 50], [59, 62, 67], [55, 59, 62, 67], (43, 38)),
    "D": ([50, 45], [57, 62, 66], [54, 57, 62, 66], (38, 45)),
    "Em": ([40, 47], [55, 59, 64], [52, 55, 59, 64], (40, 47)),
    "C": ([48, 43], [55, 60, 64], [52, 55, 60, 64], (36, 43)),
    "Am": ([45, 52], [57, 60, 64], [52, 57, 60, 64], (45, 40)),
}
# (bar index from 0, chord, length in beats); split bars list two chords
BARS = []
for bar, names in enumerate(
        [["G"], ["C"], ["Em"], ["D"],
         ["G"], ["D"], ["Em"], ["C"], ["G"], ["D"], ["C", "D"], ["G"],
         ["C"], ["G"], ["Am"], ["D"], ["C"], ["G"], ["Am", "D"], ["G"],
         ["G"], ["D"], ["C"], ["D"]]):
    step = 4.0 / len(names)
    for i, name in enumerate(names):
        BARS.append((bar * 4 + i * step, name, step))

FLUTE_A = [(74, 1), (79, 1), (83, 1.5), (81, .5), (79, 1), (78, 1), (81, 2),
           (76, 1), (79, 1), (83, 1), (81, .5), (79, .5), (76, 1.5), (74, .5), (72, 1), (76, 1),
           (74, 1), (79, 1), (83, 1.5), (86, .5), (84, 1), (83, .5), (81, .5), (78, 1), (81, 1),
           (79, 1), (76, 1), (78, 1), (81, 1), (79, 3), (None, 1)]
FIDDLE_B = [(84, 1.5), (83, .5), (81, 1), (79, 1), (83, 1), (86, 1), (83, 1), (79, 1),
            (81, 1.5), (83, .5), (84, 1), (88, 1), (86, 2), (78, 1), (81, 1),
            (88, 1), (86, .5), (84, .5), (79, 1), (84, 1), (83, 1), (81, .5), (83, .5), (86, 2),
            (84, 1), (81, 1), (83, .5), (81, .5), (78, 1), (79, 4)]
FLUTE_OUTRO = [(74, 1), (79, 1), (83, 2), (81, 1), (78, 1), (81, 2), (79, 1), (76, 1), (72, 2), (74, 2), (78, 2)]

stems = {k: np.zeros(N) for k in ("gtr", "strum", "bass", "lead", "bell", "kick", "shaker", "clap", "tamb", "fx")}
pad_l = np.zeros(N)
pad_r = np.zeros(N)


def hum(ms=7):
    return rng.normal(0, ms / 1000.0)


def dur_s(b, beats):
    return T(b + beats) - T(b)


# pad: intro bars and the outro, quietly under everything else
for b, name, length in BARS:
    if b < 16 or b >= 80:
        vel = 0.9 if b < 16 else 0.75
        l, r = pad_chord(CHORDS[name][2], dur_s(b, length), vel)
        add(pad_l, T(b), l)
        add(pad_r, T(b), r)
l, r = pad_chord(CHORDS["G"][2] + [43], 4.5, 0.9)
add(pad_l, T(96), l)
add(pad_r, T(96), r)
for b in (16, 48):
    l, r = pad_chord(CHORDS["G" if b == 16 else "C"][2], dur_s(b, 4), 0.35)
    add(pad_l, T(b), l)
    add(pad_r, T(b), r)

# glockenspiel: rising arpeggios in the intro, a sparkle on the first beat of each B bar, the last note
INTRO_ARP = {"G": [67, 71, 74, 79], "C": [67, 72, 76, 79], "Em": [67, 71, 76, 79], "D": [66, 69, 74, 78]}
for b, name, length in BARS[:4]:
    tones = INTRO_ARP[name]
    for i in range(8):
        beat = b + i * 0.5
        m = tones[i % 4] + (12 if i >= 4 and b >= 8 else 0)
        vel = 0.25 + 0.5 * (beat / 16.0)
        add(stems["bell"], T(beat) + hum(4), bell(m, vel))
for i, m in enumerate([74, 78, 81, 86]):  # flourish into bar 5
    add(stems["bell"], T(15 + i * 0.25), bell(m, 0.55 + 0.1 * i))
for b in range(48, 80, 4):
    add(stems["bell"], T(b), bell(CHORDS[[c for bb, c, _ in BARS if bb <= b][-1]][1][2] + 12, 0.35))
add(stems["bell"], T(96), bell(91, 0.8, ring=4.0))
add(stems["bell"], T(96) + 0.18, bell(86, 0.4, ring=3.5))

# picked guitar from bar 3 to the end; strums on 2 and 4 in B
PATTERN = [("B", 0, "T", 2), ("T", 0), ("B", 1), ("T", 1), ("B", 0), ("T", 2), ("B", 1), ("T", 0)]
for b, name, length in BARS:
    if b < 8:
        continue
    basses, trebles = CHORDS[name][0], CHORDS[name][1]
    level = 0.55 if b < 16 else (0.75 if b < 80 else 0.6)
    for i in range(int(length * 2)):
        beat = b + i * 0.5
        step = PATTERN[(int(beat * 2)) % 8]
        notes = []
        for j in range(0, len(step), 2):
            notes.append(basses[step[j + 1]] if step[j] == "B" else trebles[step[j + 1]])
        ring = min(1.6, dur_s(beat, 1.5))
        for m in notes:
            is_bass = m in basses
            vel = level * (0.8 if is_bass else 0.62) * rng.uniform(0.85, 1.05)
            add(stems["gtr"], T(beat) + hum(), pluck(midi(m), ring, t60=2.2 if is_bass else 2.8, bright=0.45) * vel)
    if 48 <= b < 80:
        for off in (1.0, 3.0):
            if off >= length:
                continue
            beat = b + off
            for k, m in enumerate(basses[:1] + trebles):
                add(stems["strum"], T(beat) + k * 0.011 + hum(3),
                    pluck(midi(m), 0.32, t60=1.0, bright=0.6, mute=0.05) * 0.42)
for k, m in enumerate([43, 50, 55, 59, 62, 67]):  # last chord, a slow strum
    add(stems["gtr"], T(96) + k * 0.035, pluck(midi(m), 4.6, t60=4.5, bright=0.5, mute=0.4) * 0.6)

# upright bass from bar 5: root and fifth, walking in B
for b, name, length in BARS:
    if b < 16:
        continue
    root, fifth = CHORDS[name][3]
    nxt = [c for bb, c, _ in BARS if bb >= b + length]
    nroot = CHORDS[nxt[0]][3][0] if nxt else 43
    hits = [(0, root, 0.9), (2, fifth, 0.75)] if length == 4 else [(0, root, 0.9)]
    if 48 <= b < 80 and length == 4:
        hits.append((3, nroot + (2 if nroot < root else -2) if abs(nroot - root) > 2 else fifth, 0.6))
    for off, m, v in hits:
        beat = b + off
        if b >= 80:
            v *= 0.8
        add(stems["bass"], T(beat) + hum(4), bass_note(m, dur_s(beat, 0.9), v))
add(stems["bass"], T(96), bass_note(31, 4.0, 0.85))

# melodies
def play_line(line, start, inst, transpose=0, vel=1.0, stem="lead"):
    b = start
    for m, length in line:
        if m is not None:
            d = dur_s(b, length) * 0.94
            add(stems[stem], T(b) + hum(5), inst(m + transpose, d, vel * rng.uniform(0.92, 1.0)))
        b += length


play_line(FLUTE_A, 16, flute, vel=0.85)
play_line(FIDDLE_B, 48, fiddle, transpose=-12, vel=0.9)
play_line(FIDDLE_B[15:], 64, flute, vel=0.5)
play_line(FLUTE_OUTRO, 80, flute, vel=0.75)
add(stems["lead"], T(96), flute(79, 3.6, 0.7))

# percussion
for b in range(16, 80):
    beat = float(b)
    if b % 2 == 0:
        add(stems["kick"], T(beat) + hum(3), kick(0.8 if b % 4 == 0 else 0.65))
    for h in (0.0, 0.5):
        add(stems["shaker"], T(beat + h) + hum(4), shaker(0.55 if h else 0.32))
    if b >= 48:
        if b % 2 == 1:
            add(stems["clap"], T(beat) + hum(4), clap(0.55))
        add(stems["tamb"], T(beat + 0.5) + hum(4), tambourine(0.35))
for b in range(80, 88):
    for h in (0.0, 0.5):
        add(stems["shaker"], T(b + h) + hum(4), shaker((0.4 if h else 0.25) * (1 - (b - 80) / 10)))
add(stems["fx"], T(12), riser(T(16) - T(12)))
add(stems["fx"], T(16), crash(0.5))
add(stems["fx"], T(48), crash(0.32))
add(stems["fx"], T(96), crash(0.28, 4.0))
add(stems["kick"], T(96), kick(0.7))


# ------------------------------------------------------------------ mix
def pan(sig, p):  # p -1 left .. 1 right, equal power
    a = (p + 1) * np.pi / 4
    return sig * np.cos(a), sig * np.sin(a)


MIX = {  # stem: (gain, pan, reverb send)
    "gtr": (0.55, -0.3, 0.25), "strum": (0.42, 0.4, 0.25), "bass": (0.75, 0.0, 0.08), "lead": (0.5, 0.12, 0.38),
    "bell": (0.28, 0.3, 0.5), "kick": (0.55, 0.0, 0.05), "shaker": (0.22, 0.45, 0.2), "clap": (0.3, -0.05, 0.35),
    "tamb": (0.18, -0.45, 0.25), "fx": (0.16, 0.0, 0.5),
}
L = np.zeros(N)
R = np.zeros(N)
sendL = np.zeros(N)
sendR = np.zeros(N)
stems["gtr"] = fft_filter(stems["gtr"], lambda f: (1 + 0.5 * np.exp(-((f - 180) / 90) ** 2)) / (1 + (f / 7500) ** 3))
stems["bass"] = fft_filter(stems["bass"], lambda f: 1 / (1 + (f / 1800) ** 3) * np.clip(f / 35, 0, 1))
for name, (g, p, send) in MIX.items():
    l, r = pan(stems[name] * g, p)
    L += l
    R += r
    sendL += l * send
    sendR += r * send
L += pad_l * 0.22
R += pad_r * 0.22
sendL += pad_l * 0.22 * 0.5
sendR += pad_r * 0.22 * 0.5


def impulse(seed):
    r = np.random.default_rng(seed)
    n = int(2.4 * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for lo, hi, t60 in ((0, 500, 2.1), (500, 3000, 1.7), (3000, 20000, 0.9)):
        band = fft_filter(r.normal(0, 1, n), lambda f, lo=lo, hi=hi: ((f >= lo) & (f < hi)).astype(float))
        out += band * 10 ** (-3 * t / t60)
    pre = int(0.022 * SR)
    out = np.concatenate([np.zeros(pre), out])
    return out / np.sqrt(np.sum(out ** 2))


def convolve(x, h):
    n = len(x) + len(h) - 1
    size = 1 << int(np.ceil(np.log2(n)))
    return np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(h, size), size)[:len(x)]


hl, hr = impulse(11), impulse(12)
L += convolve(sendL, hl) * 0.55
R += convolve(sendR, hr) * 0.55


def smooth(x, win):
    c = np.cumsum(np.concatenate([[0.0], x]))
    out = (c[win:] - c[:-win]) / win
    return np.concatenate([np.full(win // 2, out[0]), out, np.full(len(x) - len(out) - win // 2, out[-1])])


# glue compressor (2:1 above -20 dBFS RMS), then peak at -1 dBFS
level = np.sqrt(smooth((L ** 2 + R ** 2) / 2, int(0.05 * SR)) + 1e-12)
thr = 10 ** (-20 / 20) * np.max(level) * 2.2
gain = np.where(level > thr, (thr / level) ** 0.5, 1.0)
gain = smooth(smooth(gain, int(0.03 * SR)), int(0.03 * SR))
L *= gain
R *= gain
t = np.arange(N) / SR
fade = np.clip((TOTAL - t) / 2.5, 0, 1) ** 1.5 * np.clip(t / 0.03, 0, 1)
L *= fade
R *= fade
peak = max(np.max(np.abs(L)), np.max(np.abs(R)))
L = np.tanh(L / peak * 1.1) / np.tanh(1.1)  # soft limit the very top, then set the peak to -1 dBFS
R = np.tanh(R / peak * 1.1) / np.tanh(1.1)
top = 0.89 / max(np.max(np.abs(L)), np.max(np.abs(R)))
L *= top
R *= top

pcm = (np.stack([L, R], axis=1) * 32767).astype(np.int16)
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
rms = np.sqrt(np.mean((L ** 2 + R ** 2) / 2))
print(f"{sys.argv[1]}: {TOTAL:.1f} s, peak {20 * np.log10(max(np.max(np.abs(L)), np.max(np.abs(R)))):.1f} dBFS,"
      f" rms {20 * np.log10(rms):.1f} dBFS, flight ends at {20.0:.0f} s = bar {20.0 / BEAT / 4 + 1:.1f}")
