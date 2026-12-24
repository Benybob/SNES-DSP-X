"""Build version 2 of Wolfenstein from your own copy of Wolfenstein 3-D (SNES, USA).

    python make_wolf3d.py "your rom.sfc"

writes DSPXWLV2.sfc, DSPXWLV2.BIN and DSPXWLV2 (Mesen).sfc to build/dspx.
It needs the rest of this repository and Python 3.11.

No game data is stored here. The darker textures and sprites, the 64 x 64 textures, the ready-made
wall columns and one table of the chip program are computed from the ROM you supply. Then
wolf3d-v2.bps adds the new code on top.
"""
import hashlib, os, sys, zlib

BASE_SHA1 = "88fe872eb984af84f8ca7633ef5bd3904a2baeb4"   # 1,048,576 bytes, no copier header
OUT_SHA1 = "a2869b84801cec2f8f1c2221dc8f5575895c2003"
CHIP_SHA1 = "5fa0c4d83942592f15367465d69b52057bd1b1d8"

SKY = 0x7E                      # colour number set aside for ceiling and floor
NS = 8
def light(k):                   # 1 near, LOW far
    LOW = 0.42; t = min(max((k-3)/(38-3), 0), 1)
    return LOW + (1-LOW) * t**0.6
LV = [1, .92, .84, .76, .68, .60, .51, .42]
def level(k): return min(range(NS), key=lambda s: abs(LV[s]-light(k)))

def near(c, hue=None):
    def e(i):
        p = pal[i]; dr,dg,db = c[0]-p[0], c[1]-p[1], c[2]-p[2]
        l = .3*dr+.59*dg+.11*db
        # keep the hue: warm-to-cold slips show more than a small brightness error
        return 2*l*l + dr*dr + dg*dg + 1.3*db*db + 1.2*((dr-dg)**2 + (dg-db)**2 + (dr-db)**2)
    return min(OK, key=e)

def table(f):
    t = [0]*256
    for i in range(256):
        if f == 1: t[i] = {0x7E:0x3E, 0x7F:0x3F}.get(i, i)
        else: t[i] = 0 if i == 0 else near(tuple(x*f for x in pal[i]))
    return t


def yd(a, b):
    r,g,l = a[0]-b[0], a[1]-b[1], a[2]-b[2]; return abs(.3*r+.59*g+.11*l)*1.6 + (abs(r-g)+abs(g-l))*.25
def mix(*cw):
    s = sum(w for _, w in cw); return tuple(sum(c[i]*w for c, w in cw)/s for i in range(3))
_c = {}
def q(c):
    k = tuple(round(x*2) for x in c)
    if k not in _c: _c[k] = near(tuple(x/2 for x in k))
    return _c[k]
def double(t, n=32, wrap=True):
    """t: n*n palette numbers, row major -> 2n*2n"""
    g = lambda x, y: P[t[(y % n)*n + (x % n)]] if wrap else P[t[min(max(y,0),n-1)*n + min(max(x,0),n-1)]]
    o = bytearray(4*n*n)
    for y in range(n):
        for x in range(n):
            e = g(x, y)
            for sx, sy in ((-1,-1),(1,-1),(-1,1),(1,1)):
                h, v, d = g(x+sx, y), g(x, y+sy), g(x+sx, y+sy)
                h2, v2 = g(x-sx, y), g(x, y-sy); ah, av = g(x-sx, y+sy), g(x+sx, y-sy)
                # an edge runs across this corner when its two neighbours agree and differ from the middle
                along = yd(h, v) + .5*yd(ah, e)*0 ; across = yd(e, d) + .5*(yd(e, h) + yd(e, v))
                if along < 1.6 and across > 5: c = mix((e, 1), (mix((h,1),(v,1)), 2.2))
                else:
                    wh = 1/(1+yd(e,h)*.9); wv = 1/(1+yd(e,v)*.9); wd = 1/(1+yd(e,d)*1.1)
                    c = mix((e, 2.2), (h, .8*wh), (v, .8*wv), (d, .35*wd))
                    if yd(e, c) < .3: c = e
                o[(2*y+(sy>0))*2*n + 2*x+(sx>0)] = q(c)
    return bytes(o)

