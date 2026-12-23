"""Level and art loading. Two sources with the same result: the user's own DOOM1.WAD, or a test map made here.

Written from the public description of the map format. No code from any Doom source or port.
Coordinates in Level are map units. Art is palette indices, -1 = see-through.
"""
import struct, math
from dataclasses import dataclass, field
import numpy as np

SKY = "F_SKY1"


@dataclass
class Sector:
    floor: int
    ceil: int
    ffl: str
    cfl: str
    light: int
    special: int = 0
    tag: int = 0


@dataclass
class Side:
    xo: int
    yo: int
    up: str
    lo: str
    mid: str
    sec: int


@dataclass
class Line:
    v1: int
    v2: int
    flags: int
    special: int
    tag: int
    right: int
    left: int                   # -1 none


@dataclass
class Seg:
    v1: int
    v2: int
    line: int
    side: int                   # 0 = right side of the line
    off: float


@dataclass
class Level:
    name: str
    verts: list
    lines: list
    sides: list
    sectors: list
    segs: list
    ssecs: list                 # (count, first)
    nodes: list                 # (x, y, dx, dy, rightchild, leftchild); child & 0x8000 = subsector
    things: list                # x, y, angle, type, flags
    textures: dict = field(default_factory=dict)
    flats: dict = field(default_factory=dict)
    sprites: dict = field(default_factory=dict)
    palette: np.ndarray = None  # 256 x 3
    colormap: np.ndarray = None # 34 x 256
    blockmap: tuple = None
    reject: bytes = b""


# ---------------------------------------------------------------- WAD


class Wad:
    def __init__(self, path):
        self.d = open(path, "rb").read()
        kind, n, off = struct.unpack_from("<4sii", self.d, 0)
        assert kind in (b"IWAD", b"PWAD"), kind
        self.dir = []
        for i in range(n):
            p, s, name = struct.unpack_from("<ii8s", self.d, off + i * 16)
            self.dir.append((name.rstrip(b"\0").decode("latin1").upper(), p, s))
        self.index = {}
        for i, (nm, _, _) in enumerate(self.dir):
            self.index[nm] = i

    def at(self, i):
        _, p, s = self.dir[i]
        return self.d[p:p + s]

    def lump(self, name):
        return self.at(self.index[name.upper()])

    def picture(self, data):
        w, h, lo, to = struct.unpack_from("<hhhh", data, 0)
        img = np.full((h, w), -1, np.int16)
        for x in range(w):
            p = struct.unpack_from("<i", data, 8 + 4 * x)[0]
            while data[p] != 0xFF:
                top, n = data[p], data[p + 1]
                img[top:top + n, x] = np.frombuffer(data, np.uint8, n, p + 3)
                p += n + 4
        return img, lo, to


