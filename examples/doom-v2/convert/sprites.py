"""Pictures of things, weapons and the status bar, baked from the player's own WAD.

Things are stored ready scaled like the walls: for every size a list of columns, each a list of posts (rows above the
foot of the thing, length, address). Weapons become 16 x 16 hardware sprites, the status bar 4-bit tiles."""
import os, math, hashlib
import numpy as np
import bake as bk
from bake import SIZES, SQ, FX, FY, NS

LIGHT = 13
IMIN = 4
# what the engine knows: name: (sprite, radius, height, solid, health, start state)
MON = {3004: "POSS", 9: "SPOS", 3001: "TROO"}
ITEMS = {2011: ("STIM", "A"), 2012: ("MEDI", "A"), 2014: ("BON1", "A"), 2015: ("BON2", "A"), 2018: ("ARM1", "A"), 2019: ("ARM2", "A"),
         2007: ("CLIP", "A"), 2048: ("AMMO", "A"), 2008: ("SHEL", "A"), 2049: ("SBOX", "A"), 2001: ("SHOT", "A"),
         2028: ("COLU", "A"), 48: ("ELEC", "A"), 2035: ("BAR1", "A"), 35: ("CBRA", "A"), 24: ("POL5", "A"), 10: ("PLAY", "W"), 12: ("PLAY", "W"), 15: ("PLAY", "N")}


def find(lv, spr, fr, rot):
    """(lump, mirrored) for a sprite frame seen from rotation 1..8"""
    for n in lv.sprites:
        if n[:4] != spr: continue
        if n[4] == fr and n[5] == "0": return n, False
    for n in lv.sprites:
        if n[:4] != spr: continue
        if n[4] == fr and n[5] == str(rot): return n, False
        if len(n) == 8 and n[6] == fr and n[7] == str(rot): return n, True
    raise KeyError((spr, fr, rot))


def scaled(b, img, left, top, i):
    """columns of [(rows above the foot of the first row, bytes)], columns from the middle to the left edge"""
    s = SIZES[i]["S"] / SQ
    sx = s * FX / FY
    h, w = img.shape
    c0, c1 = math.floor(-left * sx + 0.5), max(math.floor((w - left) * sx + 0.5), math.floor(-left * sx + 0.5) + 1)
    r1, r0 = max(math.floor(top * s + 0.5), 1 + math.floor((top - h) * s + 0.5)), math.floor((top - h) * s + 0.5)
    pal = b.col.pal
    cols = []
    for c in range(c0, c1):
        x0, x1 = left + c / sx, left + (c + 1) / sx
        xs = np.arange(max(0, math.floor(x0)), min(w, max(math.ceil(x1), math.floor(x0) + 1)))
        rows, cov = [], []
        for r in range(r1, r0, -1):
            y0, y1 = top - r / s, top - (r - 1) / s
            ys = np.arange(max(0, math.floor(y0)), min(h, max(math.ceil(y1), math.floor(y0) + 1)))
            if len(xs) == 0 or len(ys) == 0: rows.append(None); continue
            t = img[np.ix_(ys, xs)]
            ok = t >= 0
            rows.append(pal[t[ok]].mean(0) if ok.mean() >= 0.45 else None)
        posts, k = [], 0
        while k < len(rows):
            if rows[k] is None: k += 1; continue
            e = k
            while e < len(rows) and rows[e] is not None: e += 1
            q = b.col.near(np.array(rows[k:e]))
            posts.append((r1 - k, b.col.cm[bk.shade(LIGHT, FY / s), q].astype(np.uint8)))
            k = e
        cols.append(posts)
    return c0, cols


