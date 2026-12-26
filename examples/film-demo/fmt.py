"""The film format, exactly as the chip works it out (integers only)."""
import numpy as np
BW, BH = 20, 12
b = np.array([[np.cos((2*x+1)*u*np.pi/16)*(np.sqrt(.125) if u == 0 else .5) for x in range(8)] for u in range(8)])   # b[u][x]
L1 = np.round(b*65536).astype(int)                       # coefficient (1/256 level) -> 1/512 level
L2 = np.round(b*1024).astype(int)                        # -> 1/16 level
BAY = np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]])
DI = np.tile(np.round(8 + (BAY-7.5)*.8).astype(int), (1, 2))   # dither, 4 rows of 8
DI8 = DI + np.where(np.arange(8) < 4, 4, 0)              # + what the cut-off products lose: e+o loses, e-o does not
DI4 = DI + np.where(np.arange(8) < 4, 2, 0)
P = [0, 2, 1, 3, 4, 6, 5, 7]                             # the order the chip keeps and adds the frequencies in
zz = sorted(range(64), key=lambda i: (i//8+i % 8, i % 8 if (i//8+i % 8) % 2 else i//8))   # position -> v*8+u
z4 = [i for i in zz if i % 8 < 4 and i//8 < 4]; z8 = list(zz)
base = (1+np.add.outer(np.arange(8), np.arange(8))*.22); base[0, 0] = .7
def steps(q):                                            # q in levels: W so that level*W*2 is the coefficient in 1/256
    return np.clip(np.round(base*q*128), 4, 16000).astype(int)
def m(k, l): return (k*l) >> 15
def idct(F, four=False):
    """F [n][v][u] in 1/256 level -> levels, before the clamp: index in 1/16"""
    n = 4 if four else 8; F = F[:, :n, :n]; v1 = np.zeros((len(F), 8, n), int)
    for y in range(4):                                   # the chip adds even and odd halves and mirrors them
        t = m(F, L1[None, :n, y, None]); e = t[:, 0::2].sum(1); o = t[:, 1::2].sum(1); v1[:, y] = e+o; v1[:, 7-y] = e-o
    out = np.zeros((len(F), 8, 8), int); D = DI4 if four else DI8
    for x in range(4):
        t = m(v1, L2[None, None, :n, x]); e = t[:, :, 0::2].sum(2); o = t[:, :, 1::2].sum(2)
        out[:, :, x] = e+o + np.tile(D[:, x], 2); out[:, :, 7-x] = e-o + np.tile(D[:, 7-x], 2)
    return out, v1
def level(i): return np.clip(i >> 4, 0, 15)
# the chip starts both halves from tables, so a pixel and its mirror need offsets that are both odd or both even
for _d in (DI8, DI4):
    for _y in range(4):
        for _x in range(4):
            if (_d[_y, _x] + _d[_y, 7-_x]) & 1: _d[_y, 7-_x] += 1 if _y & 1 else -1
