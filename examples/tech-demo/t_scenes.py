"""Every show on the chip model against plain floating point"""
import math, sys
import numpy as np
from PIL import Image
import scenes
from chip import *
S16 = lambda v: ((v & 0xFFFF) ^ 0x8000) - 0x8000
class C:
    def __init__(s):
        s.p = P; s.c = P.chip(); s.d = s.c.dsp; s.n = 0; old = s.d.step
        rng = np.random.default_rng(1)
        for i in range(256): s.d.ram[i] = int(rng.integers(65536))
        def step(): s.n += 1; old()
        s.d.step = step
    def w(s, *v):
        for x in v: s.c.write_word(int(x) & 0xFFFF)
    def r(s, n=1):
        try: return [s.c.read_word() for _ in range(n)]
        except TimeoutError: raise SystemExit("the chip program hangs")
def rgb(w): return np.array([(w & 31)*8, (w >> 5 & 31)*8, (w >> 10 & 31)*8], np.uint8)
def lines(k, n, first=0):
    out, per = [], []; k.n = 0
    for y in range(first, 224):
        q = k.n; out.append(k.r(n)); per.append(k.n - q)
    return out, per[0], max(per[1:])
def t_hills():
    k = C(); k.w(1); k.r(); ims = []; err = []; F = 256
    # map: green / dark green checks 32 px with a road
    for f in range(6):
        cx, cy, hd, ch, hor, amp = 5000 + f*333, 9000 - f*777, f*5000, 95*128, 60*8, 5000 + 1500*(f % 3)
        k.w(3, cx, cy, hd, ch, hor, amp); L, setup, worst = lines(k, 6, 24); L = [(0, 0, 0, 0, 0xE0E0, 16 + (cy >> 4) - y) for y in range(24)] + L; a = hd*2*math.pi/65536; sn, cs = math.sin(a), math.cos(a)
        im = np.zeros((224, 256, 3), np.uint8); zz = np.zeros(224)
        def height(x, y): return amp/128*(math.sin(x*16*8*2*math.pi/65536)*.5 + math.sin(y*16*12*2*math.pi/65536)*.5)*1.0
        # exact march
        ybuf = 224.; ex = np.zeros(224); z = 46.
        yb = 224
        while z < 700:
            h = height(cx/16 + z*sn, cy/16 - z*cs); y = hor/8 + (ch/128 - h)*180/z if False else hor/8 + (ch/128 - h)*GSC/z
            t = max(48, math.ceil(y))
            if t < yb: ex[t:yb] = z; yb = t
            z *= 1.002
        for y, (A, B, Cc, D, col, vo) in enumerate(L):
            A, B, Cc, D = map(S16, (A, B, Cc, D)); sx = np.arange(256) - 128; vy = S16(vo) + y - (cy >> 4); assert vy == 16, (y, vy, S16(vo))
            X = (A*sx + B*vy)//256 + (cx >> 4); Y = (Cc*sx + D*vy)//256 + (cy >> 4); r = (((X >> 5) + (Y >> 5)) & 1)
            road = (np.abs((X & 255) - 128) < 14)
            t = np.where(r[:, None], np.array([60, 140, 50]), np.array([40, 100, 40])); t[road] = (150, 130, 100)
            if A == 0 and Cc == 0: t[:] = 0
            fc = (np.array([col & 31]*3) if False else None); R_, G_, B_ = fixed(col); im[y] = np.clip(t + np.array([R_, G_, B_])*8, 0, 255)
            zz[y] = math.hypot(A, Cc)*90/128
        m = (ex > 0) & (zz > 0); err.append((round(float(np.median(np.abs(zz[m] - ex[m])/ex[m]))*100, 2), int(((ex > 0) != (zz > 0)).sum()))); ims.append(im)
    print("hills: setup", setup, "worst line", worst, "| depth error % (median), lines with ground/sky wrong:", err)
    Image.fromarray(np.concatenate([np.concatenate(ims[:3], 1), np.concatenate(ims[3:], 1)])).save(O/"hills.png")
GSC = 368640*16/16/32768*128/8*1.0
def fixed(w):
    r = g_ = b = 0
    for by in (w & 255, w >> 8):
        v = by & 31
        if by & 32: r = v
        if by & 64: g_ = v
        if by & 128: b = v
    return r, g_, b