class Sprites:
    def __init__(self, lv, b, cache):
        self.lv, self.b, self.cache = lv, b, cache
        self.lumps = {}
        self.frames = []            # (sprite, letter) by number
        self.key = {}

    def frame(self, spr, fr):
        k = (spr, fr)
        if k not in self.key:
            self.key[k] = len(self.frames); self.frames.append(k)
        return self.key[k]

    def art(self, lump):
        if lump not in self.lumps:
            data = self.lv.wad.lump(lump)
            fn = os.path.join(self.cache, "spr_" + hashlib.md5(data + repr((SIZES, LIGHT, IMIN, 3)).encode()).hexdigest()[:16] + ".npy")
            if os.path.exists(fn): self.lumps[lump] = np.load(fn, allow_pickle=True).item()
            else:
                img, lo, to = self.lv.wad.picture(data)
                self.lumps[lump] = {i: scaled(self.b, img, lo, to, i) for i in range(IMIN, NS)}
                np.save(fn, self.lumps[lump], allow_pickle=True)
        return self.lumps[lump]

    def pack(self, lump, perm, rom, w16):
        """one picture, all sizes, inside one bank: returns its file offset"""
        a = self.art(lump)
        for final in (False, True):
            base = (rom.place(len(out), "things") & 0xFFFF) if final else 0
            if final: at = self._at = rom.last
            out = bytearray(NS * 2)
            for i in range(NS):
                c0, cols = a[max(i, IMIN)]
                if i < IMIN: continue
                if i < 26 and i & 1 and i > IMIN: out[i * 2:i * 2 + 2] = out[i * 2 - 2:i * 2]; continue
                pix = {}
                for posts in cols:
                    for _, px in posts:
                        px = perm[px].tobytes()
                        if px not in pix: pix[px] = len(out); out += px
                lists = []
                for posts in cols:
                    lists.append(len(out))
                    for top, px in posts:
                        out += w16(top, len(px), base + pix[perm[px].tobytes()])
                    out += w16(0x8000)
                out[i * 2:i * 2 + 2] = w16(base + len(out))
                out += w16(len(cols), c0) + w16(*[base + l for l in lists])
            for i in range(IMIN): out[i * 2:i * 2 + 2] = out[IMIN * 2:IMIN * 2 + 2]
        rom.d[at:at + len(out)] = out
        return at


# ------------------------------------------------ colours: the picture needs 8-bit art, 4-bit tiles and 4-bit sprites in one palette
def quant(rgb, n, weight=None):
    """n colours for a list of colours (k-means on the distinct ones)"""
    u, c = np.unique(rgb.reshape(-1, 3), axis=0, return_counts=True)
    if len(u) <= n: return np.concatenate([u, np.repeat(u[:1], n - len(u), 0)]).astype(float)
    c = np.sqrt(c.astype(float))
    cen = [u[np.argmax(c)].astype(float)]
    for _ in range(n - 1):
        d = np.min([((u - q) ** 2).sum(1) for q in cen], 0) * c
        cen.append(u[np.argmax(d)].astype(float))
    cen = np.array(cen)
    for _ in range(12):
        k = np.argmin(((u[:, None] - cen[None]) ** 2).sum(2), 1)
        for j in range(n):
            if (k == j).any(): cen[j] = np.average(u[k == j], axis=0, weights=c[k == j])
    return cen


def palette(lv, counts, rows):
    """counts: pixels per game colour. rows: {palette row: 15 colours}. Returns (new number of every game colour, 256 x RGB)"""
    P = lv.palette.astype(float)
    out = np.zeros((256, 3)); used = np.zeros(256, bool)
    used[0] = True                                  # black behind everything
    for r, c in rows.items():
        out[r * 16 + 1:r * 16 + 16] = c; used[r * 16 + 1:r * 16 + 16] = True
    perm = np.zeros(256, int)
    need = [i for i in np.argsort(-counts) if counts[i] > 0 and P[i].sum() > 0]
    free = [i for i in range(1, 256) if not used[i]]
    lost = 0
    for i in need:
        d = ((out - P[i]) ** 2).sum(1); d[~used] = 1e9
        j = int(np.argmin(d))
        if d[j] <= (30 if len(free) > 60 else 90 if len(free) > 20 else 200) or not free:
            perm[i] = j; lost += counts[i] * (d[j] > 150)
        else:
            j = free.pop(0); out[j] = P[i]; used[j] = True; perm[i] = j
    return perm.astype(np.uint8), out, len(need), len(free), f'{100 * lost / counts.sum():.2f}% of pixels'


