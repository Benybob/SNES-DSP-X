"""Turn a Level into what the SNES engine uses. All numbers here are the ones the chip and the 65816 use."""
import math, sys, os, pickle, hashlib
from dataclasses import dataclass, field
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mapdata as md
from mapdata import SKY

W, H = 112, 72              # picture: columns, rows; each is 2 x 2 screen pixels
CX, CY = 56, 36
FX, FY = 56, 72             # focal lengths in columns and rows
RATIO = 1.11                # step between stored wall sizes
SQ = 2048                   # scale format: rows per map unit, 11 fraction bits
PAD = 6                     # spare rows per stored column: 3 above, 3 to 5 below; lengths are even
EYE = 41


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def mulM(a, b):
    """K*L on the chip: M, the high word of twice the product."""
    return (s16(a) * s16(b)) >> 15


# ------------------------------------------------ the stored sizes
def make_sizes(smin=0.0176, smax=0.96):
    n = math.ceil(math.log(smax / smin) / math.log(RATIO))
    lv = []
    A = B = 0.0
    for i in range(n + 1):
        s = smax * RATIO ** (i - n)
        S = round(s * SQ)
        need = 64 * (FX / FY) * s * 1.0            # columns 64 units cover on screen, face on
        sh = 1
        while sh < 5 and (64 >> (sh + 1)) >= need * 1.05:
            sh += 1
        cols = 64 >> sh
        a2 = math.ceil(A / 32)
        b8 = math.ceil(B / 8)
        lv.append(dict(S=S, sh=sh, cols=cols, Z=min(32767, round(FY * SQ * 8 / S)), A=a2, B=b8))
        A = (a2 * 32) + cols * S
        B = (b8 * 8) + cols * 8 + 8
    return lv


SIZES = make_sizes()
NS = len(SIZES)


SPLIT = next(i for i, l in enumerate(SIZES) if l["S"] > 0.5 * SQ)     # sizes from here on are the "near part" of a surface


def stride(V, i):
    return 2 * (mulM(V << 3, SIZES[i]["S"]) + 4)


def base(V, Wd, i):
    k = mulM(V << 6, SIZES[i]["A"]) + SIZES[i]["B"]
    return k * Wd // 8


