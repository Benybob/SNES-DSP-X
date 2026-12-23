"""Puts the ROM together: level tables, art, sound, engine and chip program. Called by make_doom.py."""
import hashlib
import os, sys, math, struct, re, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
KIT = os.path.join(ROOT, "..", "..")
WORK = os.path.join(KIT, "build", "doom-v2")
sys.path[:0] = [HERE, os.path.join(KIT, "dspx"), KIT, os.path.join(ROOT, "engine")]
from pathlib import Path
import numpy as np
import dspx, mapdata as md, bake as bk, ref, pvs
from bake import W, H
from snes import patchasm as asm

w16 = lambda *v: b"".join(struct.pack("<H", int(x) & 0xFFFF) for x in v)
REFS = {"abs": "HZERO", "fc": "HFC", "ff": "HFF", "bc": "HBC", "bf": "HBF"}


COPIES, EXTRA = (0x818000, 0x818A80, 0x81A400), 0x1000
FASTLEN = 0x0A80


class Rom:
    def __init__(self, banks=64):
        self.d = bytearray(b"\0" * (banks << 16))
        self.free = [[0, 0x8000]] + [[b << 16, (b + 1) << 16] for b in range(1, banks)]
        self.log = {}

    def place(self, n, kind=""):
        """n bytes inside one bank; returns the file offset"""
        assert n <= 65536, (kind, n)
        best = min((f for f in self.free if f[1] - f[0] >= n), key=lambda f: f[1] - f[0], default=None)
        if best is None: raise SystemExit(f"ROM is full ({kind}, {n} bytes; {sum(f[1]-f[0] for f in self.free)} left in pieces)")
        a = best[0]; best[0] += n
        self.log[kind] = self.log.get(kind, 0) + n
        self.last = a
        return a

    def put(self, data, kind=""):
        a = self.place(len(data), kind)
        self.d[a:a + len(data)] = data
        return a


sn = lambda a: 0xC00000 + a          # file offset -> SNES address