def tiles4(ix):
    """8x8 colour numbers 0..15 -> 32 bytes"""
    o = bytearray()
    for a, b in ((1, 2), (4, 8)):
        for y in range(8):
            o.append(sum(((ix[y, x] & a) > 0) << (7 - x) for x in range(8)))
            o.append(sum(((ix[y, x] & b) > 0) << (7 - x) for x in range(8)))
    return bytes(o)


def resize(rgb, mask, w, h):
    H0, W0 = rgb.shape[:2]
    out, om = np.zeros((h, w, 3)), np.zeros((h, w), bool)
    for y in range(h):
        for x in range(w):
            y0, y1, x0, x1 = y * H0 / h, (y + 1) * H0 / h, x * W0 / w, (x + 1) * W0 / w
            a = slice(int(y0), max(int(math.ceil(y1 - 1e-6)), int(y0) + 1)); c = slice(int(x0), max(int(math.ceil(x1 - 1e-6)), int(x0) + 1))
            m = mask[a, c]
            if m.mean() >= 0.5: om[y, x] = True; out[y, x] = rgb[a, c][m].mean(0)
    return out, om


def fit_row(px, mask, pals):
    """best palette for a tile: (row number in pals, colour numbers 1..15, 0 where not drawn)"""
    best = None
    for k, p in enumerate(pals):
        d = ((px[..., None, :] - p) ** 2).sum(-1)
        e = np.where(mask, d.min(-1), 0).sum()
        if best is None or e < best[0]: best = (e, k, np.where(mask, d.argmin(-1) + 1, 0))
    return best[1], best[2]


