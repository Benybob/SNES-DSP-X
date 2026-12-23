"""All pictures of the demo, drawn by this script. Returns SNES tiles, maps and colours."""
import math, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from kit import KIT
from snes import font as kfont
def c15(c): r, g, b = [max(0, min(31, int(round(v)))) for v in c]; return r | g << 5 | b << 10
def bits(t, bpp):
    b = bytearray()
    for a in range(0, bpp, 2):
        for row in t:
            for p in (a, a+1): b.append(sum(((int(v) >> p) & 1) << (7-i) for i, v in enumerate(row)))
    return bytes(b)
def cut(pic, bpp, pals=None, base=0, prio=0):
    """indexed picture -> tiles, map; mirrored tiles are found too"""
    tiles, m, seen = [], [], {}
    for ty in range(28):
        for tx in range(32):
            t = pic[ty*8:ty*8+8, tx*8:tx*8+8]; hit = None
            for f, q in ((0, t), (1, t[:, ::-1]), (2, t[::-1]), (3, t[::-1, ::-1])):
                k = q.tobytes()
                if k in seen: hit = seen[k] | f << 14; break
            if hit is None: hit = seen[t.tobytes()] = len(tiles); tiles.append(bits(t, bpp))
            m.append(hit + base | ((pals[ty][tx] if pals is not None else 0) << 10) | prio)
    return b"".join(tiles), b"".join(v.to_bytes(2, "little") for v in map(int, m + [m[0]]*128))
def pal(cols, n=256): return b"".join(c15(c).to_bytes(2, "little") for c in list(cols) + [(0, 0, 0)]*(n-len(cols)))
def fnt(px, bold=True):
    for n in (("arialbd.ttf",) if bold else ("arial.ttf",)): return ImageFont.truetype("C:/Windows/Fonts/" + n, px)
FONT = [None]*64
def font_sprites():
    """64 letters as 4-bit sprites: colour 1 letter, colour 2 shadow"""
    out = []
    G = kfont
    for i in range(64):
        a = getattr(G, "_ART").get(chr(32+i)); a = bytes([0xC4, 0xC8, 0x10, 0x20, 0x4C, 0x8C, 0, 0]) if i == 5 else a; g = np.zeros((9, 9), np.uint8)
        if a is not None:
            m = np.array([[a[r] >> (7-c) & 1 for c in range(8)] for r in range(8)]); g[1:9, 1:9][m > 0] = 2; g[:8, :8][m > 0] = 1
        out.append(bits(g[:8, :8], 4))
    return out
def sheet(big):
    """512 sprite tiles: pictures below, letters from 256 on"""
    t = [bytes(32)]*512
    for i, b in enumerate(font_sprites()): t[256+i] = b
    for k, v in big.items(): t[k] = v
    return b"".join(t)
def put16(d, tile, a):
    for y in range(2):
        for x in range(2): d[tile + 16*y + x] = bits(a[y*8:y*8+8, x*8:x*8+8], 4)
HUD = [(0, 0, 0), (31, 31, 31), (2, 2, 5)] + [(0, 0, 0)]*13
def quant(img, n, seed=0):
    q = Image.fromarray(img.astype(np.uint8)).quantize(n, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE); p = np.array(q.getpalette()[:3*n] + [0]*(3*n-len(q.getpalette()[:3*n]))).reshape(-1, 3)/255*31
    return np.array(q), [tuple(v) for v in p]
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])/16 - .5

