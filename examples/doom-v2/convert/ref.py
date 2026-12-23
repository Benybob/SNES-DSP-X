"""Reference renderer: the exact integer steps of the chip program and of the SNES side, plus a cost estimate."""
import math, os, sys, pickle, hashlib
import numpy as np
import mapdata as md, bake as bk, pvs
from bake import W, H, CX, CY, SQ, SIZES, NS, PAD, mulM, s16, size_of, stride, base

RTAB = [round((2 * c - 111) * 32768 / 112) for c in range(W)]
RTAB = [max(-32767, min(32767, v)) for v in RTAB]
def mm(a, b, c, d, sg):
    """(a*b +- c*d) on the chip: 32-bit sum of doubled products, high word"""
    return s16(((a * b * 2) + sg * (c * d * 2)) >> 16)


ATAB = [round(math.atan2(CX - c - 0.5, bk.FX) * 32768 / math.pi) & 0xFFFF for c in range(W)]


def sky_bytes(b):
    """128 sky columns for a quarter turn, 128 bytes apart, 72 used; more angle = further left."""
    t = b.rgb("SKY1")
    out = np.zeros(128 * 128, np.uint8)
    im = bk.box(t, H, t.shape[1], 0, 92)
    for k in range(128):
        u = (-(k + 0.5) * t.shape[1] / 128) % t.shape[1]
        out[k * 128:k * 128 + H] = b.col.near(im[:, int(u)])
    return out


