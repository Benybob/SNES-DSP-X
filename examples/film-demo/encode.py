"""One scene of a film -> what every 8x8 block does in every frame: 0 stays, 1 moved, 2 new (the chip makes it)."""
import numpy as np
import fmt
from fmt import BW, BH, P
W, H = 160, 96; N = BW*BH
blk = lambda a: a.reshape(BH, 8, BW, 8).transpose(2, 0, 1, 3).reshape(N, 8, 8)
unb = lambda b: b.reshape(BW, BH, 8, 8).transpose(1, 2, 0, 3).reshape(H, W)
LU = np.array([.299, .587, .114])
def kmeans(x, k, it=12):
    rng = np.random.default_rng(1); c = x[rng.choice(len(x), k, replace=len(x) < k)].copy()
    for _ in range(it):
        a = ((x[:, None]-c[None])**2).sum(2).argmin(1)
        for j in range(k): c[j] = x[a == j].mean(0) if (a == j).any() else x[rng.integers(len(x))]
    return c
cell = lambda a: a.reshape(24, 4, 40, 4, -1).mean((1, 3)).reshape(960, -1)
tb = lambda c: c.reshape(BH, 2, BW, 2, -1).transpose(2, 0, 1, 3, 4).reshape(N, 4, -1)
def rnd(p):                                                   # to the console's 5 bits, brightness first
    x = np.clip(p/8.226, 0, 31); b = None; be = None
    for k in range(8):
        c = np.clip(np.floor(x) + np.array([k & 1, k >> 1 & 1, k >> 2]), 0, 31); d = (c-x)*8.226; e = (d**2).sum(-1) + 6*(d@LU)**2
        if b is None: b, be = c, e
        else: g = e < be; b = np.where(g[..., None], c, b); be = np.where(g, e, be)
    return b.astype(int)
