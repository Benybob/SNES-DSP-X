"""Sound for the SNES sound chip, made from the WAD: AdLib instrument recipes -> samples, effects -> samples, MUS song -> player data."""
import struct, os, hashlib
import numpy as np

# ------------------------------------------------------------------ BRR, the sound chip's sample format

def _steps():
    f = np.repeat(np.arange(4), 13); s = np.tile(np.arange(13), 4)
    return f, s
_F, _S = _steps()


def brr(x, loop=None):
    """16-bit samples (length a multiple of 16) -> BRR bytes. loop = first sample of the loop (multiple of 16) or None."""
    x = np.clip(np.round(x), -32768, 32767).astype(np.int64)
    if len(x) % 16: x = np.concatenate([x, np.zeros(-len(x) % 16, np.int64)])
    n = len(_F); out = bytearray(); p1 = p2 = 0; idx = np.arange(n)
    loopb = None if loop is None else loop // 16
    for b in range(len(x) // 16):
        a1 = np.full(n, p1, np.int64); a2 = np.full(n, p2, np.int64); err = np.zeros(n); q = np.zeros((n, 16), np.int64)
        for i in range(16):
            pr = np.where(_F == 1, a1 + (-a1 >> 4), np.where(_F == 2, a1 * 2 + (-3 * a1 >> 5) - a2 + (a2 >> 4),
                 np.where(_F == 3, a1 * 2 + (-13 * a1 >> 6) - a2 + (3 * a2 >> 4), 0)))
            t = x[b * 16 + i] >> 1                      # the decoder works on 15 bits
            d = t - pr
            v = np.clip(np.round(d * 2 / (1 << _S)).astype(np.int64), -8, 7)
            r = pr + ((v << _S) >> 1)
            bad = (r > 32767) | (r < -32768) | (r > 16383) | (r < -16384)
            r = np.clip(r, -16384, 16383)
            err += (r - t) ** 2.0 + bad * 1e9
            q[:, i] = v; a2 = a1; a1 = r
        if b == 0 or b == loopb: err = err + (_F > 0) * 1e15     # no memory of what came before
        k = int(np.argmin(err)); p1, p2 = int(a1[k]), int(a2[k])
        last = b == len(x) // 16 - 1
        out.append(int(_S[k]) << 4 | int(_F[k]) << 2 | (2 if loop is not None and last else 0) | last)
        v = q[k] & 15
        out += bytes(int(v[j]) << 4 | int(v[j + 1]) for j in range(0, 16, 2))
    return bytes(out)


def unbrr(data):
    p1 = p2 = 0; o = []
    for b in range(0, len(data), 9):
        s, f = data[b] >> 4, data[b] >> 2 & 3
        for i in range(16):
            v = data[b + 1 + i // 2] >> (0 if i & 1 else 4) & 15
            v -= 16 * (v > 7)
            pr = [0, p1 + (-p1 >> 4), p1 * 2 + (-3 * p1 >> 5) - p2 + (p2 >> 4), p1 * 2 + (-13 * p1 >> 6) - p2 + (3 * p2 >> 4)][f]
            r = max(-16384, min(16383, pr + ((v << s) >> 1))); p2, p1 = p1, r; o.append(r * 2)
    return np.array(o)


# ------------------------------------------------------------------ a small two-operator FM synthesiser (what an AdLib card does)

class Op:
    def __init__(s, d):
        s.am, s.vib, s.sus, s.ksr = d[0] >> 7, d[0] >> 6 & 1, d[0] >> 5 & 1, d[0] >> 4 & 1
        s.mult = [.5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 12, 12, 15, 15][d[0] & 15]
        s.a, s.d, s.s, s.r = d[1] >> 4, d[1] & 15, d[2] >> 4, d[2] & 15
        s.wave, s.level = d[3] & 3, (d[5] & 63) * .75
        s.ksl = [0, 3.0, 1.5, 6.0][d[4] >> 6]

    def env(s, n, fs, f0):
        """attenuation in dB over time, key held"""
        block = max(0, min(7, int(np.log2(max(f0, 1) / 48.5) + 1))); ks = (block * 2 + 1) >> (0 if s.ksr else 2)
        rate = lambda r: 0 if r == 0 else min(60, 4 * r + ks)
        t = np.arange(n) / fs
        ra, rd, rr = rate(s.a), rate(s.d), rate(s.r)
        ta = 1e9 if ra == 0 else 0 if ra >= 60 else 2.826 * 2 ** (-(ra - 4) / 4)
        db = lambda r: 0 if r == 0 else 96 / (39.28 * 2 ** (-(r - 4) / 4))
        sl = 93 if s.s == 15 else s.s * 3
        dec = (t - ta) * db(rd); td = ta + (sl / db(rd) if rd else 1e9)
        e = np.minimum(dec, sl)
        if not s.sus: e = np.where(t > td, sl + (t - td) * db(rr), e)
        e = np.where(t < ta, 96 * np.exp(-np.minimum(t / max(ta, 1e-6) * 7, 50)), e)
        return np.clip(e, 0, 96)

    def kdb(s, f0):
        return max(0, s.ksl * np.log2(max(f0, 1) / 130)) if s.ksl else 0


def wave(w, ph):
    x = np.sin(2 * np.pi * ph)
    if w == 1: return np.maximum(x, 0)
    if w == 2: return np.abs(x)
    if w == 3: return np.abs(x) * ((ph % .5) < .25)
    return x


class Instr:
    """one recipe of GENMIDI: programs 0-127, drums at 128 + note - 35"""
    def __init__(s, gen, no):
        d = gen[8 + no * 36:8 + no * 36 + 36]
        s.flags, s.fine, s.fixed = struct.unpack("<HBB", d[:4])
        s.name = gen[8 + 175 * 36 + no * 32:][:32].split(b"\0")[0].decode("latin1")
        s.v = []
        for k in range(2 if s.flags & 4 else 1):
            q = d[4 + 16 * k:20 + 16 * k]
            s.v.append((Op(q[:6]), q[6] >> 1 & 7, q[6] & 1, Op(q[7:13]), struct.unpack("<h", q[14:16])[0]))

    def render(s, f0, fs, secs, detune=None, over=4, flat=False):
        """samples at rate fs; detune: frequency factor of the second voice. flat: leave out the carrier's own envelope"""
        n = int(secs * fs) * over; r = fs * over; o = np.zeros(n)
        for k, (m, fb, add, c, off) in enumerate(s.v):
            f = f0 * 2 ** ((12 + (0 if s.flags & 1 else off)) / 12)      # the DMX library plays everything an octave up
            if k: f *= detune if detune is not None else 2 ** ((s.fine / 2 - 64) / 32 / 12)
            em = 10 ** (-(m.env(n, r, f) + m.level + m.kdb(f)) / 20); ec = 10 ** (-((0 if flat else c.env(n, r, f)) + c.level + c.kdb(f)) / 20)
            pm = np.arange(n) * f * m.mult / r; pc = np.arange(n) * f * c.mult / r
            if fb:                                    # the modulator hears itself: sample by sample
                mo = np.zeros(n); a = b = 0.0; g = 2.0 ** (fb - 7)
                pl, el, w = pm.tolist(), em.tolist(), m.wave; ml = [0.0] * n
                import math
                for i in range(n):
                    p = pl[i] + (a + b) * g; x = math.sin(6.283185307 * p)
                    if w == 1: x = x if x > 0 else 0.0
                    elif w == 2: x = abs(x)
                    elif w == 3: x = abs(x) if p % .5 < .25 else 0.0
                    b = a; a = x * el[i]; ml[i] = a
                mo = np.array(ml)
            else: mo = wave(m.wave, pm) * em
            o += (mo * 1.0 + wave(c.wave, pc) * ec) if add else wave(c.wave, pc + mo * 4) * ec
        return decimate(o, over)


def lowpass(x, cut, taps=64):
    """cut as a part of the sample rate (0.5 = everything)"""
    t = np.arange(-taps, taps + 1); h = np.sinc(2 * cut * t) * 2 * cut * np.blackman(2 * taps + 1)
    return np.convolve(np.pad(x, taps, mode="edge"), h / h.sum(), "valid")


def decimate(x, k): return lowpass(x, .46 / k)[::k]


def resample(x, a, b):
    """rate a -> rate b"""
    if b < a: x = lowpass(x, .46 * b / a)
    t = np.arange(int(len(x) * b / a)) * a / b
    return np.interp(t, np.arange(len(x)), x)


# ------------------------------------------------------------------ instruments of a song

hz = lambda note: 440 * 2 ** ((note - 69) / 12)


def beat(ev):
    """the song's own smallest beat in MUS ticks (140 a second): what most notes line up with"""
    on = np.array(sorted({e[0] for e in ev if e[1] == "on"}))
    return max(((abs(np.exp(2j * np.pi * on / u).mean()), u) for u in np.arange(8, 16, .002)))[1]


class Sample:
    """data (BRR), loop offset in bytes, rate at which it sounds as note `root` (or as recorded), envelope registers"""
    def __init__(s, x, rate, root=None, loop=None, adsr=(0x8F, 0xE0), gain=1.0, ring=None):
        s.pcm = x; s.brr = brr(x, loop); s.loop = 0 if loop is None else loop // 16 * 9
        s.rate, s.root, s.adsr, s.gain, s.ring = rate, root, adsr, gain, ring


PEAK = 26000


def center(x, fs, cut):
    """the sound card's output has no constant part: take away everything far below `cut` Hz"""
    n = len(x); y = np.fft.rfft(np.concatenate([x, x[::-1]])); f = np.fft.rfftfreq(2 * n, 1 / fs)
    return np.fft.irfft(y * f ** 2 / (f ** 2 + cut ** 2), 2 * n)[:n]


def tone(gen, prog, root, per, att, reps):
    """a held note: `att` periods of start, then a loop of `reps` periods, joined by a soft cross-fade. per = samples in a period."""
    ins = Instr(gen, prog); fs = hz(root) * per
    n = (att + reps * 2) * per
    x = ins.render(hz(root), fs, n / fs + .001, flat=True)[:n]
    x = x - x[att * per:].mean()
    a, L = att * per, reps * per
    w = np.linspace(0, 1, L)
    loop = x[a:a + L] * w ** .5 + x[a + L:a + 2 * L] * (1 - w) ** .5 if reps > 4 else x[a:a + L] * w + x[a + L:a + 2 * L] * (1 - w)
    # the loop has to follow on from the attack: its start is the continuation of x[a - 1], its end flows back into its start
    x = np.concatenate([x[:a + L], x[a + L:a + 2 * L] * (1 - w) + x[a:a + L] * w]) if True else loop
    k = PEAK / np.abs(x).max()
    return x * k, fs, a + L, 1 / k


def drum(gen, no, fs, secs, note=None, loop=None):
    ins = Instr(gen, 128 + no - 35)
    f = hz(ins.fixed if note is None else note)
    x = ins.render(f, fs, secs)
    x = center(x, fs, 12 if no in (36, 47) else 70)
    n = len(x) // 16 * 16; x = x[:n]
    if loop is None:
        k = min(len(x), int(fs * .03)); x[-k:] *= np.linspace(1, 0, k)
    lo = None
    if loop is not None:                              # noise that goes on: even out its volume, the envelope does the fading
        L = int(loop * fs) // 16 * 16; lo = n - L
        w = np.linspace(0, 1, L); x[lo:] = x[lo:] * (1 - w) + x[lo - L:lo] * w
    return x * (PEAK / np.abs(x).max()), fs, lo, np.abs(x).max() / PEAK


def rate_for(db_per_s):
    """number 0-31 of the exponential fall that is nearest to so many dB a second"""
    per = [0, 38, 28, 24, 19, 14, 12, 9.4, 7.1, 5.9, 4.7, 3.5, 2.9, 2.4, 1.8, 1.5, 1.2, .88, .74, .59, .44, .37, .29, .22, .18, .15, .11, .092, .074, .055, .037, .018]   # s for 100% -> 1%
    return min(range(1, 32), key=lambda i: abs(np.log(40 / per[i] / db_per_s)))


def instruments(gen):
    """name -> Sample, and which one a (channel program, note) uses with what sounding note"""
    I = {}
    for nm, prog, root, per, att, reps in (("dist lo", 30, 50, 96, 6, 8), ("dist hi", 30, 64, 48, 8, 16), ("over lo", 29, 50, 96, 4, 2), ("over hi", 29, 64, 48, 4, 4), ("bass", 34, 34, 128, 2, 2)):
        x, fs, lo, k = tone(gen, prog, root, per, att, reps)
        I[nm] = Sample(x, fs, root, lo, (0x8F, 0xE0 if prog != 34 else 0xE0 | rate_for(4)), gain=k * PEAK)
    for nm, no, fs, secs, loop, fall in (("kick", 36, 8000, .22, None, 0), ("snare", 38, 14000, .26, None, 0), ("snare2", 40, 14000, .22, None, 0), ("tom", 47, 6000, .4, None, 0),
                                         ("hat", 46, 24000, .11, .05, 34), ("crash", 49, 16000, .20, .10, 16), ("ride", 51, 16000, .16, .06, 26), ("bell", 53, 16000, .16, .06, 20)):
        x, r, lo, k = drum(gen, no, fs, secs, loop=loop)
        I[nm] = Sample(x, r, Instr(gen, 128 + no - 35).fixed, lo, (0x8F, 0xE0 | (rate_for(fall) if fall else 0)), gain=k * PEAK, ring=secs if loop is None else 1.2)
    use = {36: "kick", 35: "kick", 38: "snare", 40: "snare2", 41: "tom", 43: "tom", 45: "tom", 47: "tom", 48: "tom", 50: "tom", 46: "hat", 42: "hat", 44: "hat",
           49: "crash", 57: "crash", 51: "ride", 59: "ride", 53: "bell"}
    def pick(prog, note):
        if prog == "drum":
            n = use[note]; return n, Instr(gen, 128 + note - 35).fixed
        if prog == 34: return "bass", note
        return ("dist " if prog == 30 else "over ") + ("lo" if note < 58 else "hi"), note
    return I, pick


# ------------------------------------------------------------------ MUS song -> player data

def mus(m):
    """list of (tick, kind, channel, a, b); length in ticks"""
    o = struct.unpack("<H", m[6:8])[0]; t = 0; ev = []; vel = [127] * 16
    while True:
        b = m[o]; o += 1; ty, ch = b >> 4 & 7, b & 15
        if ty == 0: ev.append((t, "off", ch, m[o] & 127, 0)); o += 1
        elif ty == 1:
            n = m[o]; o += 1
            if n & 128: vel[ch] = m[o]; o += 1
            ev.append((t, "on", ch, n & 127, vel[ch]))
        elif ty == 2: ev.append((t, "bend", ch, m[o], 0)); o += 1
        elif ty == 3: o += 1
        elif ty == 4: ev.append((t, "ctl", ch, m[o], m[o + 1])); o += 2
        elif ty == 6: return ev, t
        if b & 128:
            d = 0
            while True:
                x = m[o]; o += 1; d = d * 128 + (x & 127)
                if x < 128: break
            t += d


POOL = {0: [0, 1], 1: [2, 3], 2: [4]}
NV = 6                                                # voices for music; the other two play effects
MIX = {}                                              # corrections by hand, if one instrument should stand out
LOUD = 90


def song(m, I, pick, names):
    """-> stream bytes, notes [(instrument, pitch, left, right)], pitches [bend values]"""
    ev, end = mus(m)
    grid = beat(ev) / 4; timer = round(8000 / (140 / grid)); TICK = 8000 / timer       # four player steps a beat
    ev = [(round(t / grid), *q) for t, *q in ev]; end = round(end / grid)
    prog, vol, pan, bend = {15: "drum"}, [100] * 16, [64] * 16, [128] * 16
    notes, pitches, toks, stolen, last = {}, {}, [], 0, 0
    voice = [dict(ch=None, note=None, free=-1, start=-1, bt=-99, bv=None, ins=None) for _ in range(NV)]
    def freq(ins, n, b):
        s = I[ins]; return max(1, min(0x3FFF, round(s.rate * 2 ** ((n - s.root + (b - 128) / 64) / 12) / 32000 * 4096)))
    lst = []                                          # (tick, token)
    i = 0
    while i < len(ev):
        t = ev[i][0]; offs, body = set(), []
        while i < len(ev) and ev[i][0] == t:
            _, k, ch, a, b = ev[i]; i += 1
            if k == "ctl":
                if a == 0: prog[ch] = prog.get(ch) if ch == 15 else b
                elif a == 3: vol[ch] = b
                elif a == 4: pan[ch] = b
            elif k == "off":
                if ch == 15: continue                 # drums ring out
                for j, v in enumerate(voice):
                    if v["ch"] == ch and v["note"] == a: offs.add(j); v.update(note=None, ch=None, free=t)
            elif k == "on":
                ins, n = pick(prog[ch], a)
                old = [j for j, v in enumerate(voice) if v["ch"] == ch and v["note"] == a]
                # every channel has its own voices, so that a riff that comes back uses the same ones and can be stored once
                want = (([5, 3, 1, 4] if ins in ("kick", "snare", "snare2") else [3, 1, 5, 4] if ins != "tom" else [1, 3, 5, 4]) if ch == 15
                        else POOL.get(ch, [4, 3, 1]))
                free = [j for j in want if voice[j]["note"] is None and voice[j]["start"] < t]
                if old: j = old[0]
                elif free: j = free[0]
                else:
                    stolen += 1
                    if ch == 15: continue             # no room: leave the drum out
                    j = min(want, key=lambda j: voice[j]["start"])
                s = I[ins]
                g = (b / 127) ** 2.2 * (vol[ch] / 127) ** 2.2 * MIX.get(ins.split()[0], 1) * s.gain * LOUD
                p = (pan[ch] - 64) / 64
                L, R = round(g * min(1, 1 - p * .8)), round(g * min(1, 1 + p * .8))
                q = lambda x: min(127, max(1, (x + 2) // 4 * 4))
                key = (names.index(ins), freq(ins, n, bend[ch] if ch != 15 else 128), q(L), q(R))
                body.append(bytes([0x80 | j, notes.setdefault(key, len(notes))])); offs.discard(j)
                ring = s.ring
                voice[j].update(ch=None if ch == 15 else ch, note=None if ch == 15 else a, free=t + int(ring * TICK) if ch == 15 else 1 << 30, start=t, ins=ins, n=n, bv=bend[ch], bt=t)
            elif k == "bend": bend[ch] = a
        for j, v in enumerate(voice):                 # follow the pitch wheel, but not more often than one can hear
            if v["ch"] is not None and v["bv"] != bend[v["ch"]] and (t - v["bt"] >= 2 or bend[v["ch"]] == 128):
                v.update(bv=bend[v["ch"]], bt=t)
                body.append(bytes([0x90 | j, pitches.setdefault(freq(v["ins"], v["n"], v["bv"]), len(pitches))]))
        if offs or body:
            while t - last > 0:
                d = min(127, t - last); lst.append(bytes([d])); last += d
            if offs: lst.append(bytes([0xC0 | j for j in sorted(offs)]))
            lst += body
    while end - last > 0: d = min(127, end - last); lst.append(bytes([d])); last += d
    # tokens -> repeats of what was already written out
    toks = [bytes([c]) if k[0] >= 0xC0 else k for k in lst for c in (k if k[0] >= 0xC0 else k[:1])]
    out, src, where = bytearray(), [], []             # src: tokens written out as they are, and where they start
    from collections import defaultdict
    ix = defaultdict(list); p = 0
    while p < len(toks):
        best = (0, None)
        for q0 in ix.get(tuple(toks[p:p + 3]), ()):
            n = size = 0
            while p + n < len(toks) and q0 + n < len(src) and src[q0 + n] is not None and src[q0 + n] == toks[p + n] and size + len(toks[p + n]) < 255: size += len(toks[p + n]); n += 1
            if size > best[0]: best = (size, q0, n)
        if best[0] > 5:
            a = where[best[1]]; out += bytes([0xF0, a & 255, a >> 8, best[0]]); src.append(None); where.append(None); p += best[2]
        else:
            src.append(toks[p]); where.append(len(out)); out += toks[p]; p += 1
            if len(src) >= 3 and None not in src[-3:]: ix[tuple(src[-3:])].append(len(src) - 3)
    out.append(0xFF)
    return bytes(out), list(notes), list(pitches), dict(stolen=stolen, tokens=len(toks), plain=sum(map(len, toks)), ticks=end, timer=timer, seconds=round(end / TICK, 1))


# ------------------------------------------------------------------ effects: lump, rate, longest length in seconds
FX = [("PISTOL", 8000, .48), ("SHOTGN", 7000, .84), ("DOROPN", 4500, .95), ("DORCLS", 5500, .95), ("PSTART", 5500, .6), ("PSTOP", 4500, .5),
      ("STNMOV", 4000, .27), ("SWTCHN", 6500, .5), ("PLPAIN", 6000, .95), ("POPAIN", 4500, .78), ("ITEMUP", 4500, .2), ("WPNUP", 8500, .5),
      ("POSIT1", 6000, .48), ("BGSIT1", 6500, 1.0), ("PODTH1", 4500, 1.1), ("BGDTH1", 5000, .64),
      ("PLDETH", 6000, .95), ("BAREXP", 6000, 1.1), ("CLAW", 9000, .4)]
FXNO = {n: i for i, (n, *_) in enumerate(FX)}


def effects(get, room):
    """the effects at the best rate that fits `room` bytes -> list of Samples, scale used"""
    raw = []
    for n, rate, secs in FX:
        g = get("DS" + n); r, c = struct.unpack("<HI", g[2:8])
        x = np.frombuffer(g[8 + 16:8 + c - 16], np.uint8).astype(float) - 128        # 16 bytes of padding at both ends
        x = x[:int(secs * r)] * 230
        k = int(r * .02); x[-k:] *= np.linspace(1, 0, k)
        raw.append((x, r, rate))
    size = lambda s: sum((int(len(x) * rate * s / r) // 16 + 1) * 9 for x, r, rate in raw)
    s = 1.25
    while size(s) > room: s -= .005
    return [Sample(resample(x, r, rate * s), rate * s) for x, r, rate in raw], s


def image(get, songname, driver, log=print):
    """everything the sound chip's memory holds, from $0200 on"""
    gen = get("GENMIDI"); I, pick = instruments(gen); names = list(I)
    st, no, pi, inf = song(get(songname), I, pick, names)
    assert len(no) <= 256 and len(pi) <= 256, (len(no), len(pi))
    m = bytearray(0x10000)
    m[0x500:0x500 + len(driver)] = driver; assert len(driver) <= 0x400
    for i, (ins, p, l, r) in enumerate(no):
        for pg, v in zip((9, 10, 11, 12, 13), (ins, p & 255, p >> 8, l, r)): m[pg * 256 + i] = v
    for i, p in enumerate(pi): m[0xE00 + i] = p & 255; m[0xF00 + i] = p >> 8
    at = 0x1000
    # addresses inside the song are counted from its start: make them real ones
    st = bytearray(st); o = 0
    while o < len(st):
        c = st[o]
        if c == 0xF0: a = st[o + 1] + st[o + 2] * 256 + at; st[o + 1] = a & 255; st[o + 2] = a >> 8; o += 4
        else: o += 2 if 0x80 <= c < 0xC0 else 1
    m[at:at + len(st)] = st; m[0x4F0:0x4F2] = struct.pack("<H", at); m[0x4F2] = inf["timer"]
    at += len(st)
    fx, scale = effects(get, 0xFFC0 - at - sum(len(s.brr) for s in I.values()))
    for i, s in enumerate(list(I.values()) + fx):
        m[0x200 + i * 4:0x204 + i * 4] = struct.pack("<HH", at, at + s.loop); m[at:at + len(s.brr)] = s.brr; at += len(s.brr)
        if i < len(I): m[0x300 + i], m[0x340 + i] = s.adsr
        else:
            p = round(s.rate / 32000 * 4096); k = i - len(I); m[0x380 + k], m[0x3C0 + k], m[0x400 + k] = i, p & 255, p >> 8
    assert at <= 0xFFC0, hex(at)
    log(f"sound: song {len(st)} bytes ({inf['seconds']} s), instruments {sum(len(s.brr) for s in I.values())}, effects {sum(len(s.brr) for s in fx)} at {scale:.2f} of the wanted rate, memory used up to ${at:04X}; {inf['stolen']} notes left out or cut short")
    return bytes(m[0x200:at])