def walk(b, p):
    B = b << 16; W = lambda a: d[B|a&0xffff] | d[B|(a+1)&0xffff] << 8
    n = (W(p)-p)//2
    if not 1 <= n <= 64 or W(p) < p: return None
    px, st = set(), set(range(p, p+2*n))
    for c in range(n):
        q = W(p+2*c); k = 0
        while True:
            s = W(q); st.update((q, q+1))
            if s & 0x8000: break
            e, o = W(q+2), W(q+4); k += 1
            if e > 128 or s > e or k > 20 or (s|e) & 1 or q > 0xFFF0: return None
            r = range(o+s//2, o+e//2)
            if r and (r[0] < 0 or r[-1] > 0xFFFF): return None
            px.update(r); st.update(range(q, q+6)); q += 6
    return (px, st) if len(px) > 20 and n >= 3 else None
def pixels():
    out = {}; heads = {}
    for b in range(3, 8):
        px, st = set(), set(); p = 0; heads[b] = []
        while p < 0xFF00:
            r = None if p in st else walk(b, p)
            if r and not (r[0] & st) and not (r[1] & px): px |= r[0]; st |= r[1]; heads[b].append(p)
            p += 1
        assert not px & st; out[b] = px
    return out, heads



# Wall columns already scaled and shaded, for the console to copy by DMA. TIERS: ranges of half height.
# READY: the textures stored for each range. The first range has all 64.
TIERS = [(1, 8), (9, 16), (17, 24), (25, 32), (33, 40), (41, 47)]
READY = [" ".join(map(str, range(64))),
    "0 1 2 4 5 6 7 8 9 10 11 14 16 17 21 22 23 24 25 34 36 37 38 39 40 42 43 49 56 57 59 63",
    "0 1 5 8 9 14 16 17 32 36 37 43 49 56 57 59 63",
    "0 1 16 36 59 63",
    "0 1 59 63",
    "0 1 5 7 16 59 63",
]

def scalers(d):
    """texture row of every pixel and the light level, by half height, read from the game's own scalers"""
    rows, lev, first = {}, {}, {}
    for h in range(1, 48):
        a = (d[0x10000+2*h] | d[0x10001+2*h] << 8)+1 & 0xFFFF; p = 0x10000+a; r = []
        while d[p] != 0x60:
            if d[p] == 0xB9: v = d[p+1]; p += 3
            else: r.append(v); p += 2
        j = first.setdefault(a, h) if h >= 40 else h
        rows[h] = r; lev[h] = lev[j] if j != h else level(h)
    rep = {h: next(k for k in range(1, h+1) if rows[k] == rows[h] and lev[k] == lev[h]) for h in rows}
    return rows, lev, [[h for h in range(a, b+1) if rep[h] == h] for a, b in TIERS], rep

def chip_tables(d):
    """where each height lies in a stored column, and how long a stored column is; the chip program needs both"""
    rows, _, sizes, rep = scalers(d)
    ofs = [0]+[sum(len(rows[k]) for k in sizes[(h-1)//8] if k < rep[h]) for h in range(1, 48)]
    return ofs, [sum(len(rows[h]) for h in s) for s in sizes]

def art(d):
    """the original megabyte plus three more, holding only textures and sprites made from it"""
    TAB = [bytes(table(f)) for f in LV]
    rom = bytearray(d) + bytearray(0x300000)
    def put(bank, off, b): o = (bank-0xC0)*0x10000+off; rom[o:o+len(b)] = b
    for t in range(64):                           # near walls, 64 x 64
        c = d[0x20000+t*1024:0x20400+t*1024]
        u = double(bytes(c[x*32+y] for y in range(32) for x in range(32)))
        put(0xE8+(t >> 4), (t & 15) << 12, bytes(u[y*64+x] for x in range(64) for y in range(64)).translate(TAB[0]))
    px, _ = pixels()
    for n, f in enumerate((.87, .74, .60, .46)):  # sprites in four darker copies
        tab = bytes(table(f))
        for b in range(3, 8):
            src = bytearray(d[b<<16:(b+1)<<16])
            for o in px[b]: src[o] = tab[src[o]]
            put(0xEC+5*n+b-3, 0, src)
    for b in px:                                  # colours $7E and $7F are set aside for the gradient
        for o in px[b]:
            if d[b<<16|o] in (0x7E, 0x7F): rom[b<<16|o] -= 0x40
    rows, lev, sizes, _ = scalers(d)              # wall columns, biggest blocks first, in banks $D8 to $E7
    size = [32*sum(len(rows[h]) for h in s) for s in sizes]
    have = {(n, int(t)) for n, s in enumerate(READY) for t in s.split()}; room = [0x10000]*16
    for n, t in sorted(have, key=lambda x: (-size[x[0]], x)):
        b = next(b for b in range(16) if room[b] >= size[n]); o = 0x10000-room[b]; room[b] = room[b]-size[n] & ~31
        put(0xD8+b, o, b"".join(bytes(d[0x20000+t*1024+c*32+r] for r in rows[h]).translate(TAB[lev[h]]) for c in range(32) for h in sizes[n]))
    raw = sorted({(t, lev[h]) for n in range(6) for t in range(64) if (n, t) not in have for h in range(TIERS[n][0], TIERS[n][1]+1)})
    free = [(0xD7, a) for a in range(D7, 0x10000, 1024)] + [(0xD8+b, 0x10000-(room[b] & ~1023)+i*1024) for b in range(16) for i in range(room[b]//1024)]
    for (t, l), (b, o) in zip(raw, free): put(b, o, d[0x20000+t*1024:0x20400+t*1024].translate(TAB[l]))
    return bytes(rom)
D7 = 0xB800                                     # end of the code in bank $D7

def bps(P, S):
    if zlib.crc32(P[:-4]) != int.from_bytes(P[-4:], "little"): raise SystemExit("the patch file is damaged")
    q = 4; o = bytearray(); so = to = 0
    def num():
        nonlocal q
        v = 0; s = 1
        while True:
            x = P[q]; q += 1; v += (x & 0x7F)*s
            if x & 0x80: return v
            s <<= 7; v += s
    num(); num(); m = num(); q += m
    while q < len(P)-12:
        v = num(); n = (v >> 2)+1; c = v & 3
        if c == 0: o += S[len(o):len(o)+n]
        elif c == 1: o += P[q:q+n]; q += n
        else:
            r = num(); r = -(r >> 1) if r & 1 else r >> 1
            if c == 2: so += r; o += S[so:so+n]; so += n
            else:
                to += r
                for _ in range(n): o.append(o[to]); to += 1
    return bytes(o)

if __name__ == "__main__":
    if len(sys.argv) != 2: raise SystemExit(__doc__)
    d = open(sys.argv[1], "rb").read()
    if len(d) % 1024 == 512: d = d[512:]          # copier header
    if hashlib.sha1(d).hexdigest() != BASE_SHA1: raise SystemExit("this is not the expected ROM (SHA-1 differs)")
    pal = [(v & 31, v >> 5 & 31, v >> 10 & 31) for v in (d[0xA3B54+2*i] | d[0xA3B55+2*i] << 8 for i in range(256))]
    P = pal
    OK = [i for i in range(1, 256) if i not in (0x7E, 0x7F) and pal.index(pal[i]) == i]
    here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(os.path.dirname(here))
    out = bps(open(os.path.join(here, "wolf3d-v2.bps"), "rb").read(), art(d))
    if hashlib.sha1(out).hexdigest() != OUT_SHA1: raise SystemExit("the result is wrong; nothing was written")
    sys.path.insert(0, os.path.join(here, "chip"))
    import gen_chip
    to = os.path.join(root, "build", "dspx"); os.makedirs(to, exist_ok=True)
    chip = gen_chip.build(d, chip_tables(d), root, os.path.join(root, "build", "wolf3d-v2"))
    if hashlib.sha1(chip).hexdigest() != CHIP_SHA1: raise SystemExit("the chip program is wrong; nothing was written")
    for name, b in (("DSPXWLV2.sfc", out), ("DSPXWLV2.BIN", chip), ("DSPXWLV2 (Mesen).sfc", out+chip)):
        open(os.path.join(to, name), "wb").write(b); print("wrote", os.path.join(to, name), len(b), "bytes")
