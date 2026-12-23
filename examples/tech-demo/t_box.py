"""BOX on the chip model against a plain floating-point picture of the same box"""
import math, sys
import numpy as np
from chip import *
from PIL import Image
p = build(); print("\n".join(dspx.report(p).splitlines()[:3]))
c = p.chip(); d = c.dsp; st = [0]; old = d.step
def step(): st[0] += 1; old()
d.step = step
def ref(a, b, S, cz, cx, cy):
    a, b = a*2*math.pi/65536, b*2*math.pi/65536; sa, ca, sb, cb = math.sin(a), math.cos(a), math.sin(b), math.cos(b)
    X, Y, Z = [np.array(v) for v in ((ca, 0, -sa), (sa*sb, cb, ca*sb), (sa*cb, -sb, ca*cb))]; ax = [X, Y, Z]; im = np.zeros((224, 256), int)
    for k in range(3):
        if abs(ax[k][2])*cz <= S[k]: continue
        s = -1 if ax[k][2] > 0 else 1; o = [i for i in range(3) if i != k]; P = []
        for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            q = ax[k]*s*S[k] + ax[o[0]]*u*S[o[0]] + ax[o[1]]*v*S[o[1]]; z = cz + q[2]; P.append((cx + q[0]*256/z, cy + q[1]*256/z))
        yy, xx = np.mgrid[0:224, 0:256]; ins = [ (P[(i+1)%4][0]-P[i][0])*(yy-P[i][1]) - (P[(i+1)%4][1]-P[i][1])*(xx-P[i][0]) for i in range(4)]
        im[np.all([v >= 0 for v in ins], 0) | np.all([v <= 0 for v in ins], 0)] = k + 1
    return im
bad = []; worst = 0; ims = []; mean = []
for f in range(int(sys.argv[1]) if len(sys.argv) > 1 else 6):
    a, b, S, cz = (f*3001) & 0xFFFF, (f*1777 + 900) & 0xFFFF, (62, 40 + 8*(f % 4), 52), 360
    for w in (1, a, b, *[v*128 for v in S], cz*16, 128, 112): c.write_word(w & 0xFFFF)
    st[0] = 0; im = np.zeros((224, 256), int); cols = {}; per = []
    for y in range(224):
        q = st[0]
        try: w = [c.read_word() for _ in range(8)]
        except TimeoutError:
            print([hex(v) for v in d.ram]); sys.exit()
        if y: per.append(st[0]-q)
        else:
            setup = st[0]; G = lambda a: (d.ram[a] ^ 0x8000) - 0x8000; V0 = [(G(2*i), G(2*i+1)) for i in range(8)]; E0 = [[G(0x60+8*e+j) for j in range(6)] for e in range(12)]; M0 = [G(0x10+i)/128 for i in range(9)], [G(0x30+i)/32768 for i in range(9)]
            if '-v' in sys.argv and f == 0: print(M0)
        assert (w[2], w[4], w[6]) == (0x101, 0x2121, 0x4141), w
        l1, r1, l2, r2 = w[0] & 255, w[0] >> 8, w[1] & 255, w[1] >> 8; x = np.arange(256); i1, i2 = (x >= l1) & (x <= r1), (x >= l2) & (x <= r2)
        for m, v in ((i1 & ~i2, w[3]), (i1 & i2, w[5]), (i2 & ~i1, w[7])): im[y][m] = v + 1
    r = ref(a, b, S, cz, 128, 112); m = {}
    for k in range(4):
        u, n = np.unique(im[r == k], return_counts=True); m[k] = u[np.argmax(n)] if len(n) else -1
    vis = [k for k in range(1, 4) if (r == k).sum() > 60]; assert len(set(m[k] for k in vis) | {0}) == len(vis) + 1 or '-v' in sys.argv, ('faces not told apart', m, vis)
    if '-v' in sys.argv and f == 0: G = lambda a: (d.ram[a] ^ 0x8000) - 0x8000; print('corners', V0, 'edges', E0)
    bad.append(np.mean(im != np.vectorize(m.get)(r))*100); worst = max(worst, max(per)); mean.append(np.mean(per)); ims.append((im, setup, m))
print("setup", setup, "worst line", worst, "mean", round(np.mean(mean)), "| pixels unlike the exact picture %:", [round(b, 2) for b in bad])
out = []
for im, _, _ in ims[:6]:
    v = np.maximum(im-1, 0); out.append(np.stack([(v & 31)*8, (v >> 5 & 31)*8, (v >> 10 & 31)*8], -1).astype(np.uint8))
Image.fromarray(np.concatenate(out[:3], 1) if len(out) < 6 else np.concatenate([np.concatenate(out[:3], 1), np.concatenate(out[3:6], 1)])).save(O/"box.png")
