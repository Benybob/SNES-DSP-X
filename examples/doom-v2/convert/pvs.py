"""For each subsector: which wall parts can ever be seen from inside it, in drawing order, as a small program.

Rays are flat (heights ignored, moving sectors open), so this only ever errs towards drawing too much, except
for slivers between rays. A sliver leaves columns open; the renderer fills those.
"""
import math, os, pickle, hashlib
import numpy as np


def ssec_polys(lv):
    xs = [v[0] for v in lv.verts]; ys = [v[1] for v in lv.verts]
    big = [(min(xs) - 64, min(ys) - 64), (max(xs) + 64, min(ys) - 64), (max(xs) + 64, max(ys) + 64), (min(xs) - 64, max(ys) + 64)]
    out = {}

    def clip(poly, o, d, right):
        r = []
        f = lambda p: ((p[0] - o[0]) * d[1] - (p[1] - o[1]) * d[0]) * (1 if right else -1)
        for a, b in zip(poly, poly[1:] + poly[:1]):
            fa, fb = f(a), f(b)
            if fa >= 0: r.append(a)
            if (fa > 0 > fb) or (fa < 0 < fb):
                t = fa / (fa - fb)
                r.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        return r

    def rec(n, poly):
        if n & 0x8000:
            c, f = lv.ssecs[n & 0x7FFF]
            for s in lv.segs[f:f + c]:
                a, b = lv.verts[s.v1], lv.verts[s.v2]
                if len(poly) >= 3:
                    q = clip(poly, a, (b[0] - a[0], b[1] - a[1]), True)
                    if len(q) >= 3: poly = q
            out[n & 0x7FFF] = poly
            return
        x, y, dx, dy, r, l = lv.nodes[n]
        rec(r, clip(poly, (x, y), (dx, dy), True))
        rec(l, clip(poly, (x, y), (dx, dy), False))
    rec(len(lv.nodes) - 1 if lv.nodes else 0x8000, big)
    return out


DIRS = 16                   # one list for each sixteenth of a turn the player can face
HALF = 52                   # degrees seen to each side of the facing, with a margin for turning