def tileset(tiles, npal):
    """tiles: list of (px 8x8x3 or 16x16x3, mask). Shares npal palettes of 15 colours between them. Returns palettes, [(palette, numbers)]"""
    use = [i for i, (p, m) in enumerate(tiles) if m.any()]
    red = [tiles[i][0][tiles[i][1]][:, 0].mean() - tiles[i][0][tiles[i][1]][:, 1:].mean() for i in use]
    order = np.argsort(red)
    grp = {use[int(o)]: k * npal // len(use) for k, o in enumerate(order)}
    pals = None
    for _ in range(8):
        pals = [quant(np.concatenate([tiles[i][0][tiles[i][1]] for i in use if grp[i] == g] or [np.zeros((1, 3))]), 15) for g in range(npal)]
        new = {i: fit_row(tiles[i][0], tiles[i][1], pals)[0] for i in use}
        if new == grp: break
        grp = new
    return pals, [fit_row(p, m, pals) if m.any() else (0, np.zeros(m.shape, int)) for p, m in tiles]


class Hud:
    """status bar 28 x 4 tiles with three number fields and a face"""
    COLS = [(0, 48, 32), (48, 104, 40), (104, 143, 24), (143, 179, 24), (179, 236, 40), (236, 320, 64)]
    NUMS = [1, 2, 3, 5, 6, 7, 16, 17, 18]             # tile columns of ammo, health, armour
    FACES = ["STFST01", "STFOUCH0", "STFST11", "STFST21", "STFST31", "STFST41", "STFDEAD0"]

    def __init__(self, lv):
        P = lv.palette.astype(float)
        pic = lambda n: lv.wad.picture(lv.wad.lump(n))
        rgbm = lambda im: (P[np.maximum(im, 0)], im >= 0)
        bar, _, _ = pic("STBAR"); arms, lo, to = pic("STARMS")
        bar = bar.copy(); bar[0:arms.shape[0], 104:104 + arms.shape[1]] = arms
        bg = np.concatenate([resize(P[np.maximum(bar[:, a:b], 0)], np.ones((32, b - a), bool), w, 32)[0] for a, b, w in self.COLS], 1)
        cells = []                                     # (px, mask) of every 8x8 tile
        self.map = []

        def cut(img):
            r = []
            for y in range(0, img.shape[0], 8):
                for x in range(0, img.shape[1], 8):
                    cells.append((img[y:y + 8, x:x + 8], np.ones((8, 8), bool))); r.append(len(cells) - 1)
            return r

        def over(x, y, w, h, n):
            c, m = resize(*rgbm(pic(n)[0]), w, h)
            o = bg[y:y + h, x:x + w].copy(); o[m] = c[m]; return o
        for x, n in ((64, "STTPRCNT"), (152, "STTPRCNT")): bg[1:15, x:x + 8] = over(x, 1, 8, 14, n)
        self.map = cut(bg)
        self.dig = []
        for c in self.NUMS:
            for d in range(10):
                t = bg[0:16, c * 8:c * 8 + 8].copy(); t[1:15] = over(c * 8, 1, 8, 14, f"STTNUM{d}")
                self.dig += cut(t)
            self.dig += cut(bg[0:16, c * 8:c * 8 + 8])
        self.face = []
        for f in self.FACES:
            t = bg[0:32, 96:120].copy(); t[1:32] = over(96, 1, 24, 31, f)
            self.face += cut(t)
        self.pals, fit = tileset(cells, 3)
        self.tiles, self.num, seen = bytearray(), [], {}
        for k, ix in fit:
            t = tiles4(ix)
            if t not in seen: seen[t] = len(self.tiles) // 32; self.tiles += t
            self.num.append(seen[t] | (k + 1) << 10)
        assert len(self.tiles) // 32 <= 384, len(self.tiles) // 32


class Guns:
    """weapon pictures as lists of 16x16 hardware sprites"""
    FR = [["PISGA0"], ["PISGB0", "PISFA0"], ["PISGC0"], ["PISGB0"],
          ["SHTGA0"], ["SHTGA0", "SHTFA0"], ["SHTGB0"], ["SHTGC0"]]

    def __init__(self, lv, view_top):
        P = lv.palette.astype(float)
        cells, where = [], []
        for f, lumps in enumerate(self.FR):
            full = np.full((168, 320), -1, np.int16)
            for l in lumps:
                im, lo, to = lv.wad.picture(lv.wad.lump(l))
                x, y = 1 - lo, 16 - to
                for r in range(im.shape[0]):
                    for c in range(im.shape[1]):
                        if im[r, c] >= 0 and 0 <= y + r < 168 and 0 <= x + c < 320: full[y + r, x + c] = im[r, c]
            px, m = resize(P[np.maximum(full, 0)], full >= 0, 224, 144)
            ys, xs = np.nonzero(m)
            y0, x0 = ys.min(), xs.min()
            px = np.pad(px, ((0, 32), (0, 32), (0, 0))); m = np.pad(m, ((0, 32), (0, 32)))
            for y in range(y0, ys.max() + 1, 16):
                for x in range(x0, xs.max() + 1, 16):
                    if m[y:y + 16, x:x + 16].any():
                        cells.append((px[y:y + 16, x:x + 16], m[y:y + 16, x:x + 16])); where.append((f, x + 16, y + view_top))
        self.pals, fit = tileset(cells, 3)
        seen, self.vram, self.lists = {}, bytearray(16384), [[] for _ in self.FR]
        for (f, x, y), (k, ix) in zip(where, fit):
            q = [tiles4(ix[a:a + 8, b:b + 8]) for a in (0, 8) for b in (0, 8)]
            t = b"".join(q)
            if t not in seen:
                n = len(seen); assert n < 128, "too many weapon sprites"
                seen[t] = (n % 8) * 2 + (n // 8) * 32
                for d, z in zip((0, 1, 16, 17), q): a = (seen[t] + d) * 32; self.vram[a:a + 32] = z
            self.lists[f].append((x, y - 1, seen[t] & 0xFF, 0x30 | k << 1 | seen[t] >> 8))
        self.used = len(seen)
        assert max(map(len, self.lists)) <= 32, max(map(len, self.lists))


# ------------------------------------------------ what things are and do: (frame letter, ticks at 30 a second, action, next)
ACT = {n: i * 2 for i, n in enumerate(["none", "look", "chase", "face", "shoot", "shoot3", "claw", "fall", "boom", "ball"])}


def game_tables(lv, skill):
    """states, kinds and the things of the level"""
    states, names, kinds, kindno = [], {}, [], {}
    todo = []

    def st(name, spr, fr, tics, act, nxt):
        names[name] = len(states); states.append([(spr, fr), tics, ACT[act], nxt])
    st("gone", "BON1", "A", 0, "none", "gone")
    for m, hp, sp in (("POSS", 20, 3), ("SPOS", 30, 3), ("TROO", 60, 3)):
        st(m + "stand", m, "A", 9, "look", m + "stand2"); st(m + "stand2", m, "B", 9, "look", m + "stand")
        for k, f in enumerate("AABBCCDD"): st(f"{m}run{k}", m, f, sp, "chase", f"{m}run{(k + 1) % 8}")
        a = {"POSS": "shoot", "SPOS": "shoot3", "TROO": "claw"}[m]
        st(m + "atk0", m, "E", 8, "face", m + "atk1"); st(m + "atk1", m, "F", 7, a, m + "atk2")
        st(m + "atk2", m, "G" if m == "TROO" else "E", 7, "face", m + "run0")
        st(m + "pain", m, "H" if m == "TROO" else "G", 5, "none", m + "run0")
        d = "IJKLM" if m == "TROO" else "HIJKL"
        for k, f in enumerate(d): st(f"{m}die{k}", m, f, 5 if k < 4 else 0, "fall" if k == 1 else "none", f"{m}die{min(4, k + 1)}")
    st("BAR1a", "BAR1", "A", 0, "none", "BAR1a")
    for k, f in enumerate("BCDE"): st(f"BEXP{k}", "BEXP", f, 4 if k < 3 else 8, "boom" if k == 1 else "fall" if k == 0 else "none", f"BEXP{k + 1}" if k < 3 else "gone")

    def kind(name, r, h, fl, hp, s, see="gone", pain="gone", die="gone", atk="gone", pick=0, val=0):
        kindno[name] = len(kinds); kinds.append((r, h, fl, hp, s, see, pain, die, atk, pick, val))
    for m, hp in (("POSS", 20), ("SPOS", 30), ("TROO", 60)):
        kind(m, 20, 56, 7, hp, m + "stand", m + "run0", m + "pain", m + "die0", m + "atk0")
    kind("BAR1", 10, 42, 3, 20, "BAR1a", "BAR1a", "BAR1a", "BEXP0")
    pick = {2011: (1, 10), 2012: (1, 25), 2014: (2, 1), 2015: (3, 1), 2018: (4, 100), 2019: (4, 200), 2007: (5, 10), 2048: (5, 50), 2008: (6, 4), 2049: (6, 20), 2001: (7, 8)}
    for n, (s, f) in ITEMS.items():
        if n == 2035: continue
        st(f"i{n}", s, f, 0, "none", f"i{n}")
        kind(f"i{n}", 20 if n in pick else 16, 16, 8 if n in pick else (1 if n in (2028, 48, 35) else 0), 0, f"i{n}", pick=pick.get(n, (0, 0))[0], val=pick.get(n, (0, 0))[1])
    th = []
    for x, y, a, n, fl in lv.things:
        if fl & 16 or not fl & skill: continue
        k = MON.get(n) or ("BAR1" if n == 2035 else f"i{n}" if n in ITEMS else None)
        if k is None: continue
        th.append((x, y, ((a + 22) // 45) % 8, kindno[k]))
    snd = {"POSSatk1": "PISTOL", "SPOSatk1": "SHOTGN", "TROOatk1": "CLAW", "POSSpain": "POPAIN", "SPOSpain": "POPAIN", "TROOpain": "POPAIN",
           "POSSdie1": "PODTH1", "SPOSdie1": "PODTH1", "TROOdie1": "BGDTH1", "BEXP0": "BAREXP"}
    game_tables.sounds = {names[k]: v for k, v in snd.items()}
    return states, names, kinds, th