def t_flag():
    k = C(); k.w(1); k.r(); PX, PY = 40*128, 40*128; k.w(5, PX, PY); k.r(); ims = []; n = 0; steps = []; ln = []
    for f in range(240):
        k.n = 0; k.w(6, PX, PY, 90, 30, 260, f*2300); o = k.r(64); steps.append(k.n)
        G = lambda a: S16(k.d.ram[a])/128; P_ = [(G(i), G(0x40 + i)) for i in range(32)]
        if f > 40: ln += [math.dist(P_[a], P_[b]) for a, b in scenes.PAIRS]
        for i in range(32): assert o[2*i] == (math.floor(P_[i][0]) & 255 | (math.floor(P_[i][1]) & 255) << 8), (f, i, hex(o[2*i]), P_[i])
        if f in (30, 80, 130, 160, 190, 230):
            im = np.zeros((224, 256, 3), np.uint8)
            for i in range(31, -1, -1):
                x, y = o[2*i] & 255, o[2*i] >> 8; pal = o[2*i+1] >> 9 & 7; c = 90 + 40*(pal & 3); im[y:y+16, x:x+16] = (c, c if (i >> 3) & 1 else 40, 40)
            ims.append(im)
        if f == 200: print("  tiles", [hex(v) for v in o[1::2][:9]])
    print("flag: steps a frame", max(steps), "| thread length min/mean/max", round(min(ln), 1), round(float(np.mean(ln)), 2), round(max(ln), 1), "(wanted 14.5)")
    Image.fromarray(np.concatenate([np.concatenate(ims[:3], 1), np.concatenate(ims[3:], 1)])).save(O/"flag.png")
def t_balls():
    k = C(); k.w(1); k.r(); ims = []; steps = []; bad = 0; off = []
    for f in range(6):
        ar = (f*900, 1024, f*1700, [5120, 9216, 1024*7][f % 3], 62*128, 26*128, 26*128, f*5000, f*3000 + 9000, 384*16, 120*128, 104*128)
        k.n = 0; k.w(7, *ar); o = k.r(128); steps.append(k.n); want = []
        T = lambda v: v*2*math.pi/65536
        for i in range(64):
            u, v = T(ar[0] + i*ar[1]), T(ar[2] + i*ar[3]); r = 62 + 26*math.cos(v); x, y, z = r*math.cos(u), r*math.sin(u), 26*math.sin(v); a, b = T(ar[7]), T(ar[8])
            y1, z1 = y*math.cos(a) - z*math.sin(a), y*math.sin(a) + z*math.cos(a); x2, z2 = x*math.cos(b) + z1*math.sin(b), z1*math.cos(b) - x*math.sin(b); s = 256/(384 + z2); want.append((z2, 120 + x2*s, 104 + y1*s))
        want.sort(); im = np.zeros((224, 256, 3), np.uint8); got = [(o[2*i] & 255, o[2*i] >> 8) for i in range(64)]
        free = list(range(64)); zs = []
        for i in range(64):
            e, j = min((max(abs(got[i][0] - want[j][1] + .5), abs(got[i][1] - want[j][2] + .5)), j) for j in free); free.remove(j); zs.append(want[j][0]); off.append(e); bad += e > 1.6
        dz = max(max(0, zs[i] - zs[j]) for i in range(64) for j in range(i+1, 64)); print("  worst depth out of order", round(dz, 2), "of", round(want[-1][0]-want[0][0]))
        yy, xx = np.mgrid[0:16, 0:16]; disc = (xx - 7.5)**2 + (yy - 7.5)**2 < 60
        for i in range(63, -1, -1):
            x, y = got[i]; c = o[2*i+1] >> 9 & 7; q = im[y:y+16, x:x+16]; d_ = disc[:q.shape[0], :q.shape[1]]; q[d_] = (250 - c*25, 200 - c*20, 80); 
        ims.append(im)
        if f == 0: print("  tile words", sorted({hex(v) for v in o[1::2]}))
    print("balls: steps a frame", max(steps), "| out of place", bad, "of", 64*6, "worst", round(max(off), 2))
    Image.fromarray(np.concatenate([np.concatenate(ims[:3], 1), np.concatenate(ims[3:], 1)])).save(O/"balls.png")
def t_sea():
    k = C(); k.w(1); k.r(); ims = []; w_ = 0
    for f in range(90):
        k.w(4, 0x1800 + int(0x1000*math.sin(f/14)), (f*7) % 48, -208 if f % 8 == 0 else 0, f*500, (150 + int(40*math.sin(f/20)))*128 if False else 150 + int(40*math.sin(f/20)), 60)
        L, setup, worst = lines(k, 3); w_ = max(w_, worst)
        if f % 15 == 14:
            im = np.zeros((224, 256, 3), np.uint8); im[:128] = (20, 20, 60); im[128:] = (10, 40, 90); x = np.arange(256)
            for y, (a, b, c) in enumerate(L):
                im[y][(x >= (a & 255)) & (x <= a >> 8)] = (230, 220, 130); im[y][(x >= (b & 255)) & (x <= b >> 8)] = (220, 60, 60)
                if y >= 128: im[y][::16] //= 2; im[y] = np.roll(im[y], S16(c))
            ims.append(im)
    print("sea: setup", setup, "worst line", w_, "| scroll range", min(S16(l[2]) for l in L), max(S16(l[2]) for l in L))
    Image.fromarray(np.concatenate([np.concatenate(ims[:3], 1), np.concatenate(ims[3:], 1)])).save(O/"sea.png")
if __name__ == "__main__":
    P = scenes.make()
    for n in sys.argv[1:] or ("hills", "flag", "balls", "sea"): globals()["t_" + n]()