class Scene:
    def __init__(self, lv, bake=None, verbose=False):
        self.lv = lv
        self.b = bake or bk.Bake(lv, verbose)
        solid = np.array([r.back < 0 for r in self.b.segrec])
        self.vis = pvs.visible(lv, solid)
        self.b.trim(self.vis)
        self.b.fit(2640000)
        self.prog, self.polys = pvs.programs(lv, self.b, self.vis)
        self.h = {i: [s.floor, s.ceil] for i, s in enumerate(lv.sectors)}
        self.skyart = sky_bytes(self.b)
        self.px = {}
        self.planecol = {}

    def bytes(self, mi):
        """(far part, near part) of a stored surface, from a cache on disk"""
        if mi not in self.px:
            m = self.b.mats[mi]
            t = self.b.lv.textures[m.tex]
            key = hashlib.md5(repr((m.tex, m.L, m.top, m.V, m.Wd, m.imax, m.cut, m.V2, SIZES, bk.PAD, 5)).encode() + t.tobytes()).hexdigest()[:16]
            d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "build", "doom-v2", "cache")
            os.makedirs(d, exist_ok=True)
            fn = os.path.join(d, key + ".npz")
            if os.path.exists(fn):
                z = np.load(fn); self.px[mi] = (z["f"], z["n"])
            else:
                self.px[mi] = (self.b.part(m, False), self.b.part(m, True))
                np.savez_compressed(fn, f=self.px[mi][0], n=self.px[mi][1])
        return self.px[mi]

    # ------------------------------------------------ one plane column source
    def plane(self, flat, L, h):
        """72 colours down the screen for a floor or ceiling h units from the eye"""
        k = (flat, L, bk_hclass(h))
        if k not in self.planecol:
            self.planecol[k] = plane_ramp(self.b, flat, L, HCLASS[k[2]])
        return self.planecol[k]

    def sky(self, c, ang):
        a = (ang + ATAB[c]) & 0x3F80
        return self.skyart[a:a + H]

    # ------------------------------------------------ a picture
    def render(self, x, y, eye, ang, stats=None):
        fb = np.zeros((W, H), np.uint8)
        clip = [(0, H)] * W
        self.fb, self.clip = fb, clip
        self.open = W
        vx, vy = s16(round(x * 4)), s16(round(y * 4))
        cs = max(-32767, min(32767, round(math.cos(ang * math.pi / 32768) * 32768)))
        sn = max(-32767, min(32767, round(math.sin(ang * math.pi / 32768) * 32768)))
        st = self.st = stats if stats is not None else {}
        for k in ("cand", "back", "side", "occl", "drawn", "cols", "silent", "msg", "pieces", "words", "dmabytes", "near", "nearpx", "u", "lev", "nodes", "wallpx", "planepx"):
            st.setdefault(k, 0)
        me = md.find_ssec(self.lv, x, y)
        face = int(((ang % 65536) / 65536) * pvs.DIRS) % pvs.DIRS
        self.eye, self.ang = eye, ang

        def run(ops):
            for o in ops:
                if self.open == 0:
                    return
                if o[0] == "node":
                    nx, ny, dx, dy, _, _ = self.lv.nodes[o[1]]
                    st["nodes"] += 1
                    r = (x - nx) * dy - (y - ny) * dx > 0
                    run(o[2] if r else o[3]); run(o[3] if r else o[2])
                elif o[0] == "seg":
                    self.seg(o, vx, vy, cs, sn)
        run(self.prog[me, face])
        self.sync()
        for c in range(W):
            if clip[c]:
                st["hole"] = st.get("hole", 0) + 1
                fb[c, clip[c][0]:clip[c][1]] = 0 if not SHOWHOLES else 176
        return fb

    def sync(self):
        pass

    def seg(self, o, vx, vy, cs, sn):
        st, b = self.st, self.b
        r1, r2 = b.segrec[o[1]], b.segrec[o[2]]
        st["cand"] += 1
        x1, y1, x2, y2, dx, dy = r1.x1, r1.y1, r2.x2, r2.y2, r1.dx, r1.dy
        rx1, ry1, rx2, ry2 = s16(x1 - vx), s16(y1 - vy), s16(x2 - vx), s16(y2 - vy)
        d = mm(ry1, dx, rx1, dy, -1)
        if d <= 0:
            st["back"] += 1; return
        Z1, X1 = mm(rx1, cs, ry1, sn, 1), mm(rx1, sn, ry1, cs, -1)
        Z2, X2 = mm(rx2, cs, ry2, sn, 1), mm(rx2, sn, ry2, cs, -1)

        def proj(X, Z):
            a = abs(X)
            q = min(32767, (a << 15) // max(Z, 1))
            t = mulM(q, 56 * 256)
            return (14463 + (t if X >= 0 else -t)) >> 8
        if X1 + Z1 < 0:
            if X2 + Z2 < 0: st["side"] += 1; return
            c1 = 0
        elif Z1 - X1 < 0:
            st["side"] += 1; return
        else:
            c1 = proj(X1, Z1)
        if Z2 - X2 < 0:
            c2 = W
        elif X2 + Z2 < 0:
            st["side"] += 1; return
        else:
            c2 = proj(X2, Z2)
        if c1 >= c2:
            st["side"] += 1; return
        while c1 < c2 and not self.clip[c1]:
            c1 += 1
        if c1 >= c2:
            st["occl"] += 1; return
        st["drawn"] += 1
        # set-up
        ux, uz = mm(dx, sn, dy, cs, -1), mm(dx, cs, dy, sn, 1)
        uf = s16(r1.u - mm(dx, rx1, dy, ry1, 1))
        dq = max(d, 64)
        n = 0
        while dq < 0x4000: dq <<= 1; n += 1
        q = (0x1200 << 16) // dq
        uxh, uzh = ux >> 1, uz >> 1
        shl = 1 << (n + 6)
        S = self.lv.sectors
        eye = self.eye
        F = self.h[r1.front]
        fc, ff = F[1] - eye, F[0] - eye
        solid = r1.back < 0
        if not solid:
            B = self.h[r1.back]
            bc, bf = B[1] - eye, B[0] - eye
            if r1.sky: fc = bc
            elif r1.up is None: fc = min(fc, bc)         # nothing to draw in the step: carry the ceiling on
            if r1.lo is None: ff = max(ff, bf)
        sf = S[r1.front]
        ramp_c = None if sf.cfl == md.SKY else self.plane(sf.cfl, b.secL[r1.front], fc)
        ramp_f = self.plane(sf.ffl, b.secL[r1.front], ff)

        def piece(p):
            if p is None: return None
            m = b.mats[p.mat]
            ref = {"abs": 0, "fc": F[1], "ff": F[0], "bc": 0 if solid else self.h[r1.back][1], "bf": 0 if solid else self.h[r1.back][0]}[p.ref]
            return m, self.bytes(p.mat), ref + p.k - eye
        P = [piece(r1.mid)] if solid else [piece(r1.up), piece(r1.lo)]
        lastlev = -1

        def wall(c, y0, y1, p, S_, i, D, N):
            nonlocal lastlev
            """Write rows y0..y1 of column c from stored art."""
            if p is None:
                fb[c, y0:y1] = 0; return "W"
            m, art, hA = p
            st["wallpx"] += y1 - y0
            st["u"] += 1
            u = uf + 2 * mulM(N, bk.zq(S_))
            k = max(0, i - m.imax)
            i = min(i, m.imax)
            if i != lastlev:
                lastlev = i; st["lev"] += 1
            V, top, a, art = (m.V2, hA - m.cut, -base(m.V2, m.Wd, bk.SPLIT), art[1]) if i >= bk.SPLIT else (m.V, hA, 0, art[0])
            col = ((u & (m.Wd * 4 - 1)) >> 2) >> SIZES[i]["sh"]
            a += base(V, m.Wd, i) + mulM(top << 4, SIZES[i]["S"]) - CY + PAD // 2 + col * stride(V, i)
            if k:
                src = a + np.array(near_rows(k))[y0:y1]
                st["near"] += 1; st["nearpx"] += y1 - y0
                st["nearclk"] = st.get("nearclk", 0) + (y1 - y0) * (22 + 30 * bk.RATIO ** -k) + 500
            else:
                src = a + np.arange(y0, y1)
            near = k > 0
            fb[c, y0:y1] = art[np.clip(src, 0, len(art) - 1)]
            bad = ((src < 0) | (src >= len(art))).any()
            if bad: st["bad"] = st.get("bad", 0) + 1
            return "N" if near else "W"
        fb = self.fb
        for c in range(c1, c2):
            if not self.clip[c]: continue
            st["cols"] += 1
            t, bt = self.clip[c]
            r = RTAB[c]
            D = uxh - mulM(r, uzh)
            N = uzh + mulM(r, uxh)
            if D < 1: D = 1
            S_ = mulM(2 * mulM(D, q), shl)
            S_ = max(S_, 24)
            i = size_of(S_)
            Y = lambda h: CY - mulM(h << 4, S_)
            y = min(max(Y(fc), t), bt)
            pcs = ""
            if y > t:
                fb[c, t:y] = ramp_c[t:y] if ramp_c is not None else self.sky(c, self.ang)[t:y]
                st["planepx"] += y - t
                pcs += "C"
            t2 = y
            yf = max(min(Y(ff), bt), t2)
            if solid:
                if yf > t2: pcs += wall(c, t2, yf, P[0], S_, i, D, N)
                if bt > yf: fb[c, yf:bt] = ramp_f[yf:bt]; pcs += "F"; st["planepx"] += bt - yf
                self.clip[c] = None; self.open -= 1
                groups = [pcs]
            else:
                if bc < fc:
                    y = min(max(Y(bc), t2), bt)
                    if y > t2: pcs += wall(c, t2, y, P[0], S_, i, D, N)
                    t2 = y
                g2 = ""
                b2 = max(min(Y(ff), bt), t2)
                if bf > ff:
                    y = max(min(Y(bf), b2), t2)
                    if b2 > y: g2 += wall(c, y, b2, P[1], S_, i, D, N)
                else:
                    y = b2
                if bt > b2: fb[c, b2:bt] = ramp_f[b2:bt]; g2 += "F"; st["planepx"] += bt - b2
                if t2 >= y:
                    self.clip[c] = None; self.open -= 1
                else:
                    self.clip[c] = (t2, y)
                groups = [pcs, g2]
            gs = [g for g in groups if g]
            if gs:
                st["msg"] += 1
                st["words"] += 1 + sum(1 + 2 * len(g) for g in gs)
                st["pieces"] += sum(len(g) for g in gs)
            else:
                st["silent"] += 1


_NR = {}


def near_rows(k):
    """Stored row (from the first stored row of the screen's top line) for each screen row, k sizes magnified."""
    if k not in _NR:
        _NR[k] = [CY + math.floor((y - CY + 0.5) * bk.RATIO ** -k) for y in range(H)]
    return _NR[k]


SHOWHOLES = False
HCLASS = [round(4 * 1.35 ** k) for k in range(16)]


def bk_hclass(h):
    h = max(4, abs(h))
    return min(range(len(HCLASS)), key=lambda i: abs(math.log(h / HCLASS[i])))


def plane_ramp(b, flat, L, h):
    f = b.lv.flats[flat].astype(int)
    rgb = b.col.pal[f].reshape(-1, 3).mean(0)
    idx = int(b.col.near(rgb[None])[0])
    out = np.zeros(H, np.uint8)
    for y in range(H):
        z = h * bk.FY / (abs(y + 0.5 - CY))
        out[y] = b.col.cm[bk.shade(L, z), idx]
    return out


def clocks(st):
    """Master clocks for a picture: SNES side only, chip never waited for (357,368 clocks = one 60 Hz frame)."""
    c = {}
    c["seg list"] = st["cand"] * 1300 + st["nodes"] * 1200 + st["drawn"] * 1500
    c["columns"] = st["msg"] * 150 + st["words"] * 58 + st["pieces"] * 30
    c["pixels"] = (st["wallpx"] - st["nearpx"] + st["planepx"]) * 8
    c["near walls"] = int(st.get("nearclk", 0))
    c["upload"] = W * 696
    return c


def chip_instr(st):
    return st["cand"] * 130 + st["drawn"] * 550 + st["cols"] * 90 + st["u"] * 150 + st["lev"] * 60 + st["words"] * 4


def to_rgb(lv, fb, scale=3):
    im = lv.palette[fb.T]
    return np.repeat(np.repeat(im, scale, 0), scale, 1)


VIEWS = {
    "E1M1": [("start", 1056, -3616, 90), ("start hall", 1180, -3300, 45), ("zigzag door", 1520, -2500, 0), ("zigzag room", 2100, -2560, 0),
             ("zigzag 2", 2500, -2700, 200), ("outdoor", 1900, -3300, 45), ("outdoor 2", 2200, -3700, 120), ("computer room", 3050, -3200, 270),
             ("near wall", 1056, -3300, 180), ("exit", 3000, -4500, 0)],
    "TEST": [("start", 64, 192, 0), ("hall", 480, 40, 150), ("passage", 640, 190, 20), ("stairs", 768, 600, 90), ("upper", 700, 900, 20),
             ("court", 1000, 600, 0), ("court 2", 2100, 1200, 215), ("pit", 1700, 800, 260), ("south", 60, -40, 300), ("west", -200, 200, 0)]}


def pictures(argv):
    from PIL import Image, ImageDraw
    lv = md.load_wad(argv[1], argv[2]) if len(argv) > 2 else md.test_level()
    sc = Scene(lv)
    ims = []
    for nm, x, y, a in VIEWS[lv.name]:
        s = md.find_ssec(lv, x, y)
        f = lv.sectors[lv.sides[lv.lines[lv.segs[lv.ssecs[s][1]].line].right if lv.segs[lv.ssecs[s][1]].side == 0 else lv.lines[lv.segs[lv.ssecs[s][1]].line].left].sec].floor
        st = {}
        fb = sc.render(x, y, f + 41, int(a * 65536 / 360) & 0xFFFF, st)
        c = clocks(st)
        t = sum(c.values())
        print(f"{nm:14s} cand {st['cand']:3d} drawn {st['drawn']:3d} cols {st['cols']:3d} msg {st['msg']:3d} words {st['words']:4d} pieces {st['pieces']:3d} near {st['near']:3d} hole {st.get('hole',0)} bad {st.get('bad',0)}"
              f" | frames {t/357368:.2f} chip {chip_instr(st)/136500:.2f}  " + " ".join(f"{k} {v/357368:.2f}" for k, v in c.items()))
        im = Image.fromarray(to_rgb(lv, fb))
        ImageDraw.Draw(im).text((3, 3), nm, fill=(255, 255, 0))
        ims.append(im)
    w, h = ims[0].size
    sh = Image.new("RGB", (w * 4, h * ((len(ims) + 3) // 4)))
    for i, im in enumerate(ims): sh.paste(im, (w * (i % 4), h * (i // 4)))
    sh.save(f"ref_{lv.name}.png")


if __name__ == "__main__":
    pictures(sys.argv)