def build(lv, title, out, skill=4, bench=False):
    t0 = time.time()
    sc = ref.Scene(lv)
    b = sc.b
    rom = Rom()
    if not bench: rom.free[1:2] = [[0x10000, 0x18000], [0x18000 + FASTLEN, 0x20000]]      # the same engine once more, with the quick port code
    if bench: rom.free[1:2] = [[0x10000, 0x18000 - EXTRA], [COPIES[2] - 0x800000, 0x20000]]     # two more copies of the engine in bank $81
    room = rom.place(0x10000) if bench else 0              # kept free before the walls fill everything
    sym = dict(W=W, H=H)
    # ---- sound: one block for the sound chip's whole memory (a bank of its own)
    import sound
    drv = open(os.path.join(ROOT, "sound", "player.bin"), "rb").read()
    def get(n):
        g = lv.wad.lump(n); return bytes(g) if isinstance(g, (bytes, bytearray)) else lv.wad.at(g)
    mus_ = "D_" + (lv.name if lv.name != "TEST" else "E1M1")
    key = hashlib.md5(drv + open(sound.__file__, "rb").read() + mus_.encode()).hexdigest()[:16]
    os.makedirs(os.path.join(WORK, "cache"), exist_ok=True)
    fn = os.path.join(WORK, "cache", f"snd_{key}.bin")
    if not os.path.exists(fn): open(fn, "wb").write(sound.image(get, mus_, drv))
    spc = open(fn, "rb").read()
    a_ = rom.put(spc, "sound"); sym.update(SPC=sn(a_), SPCW=sn(a_) & 0xFFFF, SPCLEN=len(spc), **{"S_" + n: i + 1 for n, i in sound.FXNO.items()})
    # magnified walls: one routine per step, copied to WRAM so its end can be set. A stored row that covers several rows of the
    # screen is read once. Tables say for every row where the routine starts it, where it writes it, and which stored row it shows.
    near, tE, tS, tR = bytearray(), [], [], []
    for k in range(1, bk.KMAX + 1):
        rows = ref.near_rows(k)
        for y in range(H):
            tE.append(len(near))
            if y == 0 or rows[y] != rows[y - 1]: near += bytes([0xB9]) + w16(rows[y])
            tS.append(len(near)); tR.append(rows[y])
            near += bytes([0x85, 0x80])
        tE.append(len(near)); tS.append(len(near)); tR.append(0)
        near += b"\x6b"
    if len(near) & 1: near += b"\0"
    sym["NEARROM"] = sn(rom.put(bytes(near), "common tables")); sym["NEARLEN"] = len(near)
    a_ = rom.place(len(tE) * 6, "common tables")
    for n_, t_ in (("NROWE", tE), ("NROWS", tS), ("NROWR", tR)):
        rom.d[a_:a_ + len(t_) * 2] = w16(*t_); sym[n_] = sn(a_); a_ += len(t_) * 2
    # ---- things, weapons, status bar; then one palette for everything
    import sprites as sp
    S = sp.Sprites(lv, b, os.path.join(WORK, "cache"))
    states, snames, kinds, things = sp.game_tables(lv, skill)
    hud, guns = sp.Hud(lv), sp.Guns(lv, 24)
    lumps = set()
    for (spr, fr), *_ in states:
        S.frame(spr, fr)
        for r_ in range(1, 9): lumps.add(sp.find(lv, spr, fr, r_)[0])
    cnt = np.zeros(256)
    add = lambda x: np.add(cnt, np.bincount(np.asarray(x).reshape(-1), minlength=256), out=cnt)
    for i in range(len(b.mats)):
        for q in sc.bytes(i): add(q)
    for l_ in lumps:
        for i, (c0, cols) in S.art(l_).items():
            for c in cols:
                for _, px in c: add(px)
    for (flat, L) in b.planes:
        for h in ref.HCLASS: add(ref.plane_ramp(b, flat, L, h))
    add(ref.sky_bytes(b))
    perm, rgb, need, left, lost = sp.palette(lv, cnt, {**{k + 1: p for k, p in enumerate(hud.pals)}, **{k + 8: p for k, p in enumerate(guns.pals)}})
    print(f"colours used by the picture {need}, places left {left}, merged badly {lost}; weapon sprites {guns.used}; status tiles {len(hud.tiles) // 32}")
    # ---- wall art, biggest first
    parts = []
    for i, m in enumerate(b.mats):
        f, n = sc.bytes(i)
        parts += [(len(f) + len(n), i, len(f), perm[np.concatenate([f, n])])]
    small = []
    # fixed tables that want a bank of their own first
    ramps = {}
    rb = bytearray()
    for (flat, L), k in b.planes.items():
        ramps[(flat, L)] = len(rb)
        for h in ref.HCLASS: rb += perm[ref.plane_ramp(b, flat, L, h)].tobytes()
    if len(rb) > 65536: raise SystemExit("too many floor and light pairs")
    sym["RAMPS"] = sn(rom.put(bytes(rb), "floor ramps"))
    sym["SKY"] = sn(rom.put(perm[ref.sky_bytes(b)].tobytes(), "sky"))
    # ---- records of walls
    recs, recB, recA = {}, {}, {}
    A, Bp = bytearray(), []
    progs = {}
    master, polys = pvs.master(lv, b, sc.vis)

    def recb(r):
        k = (r.line, r.side)
        if k not in recB:
            recB[k] = len(Bp); Bp.append(r)
        return recB[k]

    def reca(s0, s1):
        k = (s0, s1)
        if k not in recA:
            recA[k] = len(recA)
            recb(b.segrec[s0])
        return recA[k]

    def walk(ops):
        for o in ops:
            if o[0] == "seg": reca(o[1], o[2])
            elif o[0] == "node": walk(o[2]); walk(o[3])
    for ops in master.values(): walk(ops)
    na = len(recA) * 16
    RB = 56
    segs = rom.place(na + RB * len(Bp), "wall records")
    for n, i, near, data in sorted(parts, key=lambda p: -p[0]):
        a = rom.put(data.tobytes(), "walls")
        b.mats[i].far, b.mats[i].near = a, a + near
    base0 = segs & 0xFFFF
    rom_things = {l_: S.pack(l_, perm, rom, w16) for l_ in sorted(sorted(lumps), key=lambda l_: -sum(len(px) for c in S.art(l_)[bk.NS - 1][1] for _, px in c))}
    import engine_cpu
    cput = engine_cpu.tables(sym, rom, sn, b, w16)

    def matrec(p):
        if p is None: return b"\0" * 20 + w16(0x40, 0)
        m = b.mats[p.mat]
        return w16(m.Wd // 16, p.k * 16, m.V * 16, (m.far & 0xFFFF) - bk.CY + 3, m.V2 * 16,
                   (m.near & 0xFFFF) - bk.base(m.V2, m.Wd, bk.SPLIT) - bk.CY + 3, m.cut * 16, m.imax, m.Wd * 4 - 1,
                   0xC0 + (m.far >> 16), DPV[REFS[p.ref]], cput + p.mat * bk.NS * 4)
    SEC = 8
    recdat = bytearray()
    for (s0, s1), i in recA.items():
        r1, r2 = b.segrec[s0], b.segrec[s1]
        recdat += w16(r1.x1, r1.y1, r2.x2, r2.y2, r1.dx, r1.dy, r1.u, base0 + na + RB * recb(r1))
    for r in Bp:
        solid = r.back < 0
        u, l = (r.mid, None) if solid else (r.up, r.lo)
        kind = (0 if solid else 1) | (2 if lv.sectors[r.front].cfl == md.SKY else 0) | (4 if u else 0) | (8 if l else 0)
        fl = 0 if solid else (1 if r.sky else 0) | (2 if r.up is None else 0) | (4 if r.lo is None else 0)
        recdat += w16(r.front * SEC, 0xFFFF if solid else r.back * SEC, kind, fl) + matrec(u) + matrec(l)
    rom.d[segs:segs + len(recdat)] = recdat
    sym["SEGA"] = sn(segs & ~0xFFFF)
    # ---- drawing programs
    # One list for each subsector and each eighth of a turn. Its words name blocks; a block is a subsector and its walls.
    ptr = bytearray()
    cache, blocks = {}, {}

    def facing(ops, d):
        r = []
        for o in ops:
            if o[0] == "node":
                x, y = facing(o[2], d), facing(o[3], d)
                r += [("node", o[1], x, y)] if x and y else x + y
            elif o[-1] >> 2 * d & 3: r.append(o)
        return r
    psize = 0
    for i, d in [(i, d) for i in range(len(lv.ssecs)) for d in range(pvs.DIRS // 2)]:
        code = bytearray()

        def emit(ops):
            cur = []

            def flush():
                if cur:
                    c_ = w16(*cur, 0xFFFF)
                    if c_ not in blocks: blocks[c_] = sum(map(len, blocks))
                    code.extend(w16(blocks[c_])); cur.clear()
            for o in ops:
                if o[0] == "seg":
                    if not cur: cur.append(0xFFFE)
                    cur.append(recA[(o[1], o[2])] * 16)
                elif o[0] == "sub": flush(); cur.append(o[1] * 2)
                else:
                    flush()
                    code.extend(w16(0xC000 | o[1] * 2)); at = len(code)
                    code.extend(w16(0, 0))
                    emit(o[2]); code.extend(w16(0xFFFF))
                    code[at:at + 2] = w16(len(code))
                    emit(o[3]); code.extend(w16(0xFFFF))
                    code[at + 2:at + 4] = w16(len(code))
            flush()
        emit(facing(master[i], d)); code += w16(0xFFFF)
        c = bytes(code)
        if c not in cache: cache[c] = rom.put(c, "drawing programs")
        ptr += (sn(cache[c])).to_bytes(3, "little")
    sym["PROGPTR"] = sn(rom.put(bytes(ptr), "level tables"))
    blk = b"".join(blocks); assert len(blk) < 0x8000 and na < 0x8000, (len(blk), na)
    sym["BLK"] = sn(rom.put(blk, "drawing programs"))
    sym["SEGOFS"] = base0
    def art():
        sym["GUNT"] = sn(rom.put(bytes(guns.vram), "weapon and status art")); sym["GUNTW"] = sym["GUNT"] & 0xFFFF
        sym["HUDT"] = sn(rom.put(bytes(hud.tiles), "weapon and status art")); sym["HUDTW"] = sym["HUDT"] & 0xFFFF; sym["HUDTLEN"] = len(hud.tiles)
    if bench:
        import json
        rom.free += [[room, room + 0x10000], [0x18000 - EXTRA, 0x18000]]
        art()
        way = json.load(open(os.path.join(ROOT, "engine", "bench_path.json")))
        way += [way[-1]] * 2
        sym["BPATH"] = sn(rom.put(w16(*[v for x, y, a, f in way for v in (x, y, a, (0x8000 if f & 1 else 0) | (0x80 if f & 2 else 0))]), "benchmark")); sym["BPATHT"] = (len(way) - 3) * 4
    # ---- level tables
    sec = b"".join(w16(s.floor * 16, s.ceil * 16, (sym["RAMPS"] & 0xFFFF) + (0 if s.cfl == md.SKY else ramps[(s.cfl, b.secL[i])]),
                       (sym["RAMPS"] & 0xFFFF) + (0 if s.ffl == md.SKY else ramps[(s.ffl, b.secL[i])])) for i, s in enumerate(lv.sectors))
    ctr = {}
    for l in lv.lines:
        for sd in (l.right, l.left):
            if sd >= 0: ctr.setdefault(lv.sides[sd].sec, []).extend([lv.verts[l.v1], lv.verts[l.v2]])
    sym["SECXY"] = sn(rom.put(w16(*[int(v) for i in range(len(lv.sectors)) for v in ((lambda p: ((min(q[0] for q in p) + max(q[0] for q in p)) / 2, (min(q[1] for q in p) + max(q[1] for q in p)) / 2))(ctr.get(i, [(0, 0)])))]), "level tables"))
    sym["SECROM"] = sn(rom.put(sec, "level tables")); sym["SECBYTES"] = len(sec)
    nod = b""
    for x, y, dx, dy, r, l in lv.nodes:
        n = math.hypot(dx, dy)
        ch = lambda c: 0x8000 | (c & 0x7FFF) * 2 if c & 0x8000 else c * 16
        nod += w16(x * 4, y * 4, round(dx / n * 32767), round(dy / n * 32767), ch(r), ch(l), 0, 0)
    sym["NODES"] = sn(rom.put(nod, "level tables")); sym["ROOT"] = (len(lv.nodes) - 1) * 16
    sssec = []
    for c, f in lv.ssecs:
        s = lv.segs[f]; l = lv.lines[s.line]
        sssec.append(lv.sides[l.right if s.side == 0 else l.left].sec * SEC)
    sym["SSECSEC"] = sn(rom.put(w16(*sssec), "level tables"))
    lin = b""
    LN = 32
    for l in lv.lines:
        a, c = lv.verts[l.v1], lv.verts[l.v2]
        n = math.hypot(c[0] - a[0], c[1] - a[1])
        lin += w16(a[0], a[1], round((c[0] - a[0]) / n * 32767), round((c[1] - a[1]) / n * 32767), min(a[0], c[0]), max(a[0], c[0]), min(a[1], c[1]), max(a[1], c[1]),
                   lv.sides[l.right].sec * SEC, 0xFFFF if l.left < 0 else lv.sides[l.left].sec * SEC, l.flags, l.special, l.tag, n, 0, 0)
    sym["LINES"] = sn(rom.put(lin, "level tables"))
    bm = lv.blockmap
    bw, bh = bm[2], bm[3]
    lists = bytearray(); ofs = []
    seen = {}
    for k in range(bw * bh):
        o = bm[4 + k]; ls = []
        while bm[o] != 0xFFFF:
            if not (o == bm[4 + k] and bm[o] == 0 and lv.name != "TEST"): ls.append(bm[o])
            o += 1
        c = w16(*[x * LN for x in ls], 0xFFFF)
        if c not in seen: seen[c] = len(lists); lists += c
        ofs.append(seen[c])
    bma = rom.place(bw * bh * 2 + len(lists), "level tables")
    rom.d[bma:bma + bw * bh * 2 + len(lists)] = w16(*[(bma & 0xFFFF) + bw * bh * 2 + o for o in ofs]) + lists
    sym.update(BLOCKS=sn(bma), BLKBANK=sn(bma) & 0xFF0000, BLKX=md_s16(bm[0]) & 0xFFFF, BLKY=md_s16(bm[1]) & 0xFFFF, BLKW=bw, BLKH=bh)
    # moving sectors: tag, sector, lowest floor, highest ceiling (or floor), spare
    tags = b""
    for i in sorted(b.dyn):
        s_, r = lv.sectors[i], b.rng[i]
        door = r[3] > s_.ceil or s_.ceil == s_.floor
        tags += w16(s_.tag if s_.tag else 0x7FFE, i * SEC, r[0] * 16, (r[3] if door else s_.floor) * 16, 0)
    sym["TAGS"] = sn(rom.put(tags + w16(0xFFFF, 0, 0, 0, 0), "level tables"))
    sym["USES"] = sn(rom.put(w16(*[i * LN for i, l in enumerate(lv.lines) if l.special in (1, 11, 31, 26, 27, 28)], 0xFFFF), "level tables"))
    st = [t for t in lv.things if t[3] == 1][0]
    sym.update(STARTX=st[0] & 0xFFFF, STARTY=st[1] & 0xFFFF, STARTA=int(st[2] * 65536 / 360) & 0xFFFF)
    # ---- common tables
    sn_ = [max(-32767, min(32767, round(math.sin(i * math.pi / 1024) * 32768))) for i in range(2048 + 512)]
    sym["SINE"] = sn(rom.put(w16(*sn_), "common tables")); sym["COSINE"] = sym["SINE"] + 1024
    sym["HTAB"] = sn(rom.put(w16(*[ref.bk_hclass(h) * H for h in range(512)]), "common tables"))
    pal = np.clip(np.round(rgb), 0, 255).astype(int)
    sym["PALETTE"] = sn(rom.put(w16(*[(int(r) >> 3) | (int(g) >> 3) << 5 | (int(bb) >> 3) << 10 for r, g, bb in pal]), "common tables"))
    # ---- things
    at = {l_: rom_things[l_] for l_ in lumps}
    frm = bytearray()
    for spr, fr in S.frames:
        for r_ in range(1, 9):
            l_, mir = sp.find(lv, spr, fr, r_)
            frm += w16(at[l_] & 0xFFFF, 0xC0 + (at[l_] >> 16) | mir << 8)
    sym["FRMT"] = sn(rom.put(bytes(frm), "game tables"))
    sym["STATES"] = sn(rom.put(w16(*[v for (sf, t, a, nx) in states for v in (S.key[sf] * 32, t, a, snames[nx] * 8)]), "game tables"))
    sym["KINDS"] = sn(rom.put(w16(*[v for k in kinds for v in (*k[:4], *[snames[n] * 8 for n in k[4:9]], *k[9:])]), "game tables"))
    sym["KTROO"] = 22 * 2
    sym["STSND"] = sn(rom.put(w16(*[sound.FXNO[sp.game_tables.sounds[i]] + 1 if i in sp.game_tables.sounds else 0 for i in range(len(states))]), "game tables"))
    tb = b""
    for x, y, d_, k in things:
        ss_ = md.find_ssec(lv, x, y); tb += w16(x, y, d_, k * 22, ss_ * 2, sssec[ss_])
    assert len(things) * 28 <= 0xD00, len(things)
    sym["THROM"] = sn(rom.put(tb + w16(0x8000), "game tables"))
    sym["MAGK"] = sn(rom.put(w16(*[round(256 * bk.RATIO ** k) for k in range(bk.KMAX + 1)]), "game tables"))
    sym["MAGT"] = sn(rom.put(w16(*[min(H, max(0, 36 + (1 if y >= 36 else -1) * (abs(y - 36) * round(256 * bk.RATIO ** k) >> 8))) for k in range(1, bk.KMAX + 1) for y in range(H)]), "game tables"))
    sym["MAGB"] = sn(rom.put(w16(*[k * H * 2 for k in range(bk.KMAX)]), "game tables"))
    sym["MAGI"] = sn(rom.put(w16(*[round(256 * bk.RATIO ** -k) for k in range(bk.KMAX + 1)]), "game tables"))
    # weapons: picture, ticks, pellets, next
    ws = [(0, 1, 0, 0), (0, 1, 0, 0), (0, 2, 0, 3), (1, 5, 1, 4), (2, 3, 0, 5), (3, 4, 0, 1),
          (4, 1, 0, 0), (4, 2, 0, 8), (5, 5, 7, 9), (4, 2, 0, 10), (6, 4, 0, 11), (7, 9, 0, 12), (6, 4, 0, 13), (4, 4, 0, 6)]
    sym["WSTATES"] = sn(rom.put(w16(*[v for p_, t, f, n in ws for v in (p_ * 2, t, f, n * 8)]), "game tables"))
    sym.update(W_PIST=8, W_PFIRE=16, W_SHOT=48, W_SFIRE=56)
    ga = rom.place(sum(2 + 4 * len(l_) for l_ in guns.lists), "game tables")
    gl, gp = bytearray(), []
    for l_ in guns.lists:
        gp.append((ga & 0xFFFF) + len(gl)); gl += w16(len(l_)) + b"".join(bytes(o) for o in l_)
    rom.d[ga:ga + len(gl)] = gl
    sym["GUNL"] = sn(ga) & 0xFF0000; sym["GUNS"] = sn(rom.put(w16(*gp), "game tables"))
    if not bench: art()
    sym["HUDM"] = sn(rom.put(w16(*[hud.num[c] for c in hud.map]), "game tables"))
    sym["DIGITS"] = sn(rom.put(w16(*[hud.num[c] for c in hud.dig]), "game tables"))
    fa = sn(rom.put(w16(*[hud.num[c] for c in hud.face]), "game tables"))
    sym["FACEB"] = fa & 0xFF0000; sym["FACESW"] = fa & 0xFFFF
    sym["BLANKT"] = len(hud.tiles) // 32
    # ---- benchmark: places, the recorded way, letters and the number's sprites
    if bench:
        import engine_bench as eb, json
        sym["SSHN"] = len(lv.ssecs) * 2
        V = {n: (x, y, round(a * 65536 / 360) & 0xFFE0) for n, x, y, a in ref.VIEWS[lv.name]}
        sym["BENCH"] = 1; sym["BSPOTT"] = 150
        sym["BSPOT"] = sn(rom.put(w16(*[v for n in eb.SPOTS for v in V[n]]), "benchmark"))
        fl_ = {n: lv.sectors[lv.sides[(lambda l, g: l.right if g.side == 0 else l.left)(lv.lines[lv.segs[lv.ssecs[md.find_ssec(lv, *V[n][:2])][1]].line], lv.segs[lv.ssecs[md.find_ssec(lv, *V[n][:2])][1]])].sec].floor for n in eb.SPOTS}
        hs_, all_ = [], 0
        rot = lambda h, v: ((h << 1 & 0xFFFF) + (h >> 15) + int(v)) & 0xFFFF
        for n in eb.SPOTS:                                # the right pictures, from the reference renderer
            h_ = 0
            for v in np.frombuffer(perm[sc.render(V[n][0], V[n][1], fl_[n] + 41, V[n][2], {})].astype(np.uint8).tobytes(), "<u2"): h_ = rot(h_, v)
            hs_.append(h_); all_ = rot(all_, h_)
        sym["BHASH"] = sn(rom.put(w16(*hs_), "benchmark")); sym["BHALL"] = all_; sym["BBUILD"] = eb.BUILD
        tx_, at_ = eb.texts(); sym["BNTX"] = sn(rom.put(tx_, "benchmark")); sym.update(at_)
        pg_, ps_, fs_ = eb.pages(eb.addresses()); sym["BTEXT"] = sn(rom.put(pg_, "benchmark"))
        sym["BPAGES"] = sn(rom.put(w16(*ps_), "benchmark")); sym["BFIELDS"] = sn(rom.put(w16(*fs_), "benchmark")); sym["BLOSTT"] = sn(rom.put(b"LOST", "benchmark"))
        sym["BFONT"] = sn(rom.put(eb.font(), "benchmark"))
        sym["BTXC"] = int(((pal.astype(float) - (255, 235, 150)) ** 2).sum(1).argmin())
        k_ = max(range(3), key=lambda k: np.array(guns.pals[k], float).sum(1).max()); gp_ = np.array(guns.pals[k_], float)
        lite, dark = 1 + int(gp_[1:].sum(1).argmax()), 1 + int(gp_[1:].sum(1).argmin()); tl = []
        for j, c in enumerate(eb.cells(np)):
            n = guns.used + j; assert n < 128; t_ = (n % 8) * 2 + (n // 8) * 32; ix = np.choose(c, (0, lite, dark)).astype(np.uint8)
            for d, (a, b_) in zip((0, 1, 16, 17), ((0, 0), (0, 8), (8, 0), (8, 8))): guns.vram[(t_ + d) * 32:(t_ + d) * 32 + 32] = sp.tiles4(ix[a:a + 8, b_:b_ + 8])
            tl.append((0x30 | k_ << 1 | t_ >> 8) << 8 | t_ & 255)
        rom.d[(sym["GUNT"] - 0xC00000):(sym["GUNT"] - 0xC00000) + len(guns.vram)] = guns.vram
        sym["BOTILE"] = sn(rom.put(w16(*tl), "benchmark"))
        xs_ = (20, 28, 34, 40, 54, 70, 176, 192); sym["BOPOS"] = sn(rom.put(w16(*[v for x in xs_ for v in (26 << 8 | x, 0)]), "benchmark"))
    # ---- chip program
    p = dspx.build(Path(ROOT) / "chip" / "doom.toml", Path(WORK) / "chip")
    sym["DSPX_ID"] = p.ident[1]; sym["DSPX_SIG"] = p.ident[0]
    # ---- code
    import engine, json
    Path(out).mkdir(parents=True, exist_ok=True)
    json.dump(sym, open(Path(out) / "sym.json", "w"))
    copies = []
    if 1:
        for k_, (c_, lab) in enumerate((("fast", "FARFAST"), ("wait", "FARWAIT"))[:2 if bench else 1]):
            a_ = asm.Asm(); ch_ = a_.run(engine.source(sym, c_, COPIES[k_])); copies.append((c_, a_, ch_))
            top_ = max(pc + len(bs) for pc, bs, _ in ch_); print('copy', c_, top_ - COPIES[k_]); assert top_ <= (COPIES[k_ + 1] if bench else COPIES[0] + FASTLEN)
            for pc, bs, _ in ch_: rom.d[pc & 0x3FFFFF:(pc & 0x3FFFFF) + len(bs)] = bytes(bs)
        for (c_, a_, _), lab in zip(copies, ("FARFAST", "FARWAIT")): sym[lab] = a_.labels["far_draw"]
        Path(out).mkdir(parents=True, exist_ok=True); json.dump({c_: a_.labels for c_, a_, _ in copies}, open(Path(out) / "copies.json", "w"))
    text = engine.source(sym)
    a = asm.Asm()
    chunks = a.run(text)
    import engine_bench; assert a.labels["v_th"] == engine_bench.addresses().get("TH80", 0x808005)
    end = max(pc + len(bs) for pc, bs, _ in chunks)
    for pc, bs, _ in chunks:
        o = pc & 0x3FFFFF if (pc >> 16) >= 0xC0 else (pc & 0x3F0000) | (pc & 0xFFFF)
        rom.d[o:o + len(bs)] = bytes(bs)
    assert end <= 0x80FFB0, hex(end)
    h = 0xFFC0
    rom.d[h:h + 21] = b"DOOM".ljust(21)
    rom.d[h + 0x15:h + 0x1C] = bytes([0x31, 0x02 if bench else 0x00, 0x0C, 3 if bench else 0, 1, 0, 0])
    vec = lambda n: a.labels[n] & 0xFFFF
    for o, n in ((0xFFEE, "v_irq"), (0xFFFC, "v_reset"), (0xFFEA, "v_rti"), (0xFFE6, "v_brk" if bench else "v_rti"), (0xFFE4, "v_rti"), (0xFFFE, "v_rti"), (0xFFFA, "v_rti")):
        rom.d[o:o + 2] = w16(vec(n))
    game = dspx.make_rom(bytes(rom.d), p)
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    (out / "DSPXDMV2.sfc").write_bytes(game)
    (out / "DSPXDMV2.BIN").write_bytes(p.image)
    (out / "DSPXDMV2 (Mesen).sfc").write_bytes(game + p.image)
    json.dump(a.labels, open(out / "labels.json", "w"))
    open(out / "listing.txt", "w").write("\n".join(f"{pc:06X} {' '.join(f'{x:02X}' for x in bs):<14} {raw}" for pc, bs, raw in chunks))
    print("code", end - 0x808000, "bytes;", ", ".join(f"{k} {v}" for k, v in rom.log.items()), "; free", sum(f[1] - f[0] for f in rom.free), f"; {time.time() - t0:.1f} s")
    np.save(out / "rgb.npy", pal.astype(np.uint8))
    np.save(out / "perm.npy", perm)
    return perm


def md_s16(v):
    return v - 65536 if v & 0x8000 else v


# direct page addresses the records point at
DPV = dict(HZERO=0x40, HFC=0x42, HFF=0x44, HBC=0x46, HBF=0x48)
