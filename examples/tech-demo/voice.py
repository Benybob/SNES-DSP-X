"""WAV -> 10 words per 20 ms for the chip's SPEAK command (eight reflection numbers, loudness, pitch)"""
import math, wave
import numpy as np
N, P = 160, 8
def load(path):
    w = wave.open(str(path)); assert w.getframerate() == 8000; x = np.frombuffer(w.readframes(1 << 30), np.int16).astype(float)
    a = np.nonzero(np.abs(x) > 300)[0]; x = x[max(0, a[0]-400):a[-1]+900]; return x*14000/np.abs(x).max()
def encode(x):
    win = np.hamming(320); pre = np.append(x[0], x[1:] - .9*x[:-1]); out = []
    for f in range(len(x)//N):
        seg = np.zeros(320); a0 = f*N-80; src = pre[max(0, a0):a0+320]; seg[max(0, -a0):max(0, -a0)+len(src)] = src
        raw = np.zeros(400); r0 = f*N-120; q = x[max(0, r0):r0+400]; raw[max(0, -r0):max(0, -r0)+len(q)] = q
        y = seg*win; r = np.array([y[:320-i] @ y[i:] for i in range(P+1)]); r[0] = r[0]*1.0005 + 1
        a = np.zeros(P+1); a[0] = 1; e = r[0]; ks = []
        for i in range(1, P+1):
            k = -(r[i] + a[1:i] @ r[i-1:0:-1])/e; ks.append(k); a[1:i+1] = a[1:i+1] + k*a[i-1::-1][:i]; e *= 1-k*k
        lp = np.convolve(raw - raw.mean(), np.ones(5)/5, "same"); best, pit = 0, 0
        for lag in range(24, 127):
            A, B = lp[:400-lag], lp[lag:]; c = (A@B)/math.sqrt((A@A)*(B@B)+1)
            if c > best + (.02 if pit else 0): best, pit = c, lag
        rms = math.sqrt(e/(win@win)); voiced = best > .5 and rms > 3; g = 0 if rms < 4 else min(12000, rms*math.sqrt(pit) if voiced else rms)
        out.append([int(round(max(-.985, min(.985, k))*32767)) & 0xFFFF for k in ks] + [int(g), pit if voiced else 0])
    return out
def ideal(words):
    """the same throat in floating point"""
    b = np.zeros(P+1); y1 = 0.; o = []; cnt = 1; seed = 1; big = 0.
    for w in words:
        k = [((v ^ 0x8000) - 0x8000)/32768 for v in w[:8]]; amp, pt = w[8], w[9]
        for _ in range(N):
            if pt:
                cnt -= 1; e = 0.
                if cnt <= 0: cnt = pt; e = amp
            else: seed = ((seed << 1) ^ (0x2D if seed & 0x8000 else 0)) & 0xFFFF; e = amp if seed < 0x8000 else -amp
            for i in range(P-1, -1, -1): e -= k[i]*b[i]; b[i+1] = b[i] + k[i]*e
            b[0] = e; big = max(big, np.abs(b).max()); y1 = e + .9*y1; o.append(y1)
    return np.array(o), big
def level(words, peak=14500):
    """quiet parts louder, then the whole phrase as loud as 16 bits allow"""
    words = [list(w) for w in words]; g = np.array([w[8] for w in words], float); m = g.max(); g = np.where(g > 0, m*(g/m)**.72, 0)
    for _ in range(3):
        for w, v in zip(words, g): w[8] = int(min(30000, v))
        o, big = ideal(words); f = np.array([np.abs(o[i*N:i*N+N]).max() for i in range(len(words))]); g = g*np.minimum(1, 1.25*np.percentile(f, 75)/np.maximum(f, 1)); 
        for w, v in zip(words, g): w[8] = int(min(30000, v))
        o, big = ideal(words); g = g*min(peak/np.abs(o).max(), 26000/big, 13300/np.abs(o[1:] - .9375*o[:-1]).max())
    for w, v in zip(words, g): w[8] = int(min(30000, v))
    o, big = ideal(words); assert np.abs(o[1:] - .9375*o[:-1]).max() < 14000 and np.abs(o).max() < 15500 and big < 30000, (np.abs(o).max(), big)
    return words
def unblock(h, q, o):
    r = h >> 4; assert 2 <= r <= 12 and h & 15 == 4, h
    for z in q:
        for v in (z & 255, z >> 8):
            for n in (v >> 4, v & 15): p = o[-1] if o else 0; o.append((((n - 16*(n > 7)) << r) >> 1) + p + (-p >> 4))
def save(path, x):
    o = wave.open(str(path), "wb"); o.setnchannels(1); o.setsampwidth(2); o.setframerate(8000); o.writeframes(np.clip(np.array(x)*2, -32768, 32767).astype("<i2").tobytes()); o.close()
if __name__ == "__main__":
    import scenes; from kit import H, O
    p = scenes.make()
    import sys
    for n in sys.argv[1:] or ("box", "sea", "hills", "balls", "flag", "end"):
        x = load(H/"snd"/(n + ".wav")); w = level(encode(x)); c = p.chip(); d = c.dsp; st = [0]; old = d.step
        def step(): st[0] += 1; old()
        d.step = step; c.write_word(1); c.read_word(); o = []; t = w; st[0] = 0
        for f in t:
            r = c.command(8, f, 50)
            for b in range(10): unblock(r[5*b], r[5*b+1:5*b+5], o)
        save(O/(n + "_chip.wav"), o); print(n, "seconds", round(len(x)/8000, 2), "frames", len(w), "steps a frame", st[0]//len(t), "=", round(st[0]/len(t)*50/7.6e4, 1), "% of the chip, peak", max(map(abs, o)), "loudness", int(np.sqrt(np.mean(np.array(o)**2.))), "| differs from the ideal throat by", round(float(np.sqrt(np.mean((np.array(o) - ideal(t)[0])**2)/np.mean(ideal(t)[0]**2))*100), 1), "%")