def load_wad(path, name="E1M1"):
    w = Wad(path)
    b = w.index[name]
    L = {w.dir[b + k][0]: w.at(b + k) for k in range(1, 11)}
    un = lambda f, d: list(struct.iter_unpack(f, d))
    s8 = lambda b: b.rstrip(b"\0").split(b"\0")[0].decode("latin1").upper()
    verts = [(float(x), float(y)) for x, y in un("<hh", L["VERTEXES"])]
    lines = [Line(a, b_, f, sp, tg, r, -1 if l == 0xFFFF else l) for a, b_, f, sp, tg, r, l in un("<HHHHHHH", L["LINEDEFS"])]
    sides = [Side(xo, yo, s8(u), s8(l), s8(m), sc) for xo, yo, u, l, m, sc in un("<hh8s8s8sH", L["SIDEDEFS"])]
    secs = [Sector(f, c, s8(ff), s8(cf), lt, sp, tg) for f, c, ff, cf, lt, sp, tg in un("<hh8s8shHH", L["SECTORS"])]
    segs = [Seg(a, b_, ln, sd, float(of)) for a, b_, an, ln, sd, of in un("<HHhHHh", L["SEGS"])]
    ssecs = un("<HH", L["SSECTORS"])
    nodes = [(n[0], n[1], n[2], n[3], n[12], n[13]) for n in un("<hhhh8hHH", L["NODES"])]
    things = un("<hhhHH", L["THINGS"])
    lv = Level(name, verts, lines, sides, secs, segs, ssecs, nodes, things)
    bm = L["BLOCKMAP"]
    lv.blockmap = struct.unpack("<%dH" % (len(bm) // 2), bm)
    lv.reject = L["REJECT"]
    lv.palette = np.frombuffer(w.lump("PLAYPAL")[:768], np.uint8).reshape(256, 3).copy()
    lv.colormap = np.frombuffer(w.lump("COLORMAP")[:34 * 256], np.uint8).reshape(34, 256).copy()
    pn = w.lump("PNAMES")
    pnames = [s8(pn[4 + 8 * i:12 + 8 * i]) for i in range(struct.unpack_from("<i", pn)[0])]
    pcache = {}
    for tl in ("TEXTURE1", "TEXTURE2"):
        if tl not in w.index:
            continue
        t = w.lump(tl)
        for o in struct.unpack_from("<%di" % struct.unpack_from("<i", t)[0], t, 4):
            nm, _, tw, th, _, np_ = struct.unpack_from("<8sihhih", t, o)
            img = np.full((th, tw), -1, np.int16)
            for k in range(np_):
                ox, oy, pi, _, _ = struct.unpack_from("<hhhhh", t, o + 22 + 10 * k)
                if pnames[pi] not in w.index:
                    continue
                if pi not in pcache:
                    pcache[pi] = w.picture(w.lump(pnames[pi]))[0]
                p = pcache[pi]
                y0, x0 = max(0, oy), max(0, ox)
                y1, x1 = min(th, oy + p.shape[0]), min(tw, ox + p.shape[1])
                if y1 > y0 and x1 > x0:
                    sub = p[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
                    dst = img[y0:y1, x0:x1]
                    dst[sub >= 0] = sub[sub >= 0]
            lv.textures.setdefault(s8(nm), img)
    fl = False
    sp = False
    for i, (nm, p, s) in enumerate(w.dir):
        if nm in ("F_START", "F1_START"): fl = True
        elif nm in ("F_END", "F1_END"): fl = False
        elif nm == "S_START": sp = True
        elif nm == "S_END": sp = False
        elif fl and s == 4096:
            lv.flats[nm] = np.frombuffer(w.at(i), np.uint8).reshape(64, 64).astype(np.int16)
        elif sp and s:
            lv.sprites[nm] = i
    lv.wad = w
    return lv


# ---------------------------------------------------------------- test map

def _test_palette():
    """16 hues with 16 shades each, colour 0 black. Own palette, nothing from the game."""
    hues = [(150, 150, 150), (170, 120, 80), (190, 90, 60), (120, 140, 90), (90, 130, 170), (200, 170, 90), (110, 90, 70),
            (80, 150, 80), (230, 60, 40), (90, 90, 200), (200, 140, 100), (140, 110, 150), (100, 110, 120), (240, 220, 120),
            (60, 170, 190), (170, 170, 140)]
    pal = np.zeros((256, 3), np.uint8)
    for h, c in enumerate(hues):
        for s in range(16):
            k = (s + 0.6) / 13.0
            pal[h * 16 + s] = [min(255, int(v * k)) for v in c]
    pal[0] = 0
    cm = np.zeros((34, 256), np.uint8)
    for l in range(34):
        for i in range(256):
            s = (i & 15) * (1 - min(l, 31) / 32)
            cm[l, i] = (i & 0xF0) | int(s)
    cm[:, 0] = 0
    return pal, cm


def _test_art():
    rng = np.random.default_rng(7)
    T, F = {}, {}
    n = lambda h, w, a: rng.integers(0, a, (h, w))
    y, x = np.mgrid[0:128, 0:128]
    # bricks, 16 high, 32 wide
    row = y // 16
    bx = (x + (row % 2) * 16) % 32
    br = np.where((y % 16 < 2) | (bx < 2), 0x23, 0x29 + ((row * 7 + (x + (row % 2) * 16) // 32 * 5) % 3))
    T["BRICK"] = (br + n(128, 128, 2)).astype(np.int16)
    pa = np.where((x % 64 < 2) | (y % 128 < 3), 0x03, 0x09)
    pa = np.where((x % 64 > 60) | (y % 128 > 124), 0x0D, pa)
    pa = np.where(((y - 40) % 128 < 8), 0x59, pa)
    pa = np.where((np.abs(y - 90) < 12) & (np.abs(x % 64 - 32) < 20), 0x05 + (y % 4 // 2) * 3, pa)
    T["PANEL"] = (pa + n(128, 128, 2) * (pa < 0x0C)).astype(np.int16)
    st = 0x68 + ((x // 3 + y // 5) % 3) + n(128, 128, 3)
    st = np.where((y % 32 < 2) | ((x + (y // 32) * 40) % 64 < 2), 0x63, st)
    T["STONE"] = st.astype(np.int16)
    d = np.where((x % 16 < 2), 0xC4, 0xC9)
    d = np.where((y % 128 > 100) & (y % 128 < 112), np.where(((x + y) // 8) % 2 == 0, 0xDB, 0x02), d)
    d = np.where(np.abs(x - 64) < 2, 0xC1, d)
    T["DOOR"] = d.astype(np.int16)
    s = np.where(y % 16 < 3, 0x1D, 0x16 + (y % 16) // 5) + n(128, 128, 2)
    T["STEP"] = s[:32].astype(np.int16)
    tk = np.where((x % 32 < 3) | (x % 32 > 28), 0x04, 0x0A) + (y % 8 == 0)
    T["TRACK"] = tk[:, :64].astype(np.int16)
    l = np.where((x % 32 > 8) & (x % 32 < 24) & (y % 64 > 8) & (y % 64 < 56), 0xDE, 0x64)
    T["LAMP"] = l[:, :64].astype(np.int16)
    yy, xx = np.mgrid[0:128, 0:256]
    hills = 78 + 14 * np.sin(xx * 2 * np.pi / 128) + 8 * np.sin(xx * 2 * np.pi / 64 + 1) + 3 * np.sin(xx * 2 * np.pi / 16)
    T["SKY1"] = np.where(yy > hills, 0x75 + (yy - hills > 6) * 1 + (xx + yy) % 2, 0x9E - np.clip(yy // 9, 0, 11)).astype(np.int16)
    for nm, base in (("GREY", 0x08), ("BROWN", 0x17), ("GREEN", 0x36), ("SAND", 0x59), ("DARK", 0x65), ("BLUE", 0x47), ("LIGHT", 0x0D)):
        F[nm] = (base + n(64, 64, 2)).astype(np.int16)
    F[SKY] = np.zeros((64, 64), np.int16)
    return T, F


def test_level():
    """Rooms at different heights: start hall, zigzag passage, stairs, door, lift, court with sky, pillars and a pit."""
    S = []
    P = []

    def sec(poly, f, c, ff, cf, light, wall, special=0, tag=0, up=None, lo="STEP"):
        S.append(Sector(f, c, ff, cf, light, special, tag))
        P.append((poly, wall, up or wall, lo))
        return len(S) - 1
    R = lambda x0, y0, x1, y1: [(x0, y0), (x0, y1), (x1, y1), (x1, y0)]      # clockwise: inside is on the right
    sec(R(0, 0, 512, 384), 0, 128, "GREY", "BROWN", 176, "PANEL")                          # 0 start hall
    sec(R(192, 128, 320, 256), -16, 144, "BLUE", "LIGHT", 224, "STONE", up="LAMP")         # 1 sunk floor in the hall
    sec(R(512, 128, 544, 256), 0, 112, "DARK", "DARK", 128, "TRACK")                       # 2 doorway
    sec(R(544, 128, 560, 256), 0, 0, "DARK", "DARK", 128, "TRACK", special=1, up="DOOR")   # 3 door
    sec(R(560, 128, 800, 256), 0, 112, "BROWN", "DARK", 112, "BRICK")                      # 4 passage
    sec([(672, 256), (608, 448), (736, 448), (800, 256)], 0, 112, "BROWN", "DARK", 144, "BRICK")
    sec([(608, 448), (704, 640), (832, 640), (736, 448)], 0, 128, "BROWN", "DARK", 96, "BRICK")
    for i in range(6):                                                                     # stairs up
        sec(R(704, 640 + 32 * i, 832, 672 + 32 * i), 16 * (i + 1), 160 + 16 * i, "GREY", "DARK", 128 + 12 * i, "STONE")
    sec(R(640, 832, 896, 1088), 96, 256, "SAND", "BROWN", 192, "PANEL")                    # 13 upper room
    sec(R(896, 896, 944, 1024), 96, 208, "DARK", "DARK", 144, "TRACK", special=2, tag=2)   # 14 lift
    sec([(944, 256), (944, 896), (944, 1024), (944, 1408), (2240, 1408), (2240, 512), (1984, 256)], -32, 320, "GREEN", SKY, 208, "STONE")   # 15 court
    sec(R(1200, 700, 1296, 796), 96, 320, "SAND", SKY, 208, "BRICK", lo="BRICK")           # pillars
    sec([(1600, 1000), (1536, 1064), (1600, 1128), (1664, 1064)], 64, 320, "SAND", SKY, 208, "BRICK", lo="BRICK")
    sec(R(1500, 420, 1820, 720), -96, 320, "BLUE", SKY, 176, "STONE", lo="STONE")          # pit
    sec(R(0, -320, 384, 0), 0, 96, "GREEN", "GREY", 96, "STONE")                           # south room, dark
    sec(R(128, -192, 256, -96), 40, 96, "SAND", "GREY", 96, "BRICK", lo="BRICK")           # table
    sec([(-256, 64), (-256, 320), (0, 320), (0, 64)], 24, 104, "BROWN", "LIGHT", 232, "PANEL")   # west alcove
    pts = sorted({p for poly, *_ in P for p in poly})
    verts = [(float(a), float(b)) for a, b in pts]
    vi = {p: i for i, p in enumerate(pts)}
    edges = {}
    for si, (poly, *_a) in enumerate(P):
        for a, b in zip(poly, poly[1:] + poly[:1]):
            on = [a, b]
            for p in pts:
                cr = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
                dt = (p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])
                if cr == 0 and 0 < dt < (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2:
                    on.append(p)
            on.sort(key=lambda p: (p[0] - a[0]) ** 2 + (p[1] - a[1]) ** 2)
            for c, d in zip(on, on[1:]):
                edges[(c, d)] = si

    def outer(si, a, b):
        """Sector around an island: the nearest other sector across this edge."""
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        nx, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L        # left of a->b
        q = (mx + nx * 2, my + ny * 2)
        best = None
        for sj, (poly, *_r) in enumerate(P):
            if sj == si:
                continue
            ins = False
            for c, d in zip(poly, poly[1:] + poly[:1]):
                if (c[1] > q[1]) != (d[1] > q[1]) and q[0] < (d[0] - c[0]) * (q[1] - c[1]) / (d[1] - c[1]) + c[0]:
                    ins = not ins
            if ins:
                area = abs(sum(c[0] * d[1] - c[1] * d[0] for c, d in zip(poly, poly[1:] + poly[:1])))
                if best is None or area < best[0]:
                    best = (area, sj)
        return -1 if best is None else best[1]
    lines, sides = [], []
    done = set()
    for (a, b), si in edges.items():
        if (a, b) in done:
            continue
        other = edges.get((b, a))
        if other is None:
            o = outer(si, a, b)
            other = o if o >= 0 else None
        done |= {(a, b), (b, a)}
        _, wall, up, lo = P[si]
        L = int(math.hypot(b[0] - a[0], b[1] - a[1]))
        if other is None:
            sides.append(Side(0, 0, "-", "-", wall, si))
            lines.append(Line(vi[a], vi[b], 1, 0, 0, len(sides) - 1, -1))
        else:
            sp = 0
            if S[si].special == 1 or S[other].special == 1:
                sp = 1
                if S[si].special == 1:          # front of the line must face away from the door
                    a, b, si, other = b, a, other, si
            if S[si].special == 2 or S[other].special == 2:
                sp = 88
            _, wall, up, lo = P[si]
            _, wall2, up2, lo2 = P[other]
            use_up = up2 if S[other].special == 1 else up
            sides.append(Side(0, 0, use_up, lo if S[other].special != 2 else "PANEL", "-", si))
            sides.append(Side(0, 0, up2, lo2, "-", other))
            lines.append(Line(vi[a], vi[b], 4, sp, 2 if sp == 88 else 0, len(sides) - 2, len(sides) - 1))
    for s in S:
        s.special = 0
    lv = Level("TEST", verts, lines, sides, S, [], [], [], [(64, 192, 0, 1, 7)])
    lv.textures, lv.flats = _test_art()
    lv.palette, lv.colormap = _test_palette()
    build_nodes(lv)
    build_blockmap(lv)
    return lv


def build_nodes(lv):
    segs = []
    V = lv.verts
    ids = {v: i for i, v in enumerate(V)}
    for i, l in enumerate(lv.lines):
        segs.append((l.v1, l.v2, i, 0, 0.0))
        if l.left >= 0:
            segs.append((l.v2, l.v1, i, 1, 0.0))

    def vid(p):
        p = (round(p[0] * 4) / 4, round(p[1] * 4) / 4)
        if p not in ids:
            ids[p] = len(V)
            V.append(p)
        return ids[p]

    def side(o, d, p):
        c = ((p[0] - o[0]) * d[1] - (p[1] - o[1]) * d[0]) / math.hypot(*d)
        return 0 if abs(c) < 0.6 else (1 if c > 0 else -1)      # + = right

    def cut(part, group):
        o = V[part[0]]
        d = (V[part[1]][0] - o[0], V[part[1]][1] - o[1])
        R, Lf, spl = [], [], 0
        for s in group:
            a, b = V[s[0]], V[s[1]]
            sa, sb = side(o, d, a), side(o, d, b)
            if sa == 0 and sb == 0:
                (R if (b[0] - a[0]) * d[0] + (b[1] - a[1]) * d[1] > 0 else Lf).append(s)
            elif sa >= 0 and sb >= 0:
                R.append(s)
            elif sa <= 0 and sb <= 0:
                Lf.append(s)
            else:
                spl += 1
                ca = (a[0] - o[0]) * d[1] - (a[1] - o[1]) * d[0]
                cb = (b[0] - o[0]) * d[1] - (b[1] - o[1]) * d[0]
                t = ca / (ca - cb)
                m = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                R_, L_ = (R, Lf) if sa > 0 else (Lf, R)
                R_.append((s[0], m, s[2], s[3], s[4]))
                L_.append((m, s[1], s[2], s[3], s[4] + math.hypot(m[0] - a[0], m[1] - a[1])))
        return o, d, R, Lf, spl

    def rec(group):
        best = None
        for part in group:
            o, d, R, Lf, spl = cut(part, group)
            if not Lf:
                continue
            axis = 0 if d[0] == 0 or d[1] == 0 else 3
            sc = spl * 6 + abs(len(R) - len(Lf)) + axis
            if best is None or sc < best[0]:
                best = (sc, o, d, R, Lf)
        if best is None:
            lv.ssecs.append((len(group), len(lv.segs)))
            for s in group:
                lv.segs.append(Seg(s[0], s[1], s[2], s[3], s[4]))
            return 0x8000 | (len(lv.ssecs) - 1)
        _, o, d, R, Lf = best
        fix = lambda g: [(vid(s[0]) if isinstance(s[0], tuple) else s[0], vid(s[1]) if isinstance(s[1], tuple) else s[1], *s[2:]) for s in g]
        r, l = rec(fix(R)), rec(fix(Lf))
        lv.nodes.append((int(o[0]), int(o[1]), int(d[0]), int(d[1]), r, l))
        return len(lv.nodes) - 1
    rec(segs)


def build_blockmap(lv):
    xs = [v[0] for v in lv.verts]
    ys = [v[1] for v in lv.verts]
    ox, oy = int(min(xs)) - 8, int(min(ys)) - 8
    w, h = (int(max(xs)) - ox) // 128 + 1, (int(max(ys)) - oy) // 128 + 1
    words = [ox & 0xFFFF, oy & 0xFFFF, w, h] + [0] * (w * h)
    for by in range(h):
        for bx in range(w):
            words[4 + by * w + bx] = len(words)
            words.append(0)
            x0, y0 = ox + bx * 128, oy + by * 128
            for i, l in enumerate(lv.lines):
                a, b = lv.verts[l.v1], lv.verts[l.v2]
                if max(a[0], b[0]) < x0 or min(a[0], b[0]) > x0 + 128 or max(a[1], b[1]) < y0 or min(a[1], b[1]) > y0 + 128:
                    continue
                c = [(b[0] - a[0]) * (py - a[1]) - (b[1] - a[1]) * (px - a[0]) for px in (x0, x0 + 128) for py in (y0, y0 + 128)]
                if min(c) <= 0 <= max(c):
                    words.append(i)
            words.append(0xFFFF)
    lv.blockmap = tuple(words)


def find_ssec(lv, x, y):
    n = len(lv.nodes) - 1
    if n < 0:
        return 0
    while not n & 0x8000:
        nx, ny, dx, dy, r, l = lv.nodes[n]
        n = r if (x - nx) * dy - (y - ny) * dx > 0 else l
    return n & 0x7FFF


if __name__ == "__main__":
    import sys
    lv = load_wad(sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else test_level()
    print(lv.name, "verts", len(lv.verts), "lines", len(lv.lines), "sectors", len(lv.sectors), "segs", len(lv.segs), "ssecs", len(lv.ssecs), "nodes", len(lv.nodes),
          "textures used", len({t for s in lv.sides for t in (s.up, s.lo, s.mid) if t != "-"}))