I16 = np.arange(16)
def ramps(px, lo, st, ramp0, it=14):
    """px [cells][16][3]: 16 ramps of 16 colours; colour k of a ramp has the brightness lo + k*st, its tint is free.
    A dot between two levels is a mix of both, as the dither shows it. Fitted by turns: which ramp suits a cell, which colours suit a ramp."""
    y = px@LU; t = np.clip((y-lo)/st, 0, 15); k = np.clip(t.astype(int), 0, 14); fr = t-k; ch = px-y[..., None]; g = lo + I16*st; n = len(px)
    # everything the fit needs to know about a cell: squares and products of the weights, and weight * tint, for each level
    at = (np.arange(n)[:, None]*16 + k).ravel(); f = fr.ravel(); u = 1-f; c = ch.reshape(-1, 3); bc = lambda a, w: np.bincount(a, w, n*16).reshape(n, 16)
    sq = bc(at, u*u) + bc(at+1, f*f); pr = bc(at, u*f)[:, :15]; wt = np.stack([bc(at, u*c[:, j]) + bc(at+1, f*c[:, j]) for j in range(3)], 2); own = (ch**2).sum((1, 2)); mean = ch.mean(1)
    def errors(C): return own[:, None] - 2*wt.reshape(n, 48)@C.reshape(16, 48).T + sq@(C**2).sum(2).T + 2*pr@(C[:, :15]*C[:, 1:]).sum(2).T
    C = ramp0[:, None]*g[None, :, None]; C = C - (C@LU)[..., None]
    for i in range(it):
        e = errors(C); a = e.argmin(1); used = np.bincount(a, minlength=16); worst = np.argsort(-e.min(1))
        for r in range(16):
            if used[r] < n*.002 and i < it-3: q = worst[np.random.default_rng(i*16+r).integers(max(n//50, 1))]; m = ((mean[q]-mean)**2).sum(1).argsort()[:max(n//200, 8)]
            else: m = np.nonzero(a == r)[0]
            if not len(m): continue
            w = len(m)*16*.004 + .5; A = np.diag(sq[m].sum(0) + w*np.r_[1, [2]*14, 1] + 1e-3); o = pr[m].sum(0) - w; A[I16[:15], I16[1:]] = o; A[I16[1:], I16[:15]] = o          # w: neighbours alike where there is nothing to fit
            C[r] = np.linalg.solve(A, wt[m].sum(0))
    return np.clip(C + g[None, :, None], 0, 255), errors(C).min(1).sum()
def run(v, q0, bits, colour=.8, small=.15):
    """v: [frames][96][160][3]. q0: size of a step (4.5 best, 14 small). colour: what wrong colours cost. small: what a bit costs"""
    v = v.astype(float); Y = v@LU; cuts = [0]; short = new = 0
    rl = np.full((64, 80), 0.); 
    for r in range(64):
        for l in range(1, 80): rl[r, l] = bits.get(f'{r},{l}', 6 + 2*np.log2(l+1) + r*.25)
    eob = bits.get('E', 2.); dcb = np.array([bits.get(f'd{int(k).bit_length()}', 3.) + int(k).bit_length() for k in range(200)])
    R = np.zeros((H, W), int); HU = np.zeros((H, W), int); out = []; scenes = []; stat = []
    xx_, yy_ = np.mgrid[0:BW, 0:BH]; by = (yy_*8).ravel(); bx = (xx_*8).ravel()
    for f in range(len(Y)):
        cut = f in cuts
        if cut:
            e = min([c for c in cuts if c > f] + [len(Y)]); sel = np.unique(np.linspace(f, e-1, 12).astype(int)); top = max(np.percentile(Y[sel], 99.8), 24.); lo = np.percentile(Y[sel], .3); lo = 0. if lo < 5 else lo; st = (top-lo)/15
            q = q0*(.35 + .65*top/255)/st; lam = small*q*q; Wt = np.maximum(fmt.steps(q), 66); S = Wt*2/256.
            cc = np.concatenate([cell(v[i]) for i in sel]); y0 = cc@LU; g = y0 > top*.04; g = g if g.any() else g | True; y1 = np.maximum(y0, 1)
            ra = np.clip((cc/y1[:, None])[g], 0, 4); w = y1[g]; idx = np.random.default_rng(2).choice(len(ra), 3000, p=w/w.sum()); ramp = np.maximum(kmeans(ra[idx], 16), 0)
            sel = np.unique(np.linspace(f, e-1, 8).astype(int)); px = np.concatenate([v[i].reshape(24, 4, 40, 4, 3).transpose(0, 2, 1, 3, 4).reshape(960, 16, 3) for i in sel])
            R16 = min((ramps(px, lo, st, np.maximum(kmeans(ra[np.random.default_rng(sd).choice(len(ra), 3000, p=w/w.sum())], 16), 0), 16) for sd in range(3)), key=lambda t: t[1])[0]; pal = rnd(R16); PF = pal*8.226; scenes.append(dict(frame=f, W=Wt, pal=pal))
        t = (Y[f]-lo)/st; src = blk(t); cc = cell(v[f]); y0 = cc@LU
        vp = v[f].reshape(24, 4, 40, 4, 3).transpose(0, 2, 1, 3, 4).reshape(960, 16, 3); tt = np.clip((vp@LU-lo)/st, 0, 15); k_ = np.clip(tt.astype(int), 0, 14); f_ = (tt-k_)[..., None]
        err = np.stack([((vp - PF[r_][k_]*(1-f_) - PF[r_][k_+1]*f_)**2).mean(1).sum(1)*.5 + ((vp - PF[r_][k_]*(1-f_) - PF[r_][k_+1]*f_).mean(1)**2).sum(1)*.5 for r_ in range(16)], 1); err = err.reshape(960, 16); twant = tb(err.argmin(1))[:, :, 0].astype(int); terr = tb(err)*16/st/st*colour     # colour counts less than light
        ip = np.arange(N)[:, None]; hc = lambda ph: np.take_along_axis(terr, ph[:, 2::4, 2::4].reshape(N, 4)[:, :, None], 2)[:, :, 0].sum(1)
        p0 = blk(R); h0 = blk(HU); J0 = ((src-p0)**2).sum((1, 2)) + hc(h0)
        best = np.full(N, 1e12); mv = np.zeros((N, 2), int); pm = p0.copy(); hm = h0.copy()
        if not cut:
            c = np.full(N, 1e12)
            for dy in range(-7, 8):
                for dx in range(-7, 8):
                    if dx == dy == 0: continue
                    ok = (by+dy >= 0) & (by+dy <= H-8) & (bx+dx >= 0) & (bx+dx <= W-8)
                    y0_, y1_, x0_, x1_ = max(0, dy), min(H, H+dy), max(0, dx), min(W, W+dx); s = np.zeros((H, W), int); sh = np.zeros((H, W), int)
                    s[y0_-dy:y1_-dy, x0_-dx:x1_-dx] = R[y0_:y1_, x0_:x1_]; b = blk(s); e_ = np.where(ok, ((src-b)**2).sum((1, 2)), 1e12) + lam*(0 if mv is None else 0); g = e_ < c
                    if g.any(): c[g] = e_[g]; mv[g] = dy, dx; pm[g] = b[g]
            for i in np.nonzero(c < 1e11)[0]:
                y, x = by[i]+mv[i, 0], bx[i]+mv[i, 1]; hm[i] = HU[y:y+8, x:x+8]
            best = c + hc(hm)
        # intra: exactly what the chip will answer
        C = np.einsum('vy,byx,ux->bvu', fmt.b, src, fmt.b); L = (np.sign(C)*np.floor(np.abs(C)/S + .36)).astype(int); L[:, 0, 0] = np.round(C[:, 0, 0]/S[0, 0])
        zs = L.reshape(N, 64)[:, fmt.z8]
        def coded(L):
            zs = L.reshape(N, 64)[:, fmt.z8]; four = ~((L[:, 4:].any((1, 2))) | (L[:, :, 4:].any((1, 2)))); b_ = np.zeros(N)
            for i in range(N):
                z = L[i].reshape(64)[fmt.z4 if four[i] else fmt.z8]; k = np.nonzero(z[1:])[0]; r = np.diff(k, prepend=-1)-1; b_[i] = eob + (rl[r, np.minimum(np.abs(z[1:][k]), 79)] + 1).sum()
            return four, b_
        def one(l):
            fr = not (l[4:].any() or l[:, 4:].any()); z = l.reshape(64)[fmt.z4 if fr else fmt.z8]; k = np.nonzero(z[1:])[0]; r = np.diff(k, prepend=-1)-1
            return fr, eob + (rl[r, np.minimum(np.abs(z[1:][k]), 79)] + 1).sum()
        four, cb = coded(L); cutoff = np.zeros(N, bool)
        for i in np.nonzero(cb > 200)[0]:                             # a block may take 15 words
            z = L[i].reshape(64); k = [j for j in fmt.z8 if z[j]]
            while cb[i] > 200: cutoff[i] = True; z[k.pop()] = 0; four[i:i+1], cb[i:i+1] = (lambda a, b: (a, b))(*one(L[i]))
        def recon(L, four):
            F = L*(2*Wt)[None]; o = np.zeros((N, 8, 8), int)
            assert np.abs(F).max() < 32768
            for w_ in (False, True):
                if (four == w_).any(): o[four == w_] = fmt.idct(F[four == w_], bool(w_))[0]
            return o
        o = recon(L, four)
        for _ in range(6):                                            # the clamp table reaches from -8 to +24 levels
            bad = (o.reshape(N, -1).min(1) < -128) | (o.reshape(N, -1).max(1) > 383)
            if not bad.any(): break
            L[bad, 1:] = L[bad, 1:]*3//4 if _ < 3 else 0; L[bad, 0, 1:] = 0 if _ > 3 else L[bad, 0, 1:]; four, cb = coded(L); o = recon(L, four)
        ri = fmt.level(o); hi = np.repeat(np.repeat(twant.reshape(N, 2, 2), 4, 1), 4, 2)
        dc = L[:, 0, 0]; pd = np.concatenate([[0], dc[:-1]]); same = (twant == twant[:, :1]).all(1); hb = np.where(same, 2., 1 + 4 + 4*(np.diff(twant, axis=1) != 0).sum(1))
        ib = 8 + cb + dcb[np.minimum(np.abs(dc-pd), 199)] + hb
        Ji = ((src-ri)**2).sum((1, 2)) + terr.min(2).sum(1) + lam*ib; Jm = best + lam*bits.get('mv', 13.); 
        if cut: J0 = J0 + 1e9
        mode = np.stack([J0, Jm, Ji]).argmin(0)
        same_ = (mode == 1) & (pm == p0).all((1, 2)) & (hm == h0).all((1, 2)); mode[same_] = 0
        rec = np.where((mode == 0)[:, None, None], p0, np.where((mode == 1)[:, None, None], pm, ri)); hh = np.where((mode == 0)[:, None, None], h0, np.where((mode == 1)[:, None, None], hm, hi))
        short += (cutoff & (mode == 2)).sum(); new += (mode == 2).sum()
        R = unb(rec); HU = unb(hh); out.append(dict(mode=mode, mv=mv.copy(), L=L.astype(np.int16), four=four, hue=twant, pix=(HU*16+R).astype(np.uint8)))
        lp = lambda a: (a[:-1, :-1]+a[1:, :-1]+a[:-1, 1:]+a[1:, 1:])/4; stat.append(((lp((pal[HU, R]*8.226))-lp(v[f]))**2).mean())
    return out, scenes, 10*np.log10(255**2/np.mean(stat)), short/max(new, 1)