# ---------------------------------------------------------------- title cards: 4 colours a tile, colours by row
def card(no, title, lines, tint):
    big = Image.new("L", (256, 224)); d = ImageDraw.Draw(big); px = 40
    while d.textlength(title, font=fnt(px)) > 236: px -= 1
    d.text((128, 82), title, fill=255, font=fnt(px), anchor="mm"); T = np.array(big)
    sm = Image.new("L", (256, 224)); d = ImageDraw.Draw(sm); d.fontmode = "1"
    for i, l in enumerate(lines): d.text((128, 140 + 18*i), l, fill=255, font=fnt(13), anchor="mm")
    if no: d.text((128, 40), no, fill=255, font=fnt(13), anchor="mm")
    S = np.array(sm); pic = np.zeros((224, 256), np.uint8); pic[T > 90] = 1; pic[T > 190] = 2; pic[S > 0] = 3
    pic[114:116, 28:228] = 1
    rows = np.zeros((28, 32), int); cols = []
    for p in range(8): k = p/7; c = np.array(tint)*(1-k) + np.array((31, 31, 31))*k*.9; cols += [(1, 1, 3), c*.5, c, (24, 25, 28)]
    for ty in range(28): rows[ty] = max(0, min(7, 7 - (ty-7)*8//7)) if ty < 14 else 2
    g, m = cut(pic, 2, rows); return g, m, pal(cols)

# ---------------------------------------------------------------- solid 3D: letters behind the box, 4 colours a tile
def boxback():
    im = Image.new("L", (256, 224)); d = ImageDraw.Draw(im); d.text((128, 104), "DSP-X", fill=255, font=fnt(82), anchor="mm"); T = np.array(im); ed = np.array(im.filter(ImageFilter.MaxFilter(5)))
    pic = np.zeros((224, 256), np.uint8); yy, xx = np.mgrid[0:224, 0:256]
    for y in range(150, 224):                                           # a floor of lines running away
        z = 1500/(y-143); pic[y][np.abs(((np.arange(256)-128)*z/60 + 8) % 16 - 8) < z/75 + .15] = 1
    for k in range(1, 14): y = int(143 + 1500/(k*17+14)); pic[min(223, y)] = 1
    pic[ed > 120] = 2; pic[T > 120] = 3
    cols = [(0, 0, 0)]*96; rows = np.zeros((28, 32), int)
    for p in range(8):
        k = p/7; top = np.array((9, 24, 31))*(1-k) + np.array((28, 8, 26))*k; cols += [(0, 0, 0), (7*k+2, 3, 12+4*k), (3, 3, 7), top]
    for ty in range(28): rows[ty] = max(0, min(7, ty-8)) if ty < 18 else min(7, 1 + (ty-18)*3//4)
    g, m = cut(pic, 2, rows); cols[0] = (1, 1, 4); return g, m, cols

# ---------------------------------------------------------------- the sea at night (first made for ideas/beam)
def sea():
    rng = np.random.default_rng(4); pic = np.zeros((224, 256), np.uint8)
    for y in range(128): pic[y] = 1 + min(4, y//26)
    for _ in range(90): x, y = rng.integers(0, 256), rng.integers(0, 100); pic[y, x] = 13 if rng.random() < .6 else 14
    yy, xx = np.mgrid[0:224, 0:256]; pic[(xx-190)**2 + (yy-50)**2 < 17**2] = 14; pic[((xx-196)**2 + (yy-45)**2 < 13**2)] = 13
    for y in range(128, 224):
        for x in range(256):
            s = math.sin(x*.19635 + y*1.7) + math.sin(x*.09817 - y*.9) + math.sin(x*.0491+y*.1); pic[y, x] = 6 + min(3, max(0, int(1.4 + s*.75))) if y > 130 else 6
            e = abs(x-190); w = 5 + (y-128)*.28
            if e < w and math.sin(y*1.3 + e*.4) > .1: pic[y, x] = 14 if e < w*.5 else 13
    for y in range(62, 134): w = 6 + (y-62)//12; pic[y, 60-w:60+w] = 12 if ((y-62)//12) % 2 else 14
    pic[56:62, 50:71] = 10; pic[64:77, 55:66] = 15; pic[58:64, 52:69] = 15; pic[50:58, 54:67] = 10
    for y in range(118, 140): pic[y, max(0, 60-26-(y-118)*2):60+26+(y-118)*2] = 10
    P = [(0, 0, 0), (1, 1, 6), (2, 2, 8), (3, 3, 10), (5, 4, 12), (8, 6, 14), (1, 4, 9), (1, 6, 12), (2, 9, 15), (5, 13, 18), (4, 3, 4), (9, 6, 4), (22, 3, 3), (20, 20, 22), (29, 28, 22), (31, 30, 12)]
    return *cut(pic, 4), P

# ---------------------------------------------------------------- balls: stars and a cloud of dust
def noise(h, w, f, rng):
    a = np.zeros((h, w)); 
    for o in range(4):
        n = f << o; g = rng.random((n+1, n+1)); g[-1] = g[0]; g[:, -1] = g[:, 0]; y, x = np.mgrid[0:h, 0:w]; y = y/h*n; x = x/w*n; i, j = y.astype(int), x.astype(int); u, v = y-i, x-j; u = u*u*(3-2*u); v = v*v*(3-2*v)
        a += (g[i, j]*(1-u)*(1-v) + g[i+1, j]*u*(1-v) + g[i, j+1]*(1-u)*v + g[i+1, j+1]*u*v)/2**o
    return a/1.875
def space():
    rng = np.random.default_rng(8); n = noise(224, 256, 3, rng); m = noise(224, 256, 2, rng); yy, xx = np.mgrid[0:224, 0:256]
    v = np.clip((n - .45)*3.2, 0, 1)*np.clip(1.2 - np.hypot(xx-128, (yy-104)*1.2)/170, 0, 1); lv = np.clip(np.round(v*9 + np.tile(BAYER, (56, 64))*.9), 0, 9).astype(int); pic = (1 + lv).astype(np.uint8)
    for _ in range(170): pic[rng.integers(0, 224), rng.integers(0, 256)] = rng.choice([11, 12, 13])
    P = [(0, 0, 0)] + [np.array((1, 1, 4)) + np.array((13, 4, 17))*(i/9)**1.2 for i in range(10)] + [(12, 12, 16), (20, 20, 26), (31, 31, 31), (0, 0, 0), (0, 0, 0)]
    return *cut(pic, 4), P
def ball():
    yy, xx = np.mgrid[0:16, 0:16] - 7.5; r = np.hypot(yy, xx)/7.7; z = np.sqrt(np.clip(1-r*r, 0, 1)); l = np.clip(-xx/7.7*.45 - yy/7.7*.6 + z*.66, 0, 1); a = np.where(r < 1, 1 + np.clip(np.round(l*12), 0, 12), 0); a[(r < 1) & (l > .97)] = 14
    d = {}; put16(d, 0, a.astype(np.uint8)); ps = []
    for k, c in enumerate(((31, 25, 6), (31, 14, 5), (24, 6, 10), (13, 4, 14))): ps.append([(0, 0, 0)] + [np.array(c)*(.18 + .82*i/12) for i in range(13)] + [(31, 31, 31) if k < 2 else np.array(c)*1.3, (0, 0, 0)])
    return d, ps

# ---------------------------------------------------------------- the flag, its castle and a late sky
def flagart():
    W, Hh = 128, 64; im = Image.new("RGB", (W*4, Hh*4), (225, 40, 45)); d = ImageDraw.Draw(im); d.rectangle((0, 21*4, W*4, 43*4), fill=(245, 245, 240)); d.rectangle((0, 43*4, W*4, Hh*4), fill=(40, 70, 190)); d.ellipse((64*4-25*4, 32*4-25*4, 64*4+25*4, 32*4+25*4), fill=(250, 200, 40)); d.ellipse((64*4-21*4, 32*4-21*4, 64*4+21*4, 32*4+21*4), fill=(30, 40, 90)); d.text((64*4, 32*4), "DX", fill=(255, 255, 255), font=fnt(112), anchor="mm")
    q, P = quant(np.array(im.resize((W, Hh), Image.LANCZOS)), 15); q = q + 1; t = {}
    for r in range(4):
        for c in range(8): put16(t, r*32 + c*2, q[r*16:r*16+16, c*16:c*16+16])
    ps = [[(0, 0, 0)] + [np.array(p)*f + g for p in P] for f, g in ((1.18, 2), (1.08, .5), (.95, 0), (.76, 0), (.58, 0), (.45, 0))]; return t, ps
def castle():
    rng = np.random.default_rng(2); yy, xx = np.mgrid[0:224, 0:256]; v = yy/170*8 + np.tile(BAYER, (56, 64))*.95; pic = 1 + np.clip(np.round(v), 0, 8).astype(np.uint8)
    n = noise(224, 256, 4, rng); pic[(n > .62) & (yy < 90)] += 1
    for h0, amp, f, c, ph in ((150, 14, .024, 10, 1), (172, 11, .04, 11, 3), (196, 7, .03, 12, 5)):
        e = h0 + amp*np.sin(xx*f + ph) + amp*.4*np.sin(xx*f*2.7 + ph*2); pic[yy > e] = c
    pic[106:224, 14:46] = 13; pic[98:106, 10:50] = 13
    for x in range(10, 50, 8): pic[92:98, x:x+4] = 13
    for y in range(110, 224, 8): pic[y, 14:46] = 14; o = 4 if (y//8) % 2 else 0; pic[y:y+8, 14+o:46:8] = 14
    pic[126:140, 27:33] = 15; pic[30:98, 31:33] = 15; pic[27:31, 30:34] = 9
    P = [(0, 0, 0)] + [np.array((5, 8, 20))*(1-i/8) + np.array((31, 19, 11))*(i/8) for i in range(9)] + [(13, 9, 14), (8, 7, 11), (4, 5, 7), (11, 10, 12), (7, 6, 8), (3, 2, 4)]
    return *cut(pic, 4), P

# ---------------------------------------------------------------- the land under the hills: 1024 x 1024 pixels from at most 256 tiles
def land():
    rng = np.random.default_rng(11); N = 128; tiles, seen = [], {}; WA, SA, GR, FO = range(4)
    P = [(0, 0, 0)]; 
    def ramp(a, b, n): i = len(P); P.extend(np.array(a)*(1-k/(n-1)) + np.array(b)*k/(n-1) for k in range(n)); return i, n
    R_ = [ramp((1, 5, 14), (3, 10, 20), 5), ramp((20, 17, 8), (25, 22, 12), 4), ramp((4, 13, 3), (8, 19, 5), 6), ramp((1, 6, 2), (4, 12, 3), 6)]
    F_ = [ramp((17, 15, 3), (23, 20, 5), 4), ramp((9, 6, 3), (14, 9, 4), 4), ramp((6, 16, 3), (12, 22, 5), 4), ramp((13, 9, 14), (18, 13, 19), 4)]
    ROAD = ramp((9, 9, 9), (12, 12, 12), 3); WHITE = ramp((22, 22, 22), (24, 24, 24), 2); ROOF = ramp((15, 4, 3), (24, 8, 5), 4)
    def add(t):
        k = t.astype(np.uint8).tobytes()
        if k not in seen: seen[k] = len(tiles); tiles.append(k)
        return seen[k]
    add(np.zeros((8, 8)))
    tex = [rng.random((8, 8)) for _ in range(4)]
    def fill(r, v, k): return r[0] + np.clip((v*.45 + tex[k]*.55)*r[1], 0, r[1]-1).astype(int)
    h = noise(N, N, 4, rng); h = (h - h.min())/(h.max()-h.min()); lev = np.digitize(h, [.33, .37, .66])
    for _ in range(9):                                                   # corners in one tile at most one step apart
        for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
            o = np.roll(lev, (dy, dx), (0, 1)); lev = np.minimum(lev, o+1); q = np.roll(lev, (-dy, -dx), (0, 1)); lev = np.minimum(lev, q+1)
    M = np.zeros((N, N), int); y8, x8 = (np.mgrid[0:8, 0:8] + .5)/8
    pure = np.zeros((N, N), int)
    for y in range(N):
        for x in range(N):
            c = [lev[y, x], lev[y, (x+1) % N], lev[(y+1) % N, x], lev[(y+1) % N, (x+1) % N]]; lo, hi = min(c), max(c); k = (x + y*2) % 4 if lo == hi else 0
            t = fill(R_[lo], .5, k)
            if hi > lo:
                f = [(v == hi)*1. for v in c]; s = f[0]*(1-y8)*(1-x8) + f[1]*(1-y8)*x8 + f[2]*y8*(1-x8) + f[3]*y8*x8 + (tex[1]-.5)*.12; t = np.where(s > .5, fill(R_[hi], .5, 0), t)
                if lo == SA and False: pass
            pure[y, x] = lo if lo == hi else -1; M[y, x] = add(t)
    for _ in range(170):                                                 # fields with furrows
        w, hh = rng.integers(3, 8), rng.integers(3, 7); x, y = rng.integers(0, N-w), rng.integers(0, N-hh)
        if (pure[y:y+hh, x:x+w] != GR).any(): continue
        k = rng.integers(0, 4); r = F_[k]; o = rng.integers(0, 2); s = np.mgrid[0:8, 0:8][o] % 4 < 2; t = add(r[0] + np.where(s, 1, 2) + (tex[0] > .75)); M[y:y+hh, x:x+w] = t; pure[y:y+hh, x:x+w] = 9
    a = np.arange(8); line = lambda q: ((q > 0) & (q < 7))
    v = ROAD[0] + (tex[2]*3).astype(int); vv = v.copy(); vv[:, 0] = WHITE[0]; vv[:, 7] = WHITE[0]; vd = vv.copy(); vd[2:6, 3:5] = WHITE[0]+1; hd = vd.T; X = add(v); V, Hz = add(vd), add(hd)
    for c in (30, 94): M[:, c] = V; M[:, c+1] = V if False else M[:, c+1]
    for c in (18, 82): M[c, :] = Hz
    for r in (18, 82):
        for c in (30, 94): M[r, c] = X
    for r in (18, 82): pure[r] = 8
    for c in (30, 94): pure[:, c] = 8
    ho = np.full((16, 16), -1); ho[2:13, 1:15] = ROOF[0]+2; ho[2:7, 1:15] = ROOF[0]+3; ho[7, 1:15] = ROOF[0]; ho[13:15, 2:16] = R_[FO][0]; ho[4:6, 11:13] = WHITE[0]; g = np.tile(fill(R_[GR], .5, 0), (2, 2)); ho = np.where(ho < 0, g, ho); H4 = [add(ho[i:i+8, j:j+8]) for i in (0, 8) for j in (0, 8)]
    n = 0
    for _ in range(4000):
        x, y = rng.integers(0, N-1), rng.integers(0, N-1)
        near = any(abs(y-r) < 5 for r in (18, 82)) or any(abs(x-c) < 5 for c in (30, 94))
        if near and (pure[y:y+2, x:x+2] == GR).all() and n < 70: M[y:y+2, x:x+2] = np.array(H4).reshape(2, 2); pure[y:y+2, x:x+2] = 7; n += 1
    tr = fill(R_[GR], .5, 0); rr = np.hypot(y8-.5, x8-.45); tr = np.where(rr < .38, R_[FO][0] + np.clip(5 - (rr*9 + (x8+y8)*1.6), 0, 5).astype(int), tr); T = add(tr)
    for y in range(N):
        for x in range(N):
            if pure[y, x] == GR and rng.random() < .1: M[y, x] = T
    M[0, 0] = 0; assert len(tiles) <= 256 and len(P) <= 112, (len(tiles), len(P)); print("land:", len(tiles), "tiles,", len(P), "colours,", n, "houses")
    out = bytearray()
    ts = b"".join(tiles).ljust(16384, b"\0")
    for i in range(16384): out += bytes([M[i >> 7, i & 127], ts[i]])
    full = np.frombuffer(ts, np.uint8).reshape(256, 8, 8)[M].transpose(0, 2, 1, 3).reshape(1024, 1024)
    return bytes(out), P, full
def glider():
    """32 x 32, three banks; four times too big, then shrunk"""
    d = {}
    cols = [(0, 0, 0), (31, 31, 30), (25, 26, 28), (17, 18, 22), (28, 9, 6), (20, 5, 4), (8, 12, 20), (15, 22, 29), (6, 6, 9)] + [(0, 0, 0)]*7
    for k, a in enumerate((-.42, 0, .42)):
        im = Image.new("P", (256, 256)); w = ImageDraw.Draw(im); R2 = lambda pts: [((x*math.cos(a) - y*math.sin(a) + 16)*8, (x*math.sin(a) + y*math.cos(a) + 16)*8) for x, y in pts]
        w.polygon(R2([(-15, 1), (0, -1.6), (15, 1), (15, 2), (0, 2.6), (-15, 2)]), fill=1); w.polygon(R2([(-15, 1.6), (0, .8), (15, 1.6), (15, 2.2), (0, 2.8), (-15, 2.2)]), fill=3); w.polygon(R2([(-15, 1), (-11, .4), (-11, 2.2), (-15, 2.2)]), fill=4); w.polygon(R2([(15, 1), (11, .4), (11, 2.2), (15, 2.2)]), fill=4)
        w.polygon(R2([(-2.6, -2), (2.6, -2), (3.2, 2), (1.6, 5), (-1.6, 5), (-3.2, 2)]), fill=2); w.polygon(R2([(-3, 2), (3, 2), (1.6, 5), (-1.6, 5)]), fill=3); w.polygon(R2([(-1.8, -3), (1.8, -3), (2.2, 0), (-2.2, 0)]), fill=7); w.polygon(R2([(-.5, -8), (.5, -8), (.8, 0), (-.8, 0)]), fill=4); w.polygon(R2([(-5, -8), (5, -8), (5, -7), (-5, -7)]), fill=1)
        q = np.array(im).reshape(32, 8, 32, 8).transpose(0, 2, 1, 3).reshape(32, 32, 64); o = np.zeros((32, 32), np.uint8)
        for y in range(32):
            for x in range(32): u, n = np.unique(q[y, x], return_counts=True); o[y, x] = u[np.argmax(n)]
        for y in (0, 16):
            for x in (0, 16): put16(d, k*4 + x//8 + y//16*32, o[y:y+16, x:x+16])
    return d, [cols]