def _vis_one(job):
    A, E, front, den, D, solid, P, seed, rays = job
    ns = len(A)
    c = P.mean(0)
    pts = [c] + [c + (p - c) * 0.985 for p in P]
    for a, b in zip(P, np.roll(P, -1, 0)):
        n = int(np.hypot(*(b - a)) // 48)
        pts += [c + (a + (b - a) * (k + 1) / (n + 1) - c) * 0.985 for k in range(n)]
    area = 0.5 * abs(np.dot(P[:, 0], np.roll(P[:, 1], 1)) - np.dot(P[:, 1], np.roll(P[:, 0], 1)))
    rng = np.random.default_rng(seed)
    for _ in range(int(min(12, area // 6000))):
        pts.append(rng.dirichlet(np.ones(len(P))) @ P)
    acc = np.zeros((rays, ns), bool)
    for p in pts[:60]:
        q = A - p
        t = (q[None, :, 0] * E[None, :, 1] - q[None, :, 1] * E[None, :, 0]) / den
        u = (q[None, :, 0] * D[:, None, 1] - q[None, :, 1] * D[:, None, 0]) / den
        hit = (t > 1e-6) & (u >= -1e-4) & (u <= 1.0001)
        ts = np.where(hit & solid[None, :], t, 1e9).min(1)
        acc |= hit & (t <= ts[:, None] + 0.01) & front
    out = np.zeros((DIRS, ns), bool)
    deg = (np.arange(rays) + 0.5) * 360 / rays
    for k in range(DIRS):
        lo, w = k * 360 / DIRS - HALF, 360 / DIRS + 2 * HALF
        out[k] = acc[(deg - lo) % 360 < w].any(0)
    return out


_G = {}


def _init(g):
    _G.update(g)


def _work(j):
    return _vis_one((_G["A"], _G["E"], _G["front"], _G["den"], _G["D"], _G["solid"], *j, _G["rays"]))


def visible(lv, solid, rays=1080):
    """bool array subsector x facing x seg"""
    key = hashlib.md5(repr((lv.verts, [(s.v1, s.v2) for s in lv.segs], lv.nodes, solid.tolist(), rays, DIRS, HALF, 4)).encode()).hexdigest()[:12]
    fn = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "build", "doom-v2", "cache", f"pvs_{key}.npy")
    if os.path.exists(fn):
        return np.load(fn)
    from multiprocessing import Pool
    V = np.array(lv.verts)
    A = V[[s.v1 for s in lv.segs]]; E = V[[s.v2 for s in lv.segs]] - A
    polys = ssec_polys(lv)
    th = (np.arange(rays) + 0.5) * 2 * np.pi / rays
    D = np.stack([np.cos(th), np.sin(th)], 1)
    den = D[:, None, 0] * E[None, :, 1] - D[:, None, 1] * E[None, :, 0]
    den = np.where(np.abs(den) < 1e-9, 1e-9, den)
    g = dict(A=A, E=E, front=den < 0, den=den, D=D, solid=solid, rays=rays)
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    with Pool(min(6, max(1, (os.cpu_count() or 4) - 2)), _init, (g,)) as pool:
        vis = np.array(pool.map(_work, [(np.array(polys[i]), i) for i in range(len(lv.ssecs))], chunksize=4))
    os.makedirs(os.path.dirname(fn), exist_ok=True)
    np.save(fn, vis)
    return vis


def programs(lv, bake, vis):
    """(subsector, facing) -> ops. ops: ('seg', rec) ('sub', subsector) ('node', index, frontops, backops)."""
    polys = ssec_polys(lv)
    S = lv.sectors
    keep = np.zeros(len(lv.segs), bool)
    for i, r in enumerate(bake.segrec):
        if r.back < 0:
            keep[i] = True
        else:
            a, b = S[r.front], S[r.back]
            same = (a.floor, a.ceil, a.ffl, a.cfl, a.light) == (b.floor, b.ceil, b.ffl, b.cfl, b.light) and not {r.front, r.back} & bake.dyn
            keep[i] = not same
    segsub = {}
    for k, (c, f) in enumerate(lv.ssecs):
        for s in range(f, f + c): segsub[s] = k
    out = {}

    def merge(ops):
        """Join neighbouring pieces of the same wall: ('seg', first, last)."""
        r = []
        for o in ops:
            if o[0] == "node":
                r.append(("node", o[1], merge(o[2]), merge(o[3])))
            elif o[0] == "seg":
                s = lv.segs[o[1]]
                k = next((i for i in range(len(r) - 1, -1, -1) if r[i][0] == "seg"), None)
                if k is not None and all(x[0] == "sub" for x in r[k + 1:]):
                    a, b = lv.segs[r[k][1]], lv.segs[r[k][2]]
                    if (a.line, a.side) == (s.line, s.side) and b.v2 == s.v1:
                        r[k] = ("seg", r[k][1], o[1]); continue
                    if (a.line, a.side) == (s.line, s.side) and s.v2 == a.v1:
                        r[k] = ("seg", o[1], r[k][2]); continue
                r.append(("seg", o[1], o[1]))
            else:
                r.append(o)
        return r
    done = {}
    for me, face in [(m, k) for m in polys for k in range(DIRS)]:
        poly = polys[me]
        ky = (me, vis[me, face].tobytes())
        if ky in done:
            out[me, face] = done[ky]; continue
        seen = vis[me, face]
        subs = {segsub[s] for s in np.nonzero(seen)[0]} | {me}

        def rec(n):
            if n & 0x8000:
                k = n & 0x7FFF
                if k not in subs: return []
                c, f = lv.ssecs[k]
                return [("sub", k)] + [("seg", s) for s in range(f, f + c) if seen[s] and keep[s]]
            x, y, dx, dy, r, l = lv.nodes[n]
            a, b = rec(r), rec(l)
            if not a: return b
            if not b: return a
            f = [(p[0] - x) * dy - (p[1] - y) * dx for p in poly]
            L = math.hypot(dx, dy)
            if min(f) >= -0.5 * L: return a + b
            if max(f) <= 0.5 * L: return b + a
            return [("node", n, a, b)]
        done[ky] = out[me, face] = merge(rec(len(lv.nodes) - 1 if lv.nodes else 0x8000))
    return out, polys


def master(lv, bake, vis):
    """One program per subsector for the ROM: every entry carries a 16-bit mask of the facings that need it.
    ('seg', first, last, mask) ('sub', k, mask) ('node', n, front, back)"""
    allv = vis.any(1)
    one = np.repeat(allv[:, None, :], DIRS, 1)
    segsub = {}
    for k, (c, f) in enumerate(lv.ssecs):
        for s in range(f, f + c): segsub[s] = k
    progs, polys = programs(lv, bake, one)
    out = {}
    bit = lambda v: sum(1 << i for i in range(DIRS) if v[i])
    for me in polys:
        sm = {}
        for s in np.nonzero(allv[me])[0]:
            sm[segsub[s]] = sm.get(segsub[s], 0) | bit(vis[me, :, s])
        sm[me] = 0xFFFF

        def conv(ops):
            r = []
            for o in ops:
                if o[0] == "node": r.append(("node", o[1], conv(o[2]), conv(o[3])))
                elif o[0] == "sub": r.append(("sub", o[1], sm.get(o[1], 0)))
                else:
                    l, sd = lv.segs[o[1]].line, lv.segs[o[1]].side
                    lo, hi = min(o[1], o[2]), max(o[1], o[2])
                    # every piece of this wall between the two ends
                    m = 0
                    for s in np.nonzero(allv[me])[0]:
                        if lv.segs[s].line == l and lv.segs[s].side == sd: m |= bit(vis[me, :, s])
                    r.append(("seg", o[1], o[2], m))
            return r
        out[me] = conv(progs[me, 0])
    return out, polys


if __name__ == "__main__":
    import sys, mapdata as md, bake as bk, time
    lv = md.load_wad(sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else md.test_level()
    b = bk.Bake(lv)
    solid = np.array([r.back < 0 for r in b.segrec])
    t = time.time()
    vis = visible(lv, solid)
    print("rays", round(time.time() - t, 1), "s")
    pr, _ = programs(lv, b, vis)

    def cnt(ops, k):
        return sum((1 if o[0] == k else 0) + (cnt(o[2], k) + cnt(o[3], k) if o[0] == "node" else 0) for o in ops)
    for k in ("seg", "sub", "node"):
        c = [cnt(o, k) for o in pr.values()]
        print(k, "avg", np.mean(c), "max", max(c))
    print("surfaces", len(b.mats), sum(bk.mat_size(m.V, m.Wd, m.imax) for m in b.mats))