def _end(V, Wd, i):
    return base(V, Wd, i) + (SIZES[i]["cols"] * Wd // 64) * stride(V, i)


def far_size(m):
    return _end(m.V, m.Wd, SPLIT - 1)


def near_size(m):
    if m.imax < SPLIT: return 0
    return _end(m.V2, m.Wd, m.imax) - base(m.V2, m.Wd, SPLIT)


def mat_size(m):
    return far_size(m) + near_size(m)


def check_sizes():
    for V in range(1, 512):
        for i in range(NS - 1):
            assert base(V, 64, i) + SIZES[i]["cols"] * stride(V, i) <= base(V, 64, i + 1), (V, i)


# scale -> size number, as the chip looks it up. Numbers from NS up are magnified sizes nobody stores.
NTOP = NS + math.ceil(math.log(13400 / SIZES[-1]["S"]) / math.log(RATIO)) + 1
ALLS = [l["S"] for l in SIZES] + [SIZES[-1]["S"] * RATIO ** (k + 1) for k in range(NTOP - NS)]
KMAX = NTOP - SPLIT                 # near columns: size wanted minus size stored, 1..KMAX


def nearest_size(S):
    return min(range(NTOP), key=lambda i: abs(math.log(max(S, 1) / ALLS[i])))


# One table word: size + 64 * a 9-bit guess of the distance K / S. Below 128 the distance is stored exactly.
KZ = 589824                          # rows per unit * 2048 * quarter units
RANGES = [(0, 640, 4, 0, 4096 * 2), (640, 5632, 32, 140, 1024), (5632, 32768, 256, 294, 128)]   # from, to, step, index = S / step + this, L that brings the guess back


def _tab():
    t = []
    for lo, hi, st, add, L in RANGES:
        for k in range(lo // st, hi // st):
            assert len(t) == k + add
            c = k * st + st // 2
            t.append(nearest_size(c) | (min(511, round(KZ / c * 512 / L - nearest_size(c) / 64)) if c >= 128 else 0) << 6)
    return t


TSIZE = _tab()
ZT = [min(32767, round(KZ / S)) for S in range(24, 128)]


def _look(S):
    S = max(S, 24)
    lo, hi, st, add, L = next(r for r in RANGES if S < r[1])
    e = TSIZE[S // st + add]
    if S < 128: return e & 63, ZT[S - 24]
    z = e * L >> 15
    n = (2 * S * z) & 0xFFFF                 # what is missing to K, as the low half of the product
    n = -n & 0xFFFF
    if n & 0x8000: n -= 65536
    return e & 63, z + (z * (n * 910 >> 15) >> 15)


LOOK = [_look(S) for S in range(32768)]


def size_of(S):
    return LOOK[S][0]


def zq(S):
    return LOOK[S][1]


def shade(L, z):
    """Which of the 32 dark maps for sector light class L (0-15) at distance z."""
    return max(0, min(31, int((15 - L) * 4 - min(47, 2560 / max(z, 1)) / 2)))


class Colours:
    def __init__(self, lv):
        self.pal = lv.palette.astype(np.float32)
        self.cm = lv.colormap
        g = (np.arange(32) * 8 + 4).astype(np.float32)
        r, gg, b = np.meshgrid(g, g, g, indexing="ij")
        q = np.stack([r, gg, b], -1).reshape(-1, 3)
        w = np.array([0.55, 0.8, 0.45], np.float32)
        out = np.zeros(len(q), np.uint8)
        P = self.pal * w
        for k in range(0, len(q), 4096):
            d = ((q[k:k + 4096, None, :] * w - P[None]) ** 2).sum(-1)
            d[:, 0] = 1e9
            out[k:k + 4096] = d.argmin(1)
        self.lut = out.reshape(32, 32, 32)

    def near(self, rgb):
        q = np.clip(rgb, 0, 255).astype(np.int32) >> 3
        return self.lut[q[..., 0], q[..., 1], q[..., 2]]


def box(img, h, w, y0, y1):
    """Area average of img (float h0 x w0 x 3) rows y0..y1 to h x w, rows clamped at the ends."""
    H0, W0 = img.shape[:2]
    c = np.concatenate([np.zeros((1, W0, 3), np.float32), np.cumsum(img, 0, dtype=np.float64).astype(np.float64)], 0)
    e = np.linspace(y0, y1, h + 1)
    lo, hi = e[:-1].copy(), e[1:].copy()
    small = hi - lo < 1
    mid = (lo + hi) / 2
    lo[small], hi[small] = np.floor(mid[small]), np.floor(mid[small]) + 1
    lo2 = np.clip(lo, 0, H0 - 1)
    hi2 = np.clip(hi, 1, H0)
    hi2 = np.maximum(hi2, lo2 + 0.01)

    def at(p):
        k = np.minimum(p.astype(int), H0 - 1)
        f = (p - k)[:, None, None]
        return c[k] * (1 - f) + c[k + 1] * f
    rows = (at(hi2) - at(lo2)) / (hi2 - lo2)[:, None, None]
    return rows.reshape(h, w, W0 // w, 3).mean(2) if w < W0 else rows


# ------------------------------------------------ surfaces
@dataclass
class Mat:
    tex: str
    L: int
    top: int                    # texture row at the top edge (may pass the texture height: it repeats)
    V: int                      # map units covered downwards
    Wd: int                     # repeat width: 32, 64, 128 or 256
    imax: int = NS - 1
    cut: int = 0                # units left out above and below in the near part
    V2: int = 0                 # units covered by the near part
    far: int = 0                # ROM addresses of the two parts
    near: int = 0


@dataclass
class Piece:
    """One wall part of a seg."""
    mat: int
    ref: str                    # what its top edge is tied to: 'abs' or a height name
    k: int                      # material top = ref + k (or the world height itself)


@dataclass
class SegRec:
    x1: int; y1: int; x2: int; y2: int      # quarter units
    dx: int; dy: int                        # direction, 32767 = 1
    u: int                                  # texture position at the first end, quarter units
    front: int; back: int
    mid: Piece = None; up: Piece = None; lo: Piece = None
    sky: bool = False                       # both ceilings are sky: do not draw the step between them
    line: int = 0
    side: int = 0


DYN_DOOR = {1, 26, 27, 28, 31, 32, 33, 34, 46, 61, 63, 103, 109, 117, 118, 2, 4, 16, 29, 42, 50, 75, 76, 86, 90, 105, 106, 107, 108, 110, 111, 112, 113, 114, 115, 116, 133, 134, 135, 136, 137, 3}
DYN_FLOOR = {88, 62, 120, 121, 122, 123, 10, 21, 87, 53, 36, 19, 38, 83, 45, 60, 23, 37, 82, 84, 70, 71, 98, 102, 5, 24, 64, 91, 101, 18, 20, 22, 47, 55, 56, 58, 59, 65, 66, 67, 68, 69, 14, 15, 30, 92, 93, 94, 95, 96, 119, 128, 129, 130, 131, 132, 140, 9, 7, 8, 100, 127}


def dynamic(lv):
    """sector -> (min floor, max floor, min ceil, max ceil) over everything that can move it."""
    rng = {i: [s.floor, s.floor, s.ceil, s.ceil] for i, s in enumerate(lv.sectors)}
    nb = {i: set() for i in rng}
    for l in lv.lines:
        if l.left >= 0:
            a, b = lv.sides[l.right].sec, lv.sides[l.left].sec
            nb[a].add(b); nb[b].add(a)
    dyn = set()
    for l in lv.lines:
        if not l.special:
            continue
        secs = [i for i, s in enumerate(lv.sectors) if l.tag and s.tag == l.tag] if l.special not in (1, 26, 27, 28, 31, 32, 33, 34, 117, 118) else \
            ([lv.sides[l.left].sec] if l.left >= 0 else [])
        for s in secs:
            ns = [lv.sectors[k] for k in nb[s]]
            if not ns:
                continue
            r = rng[s]
            if l.special in DYN_DOOR:
                r[3] = max(r[3], min(n.ceil for n in ns) - 4)
                r[2] = min(r[2], lv.sectors[s].floor)
                dyn.add(s)
            elif l.special in DYN_FLOOR:
                r[0] = min([r[0]] + [n.floor for n in ns])
                up = [n.floor for n in ns if n.floor > lv.sectors[s].floor]
                if l.special not in (88, 62, 120, 121, 122, 123, 10, 21, 36, 19, 38, 83, 45, 23, 37, 82, 84, 70, 71, 98, 102, 60):
                    r[1] = max([r[1]] + up)
                dyn.add(s)
    return rng, dyn


class Bake:
    def __init__(self, lv, verbose=True):
        self.lv = lv
        self.v = verbose
        self.col = Colours(lv)
        self.rng, self.dyn = dynamic(lv)
        self.mats = []
        self.users = {}             # (tex, L) -> list of (top, V, Piece, seg)
        self.recs = []
        self.recid = {}
        self.planes = {}            # (flat, L) -> index
        self.secL = [max(0, min(15, s.light >> 4)) for s in lv.sectors]
        self.build_segs()
        self.group_mats()

    def say(self, *a):
        if self.v:
            print(*a)

    def plane(self, flat, L):
        if flat == SKY:
            return -1
        return self.planes.setdefault((flat, L), len(self.planes))

    def wallL(self, L, a, b):
        if a[1] == b[1]: L -= 1
        elif a[0] == b[0]: L += 1
        return max(0, min(15, (L + 1) // 2 * 2))       # wall art is stored for every second light class

    def want(self, tex, L, top, V, ref, k):
        if tex in ("-", "") or tex not in self.lv.textures or V <= 0:
            return None
        p = Piece(-1, ref, k)
        self.users.setdefault((tex, L), []).append([int(top), int(V), p])
        return p

    def build_segs(self):
        lv = self.lv
        S = lv.sectors
        cache = {}
        self.segrec = []
        self.pieces = cache
        for sg in lv.segs:
            self.segrec.append(self.make_rec(sg))
        for i, s in enumerate(S):
            self.plane(s.ffl, self.secL[i])
            self.plane(s.cfl, self.secL[i])

    def make_rec(self, sg):
        lv, S = self.lv, self.lv.sectors
        l = lv.lines[sg.line]
        sd = lv.sides[l.right if sg.side == 0 else l.left]
        bk = l.left if sg.side == 0 else l.right
        f = sd.sec
        b = lv.sides[bk].sec if bk >= 0 else -1
        a, c = (lv.verts[l.v1], lv.verts[l.v2]) if sg.side == 0 else (lv.verts[l.v2], lv.verts[l.v1])
        n = math.hypot(c[0] - a[0], c[1] - a[1])
        p, q = lv.verts[sg.v1], lv.verts[sg.v2]
        along = (p[0] - a[0]) * (c[0] - a[0]) / n + (p[1] - a[1]) * (c[1] - a[1]) / n
        r = SegRec(round(p[0] * 4), round(p[1] * 4), round(q[0] * 4), round(q[1] * 4),
                   max(-32767, min(32767, round((c[0] - a[0]) / n * 32768))), max(-32767, min(32767, round((c[1] - a[1]) / n * 32768))),
                   round((along + sd.xo) * 4), f, b, line=sg.line, side=sg.side)
        key = (sg.line, sg.side)
        if key not in self.pieces:
            L = self.wallL(self.secL[f], a, c)
            F = S[f]
            fr = self.rng[f]
            mid = up = lo = None
            sky = False
            if b < 0:
                V = fr[3] - fr[0]
                if l.flags & 0x10:      # bottom tied to the floor
                    ref = "ff" if f in self.dyn else "abs"
                    top = sd.yo - V
                    mid = self.want(sd.mid, L, top, V, ref, V if ref != "abs" else F.floor + V)
                else:
                    ref = "fc" if f in self.dyn else "abs"
                    mid = self.want(sd.mid, L, sd.yo, V, ref, 0 if ref != "abs" else F.ceil)
            else:
                B, br = S[b], self.rng[b]
                sky = F.cfl == SKY and B.cfl == SKY
                if fr[3] > br[2] and not sky:
                    V = fr[3] - br[2]
                    if l.flags & 0x08:
                        ref = "fc" if f in self.dyn else "abs"
                        up = self.want(sd.up, L, sd.yo, V, ref, 0 if ref != "abs" else F.ceil)
                    else:
                        ref = "bc" if b in self.dyn else "abs"
                        up = self.want(sd.up, L, sd.yo - V, V, ref, V if ref != "abs" else B.ceil + V)
                if br[1] > fr[0]:
                    V = br[1] - fr[0]
                    if l.flags & 0x10:
                        lo = self.want(sd.lo, L, sd.yo + F.ceil - B.floor, V, "bf" if b in self.dyn else "abs", 0 if b in self.dyn else B.floor)
                    else:
                        lo = self.want(sd.lo, L, sd.yo, V, "bf" if b in self.dyn else "abs", 0 if b in self.dyn else B.floor)
            self.pieces[key] = (mid, up, lo, sky)
        r.mid, r.up, r.lo, r.sky = self.pieces[key]
        return r

    def group_mats(self):
        """Merge wall parts that show overlapping pieces of the same texture in the same light."""
        for (tex, L), us in self.users.items():
            img = self.lv.textures[tex]
            th, tw = img.shape
            Wd = 32
            while Wd < tw: Wd *= 2
            sets = {}
            for u in us:
                sets.setdefault((u[0] % th, u[1]), []).append(u)
            groups = [[k[0], k[0] + k[1], v] for k, v in sets.items()]
            merged = True
            while merged:
                merged = False
                best = None
                for i in range(len(groups)):
                    for j in range(len(groups)):
                        if i == j: continue
                        for sh in (0, th):
                            a, b_ = groups[i], groups[j]
                            lo, hi = min(a[0], b_[0] + sh), max(a[1], b_[1] + sh)
                            if hi - lo > 500: continue
                            gain = (a[1] - a[0]) + (b_[1] - b_[0]) - (hi - lo) + 4
                            if gain > 0 and (best is None or gain > best[0]):
                                best = (gain, i, j, sh, lo, hi)
                if best:
                    _, i, j, sh, lo, hi = best
                    g = [lo, hi, groups[i][2] + groups[j][2]]
                    groups = [x for k, x in enumerate(groups) if k not in (i, j)] + [g]
                    merged = True
            for lo, hi, v in groups:
                mi = len(self.mats)
                m = Mat(tex, L, lo, hi - lo, Wd)
                self.mats.append(m)
                for top, V, p in v:
                    p.mat = mi
                    t = top % th
                    while t < lo: t += th
                    while t - th >= lo: t -= th
                    p.k += t - lo           # the stored piece starts this much higher

    def fit(self, budget):
        """Drop the largest stored sizes of the least seen surfaces until the art fits. Those columns are scaled by the CPU instead."""
        use = [1.0] * len(self.mats)
        for r in self.segrec:
            for p in (r.mid, r.up, r.lo):
                if p: use[p.mat] += math.hypot(r.x2 - r.x1, r.y2 - r.y1) / 4
        for m in self.mats:
            while mat_size(m) > 65536 and m.imax >= SPLIT: m.imax -= 1       # a surface must fit one bank
        tot = sum(mat_size(m) for m in self.mats)
        while tot > budget:
            best = None
            for m, u in zip(self.mats, use):
                if m.imax <= SPLIT: continue
                a = near_size(m); m.imax -= 1; b_ = near_size(m); m.imax += 1
                v = (a - b_) / (u * 1.6 ** (NS - 1 - m.imax))
                if best is None or v > best[0]: best = (v, m, a - b_)
            if best is None: raise SystemExit("walls do not fit")
            best[1].imax -= 1
            tot -= best[2]
        return tot

    # -------------------------------------------- pixels
    def rgb(self, tex):
        if not hasattr(self, "_rgb"): self._rgb = {}
        if tex not in self._rgb:
            img = self.lv.textures[tex]
            im = np.where(img < 0, 0, img)
            self._rgb[tex] = self.col.pal[im]
        return self._rgb[tex]

    def mat_image(self, m):
        """texels of a surface, 1 unit each, V rows x Wd columns x RGB"""
        t = self.rgb(m.tex)
        th, tw = t.shape[:2]
        return t[(np.arange(m.V) + m.top) % th][:, np.arange(m.Wd) % tw]

    def part(self, m, near):
        """Stored bytes of one part. Sizes follow each other as base() says."""
        im = self.mat_image(m)
        V, cut = (m.V2, m.cut) if near else (m.V, 0)
        if near and m.imax < SPLIT: return np.zeros(0, np.uint8)
        r = range(SPLIT, m.imax + 1) if near else range(SPLIT)
        b0 = base(V, m.Wd, r[0])
        out = np.zeros(_end(V, m.Wd, r[-1]) - b0, np.uint8)
        for i in r:
            s = SIZES[i]["S"] / SQ
            st = stride(V, i)
            cols = SIZES[i]["cols"] * m.Wd // 64
            top = cut - (PAD // 2) / s
            idx = self.col.near(box(im, st, cols, top, top + st / s))
            idx = self.col.cm[shade(m.L, FY / s)][idx]
            b = base(V, m.Wd, i) - b0
            out[b:b + st * cols] = idx.T.reshape(-1)
        return out

    def trim(self, vis):
        """Near parts keep only the rows the player can see from where they can stand."""
        import pvs
        lv = self.lv
        any_ = vis.any(1)
        polys = pvs.ssec_polys(lv)
        fl = []
        for c, f in lv.ssecs:
            s = lv.segs[f]; l = lv.lines[s.line]
            fl.append(lv.sides[l.right if s.side == 0 else l.left].sec)
        P = [np.array(polys[i]) for i in range(len(lv.ssecs))]
        lim = [[1e9, -1e9] for _ in self.mats]
        reach = FY / (SIZES[SPLIT]["S"] / SQ) + 40
        for i, r in enumerate(self.segrec):
            ps = [(p, p.ref) for p in (r.mid, r.up, r.lo) if p]
            if not ps: continue
            a, b = np.array([r.x1, r.y1]) / 4, np.array([r.x2, r.y2]) / 4
            for k in np.nonzero(any_[:, i])[0]:
                lo, hi = P[k].min(0), P[k].max(0)
                if (np.minimum(a, b) > hi + reach).any() or (np.maximum(a, b) < lo - reach).any(): continue
                f0, f1 = self.rng[fl[k]][0] + EYE - 12, self.rng[fl[k]][1] + EYE + 6
                for p, ref in ps:
                    top = p.k if ref == "abs" else None
                    L = lim[p.mat]
                    if top is None: L[0], L[1] = -1e9, 1e9
                    else: L[0], L[1] = min(L[0], top - f1), max(L[1], top - f0)     # rows below the top where the eye can be
        for m, (lo, hi) in zip(self.mats, lim):
            m.cut, m.V2 = 0, m.V
            if lo > hi: hi = lo = m.V / 2
            if lo < -1e8: continue
            half = 36 / (SIZES[SPLIT]["S"] / SQ) + 4
            a, b = max(0, int(lo - half)), min(m.V, int(hi + half))
            if b - a < 8: a, b = max(0, min(a, m.V - 8)), min(m.V, max(b, 8))
            m.cut, m.V2 = a, b - a


if __name__ == "__main__":
    check_sizes()
    lv = md.load_wad(sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else md.test_level()
    import pvs
    b = Bake(lv)
    b.trim(pvs.visible(lv, np.array([r.back < 0 for r in b.segrec])))
    b.fit(2650000)
    tot = 0
    for m in b.mats:
        z = mat_size(m)
        tot += z
        print(f"{m.tex:9s} L{m.L:2d} top {m.top:4d} V {m.V:4d} near {m.cut:3d}+{m.V2:3d} W {m.Wd:3d} {far_size(m):6d} {near_size(m):6d} drop {NS - 1 - m.imax}")
    print("sizes", NS, "split", SPLIT, "surfaces", len(b.mats), "bytes", tot, "planes", len(b.planes), "moving sectors", sorted(b.dyn))
