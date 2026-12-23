"""Builds the tech demo: out/DSPX Tech Demo.sfc, out/DSPXSHOW.BIN and a file for Mesen (game + chip program)"""
import sys, math
import numpy as np
from kit import *
import scenes, art, voice, chip
import music
from snes import patchasm as sasm
T = 65536; tau = 2*math.pi
S = lambda f, per, ph=0: math.sin(tau*(f/per + ph))
ease = lambda x: x*x*(3-2*x)
def box_words(n):
    o = []
    for f in range(n):
        a = f*210 + 5000*S(f, 700); b = 5200 + 9000*S(f, 430) + f*47; g = 1 + .10*S(f, 97)
        s = [58 + 14*S(f, 310), 46 + 16*S(f, 270, .3), 52 + 14*S(f, 350, .6)]; z = 384 + 28*S(f, 260)
        o.append([a, b, *[v*128*g for v in s], z*16, 128 + 26*S(f, 520), 100 + 9*S(f, 380)])
    return o
def sea_words(n):
    o = []; k = 0
    for f in range(n):
        push = 0; node = 24
        if f % 46 == 10: push, node = -230 if k % 2 else 210, 6 + (k*13) % 37; k += 1
        o.append([0x1500 + 0x1300*S(f, 420), node, push, f*170, 178 + 34*S(f, 610, .1), 52 + 16*S(f, 370)])
    return o
def hill_words(n):
    o = []; x, y, h, eye = 300., 800., .02, None
    for f in range(n):
        h += .0065*S(f, 520, .1) + .004*S(f, 233); v = 2.6; x += v*math.sin(h); y -= v*math.cos(h); amp = 6400*min(1, .25 + f/260)
        g = lambda px, py: amp/128*.5*(math.sin(px*128*tau/T) + math.sin(py*192*tau/T))
        want = max(g(x + d*math.sin(h), y - d*math.cos(h)) for d in (20, 60, 100)) + 50; eye = want if eye is None else eye + (want-eye)*.05
        o.append([(x % 1024)*16, (y % 1024)*16, h/tau*T, eye*128, 68*8 + 60*S(f, 300), amp])
    return o
def ball_xy(w):
    """where the chip will put the 64 balls"""
    r = lambda v: np.asarray(v)*tau/T; i = np.arange(64); u = r(w[0] + i*w[1]); v = r(w[2] + i*w[3]); q = w[4]/128 + w[5]/128*np.cos(v); x, y, z = q*np.cos(u), q*np.sin(u), w[6]/128*np.sin(v); a, b = r(w[7]), r(w[8])
    y1, z1 = y*np.cos(a) - z*np.sin(a), y*np.sin(a) + z*np.cos(a); x2, z2 = x*np.cos(b) + z1*np.sin(b), z1*np.cos(b) - x*np.sin(b); s = 4096/(w[9] + z2*16); return w[10]/128 + x2*s*1., w[11]/128 + y1*s, z2
def crowd(w): x, y, z = ball_xy(w); y = np.floor(y).astype(int); c = np.zeros(300, int); [c.__setitem__(slice(v, v+16), c[v:v+16]+1) for v in y]; return c.max()
def ball_words(n, us=135, vs=443, ks=None, quiet=False):
    o = []; ks = ks or [(2, 3, 73, 29, 40), (2, 5, 68, 36, 44), (3, 7, 62, 39, 44), (1, 4, 76, 27, 34), (1, 9, 75, 29, 34), (1, 32, 64, 33, 44), (2, 3, 73, 29, 40)]; per = n//(len(ks)-1) + 1; k = 1.
    for f in range(n):
        i, t = divmod(f, per); t = ease(max(0, min(1, (t/per - .45)/.55))); q = [p*(1-t) + r*t for p, r in zip(ks[i], ks[i+1])]
        mk = lambda k, f=f, q=q: [f*us, q[0]*1024, f*vs, q[1]*1024, q[2]*128, q[3]*128, q[4]*128, k*(11500*S(f, 410)), f*150 + 3000*S(f, 390), 5900, 120*128, 98*128]
        o.append(mk)
    lim = np.ones(n)                                                     # a line holds 17 balls: lean less where they would crowd
    for f in range(0, n, 3):
        while lim[f] > .1 and crowd(o[f](lim[f])) > 16: lim[f] -= .04
        lim[f:f+3] = lim[f]
    p = np.pad(lim, 30, mode="edge"); lo = np.array([p[f:f+61].min() for f in range(n)]); p = np.pad(lo, 30, mode="edge"); sm = np.array([p[f:f+61].mean() for f in range(n)])
    o = [m(k) for m, k in zip(o, sm)]; cr = np.array([crowd(w) for w in o]); print("balls: busiest line holds", cr.max(), "of 17; frames over", int((cr > 17).sum()), "around", sorted({int(f)//40*40 for f in np.nonzero(cr > 17)[0]}), "per", per, "; lean", round(sm.min(), 2), "-", round(sm.max(), 2)); return o
FX, FY = 33*128, 34*128
def flag_words(n):
    o = []; ph = 0
    for f in range(n):
        w = .5 + .5*S(f, 420, .6); ph += 1000 + 700*w; o.append([FX, FY, 40 + 40*w, 10, 34 + 46*w, ph])
    return o
def pack(o): return b"".join((int(round(v)) & 0xFFFF).to_bytes(2, "little") for r in o for v in r)
if __name__ == "__main__":
    p = scenes.make(O); rep = dspx.report(p).splitlines(); print("\n".join(rep[:3]))
    blobs = {}
    def blob(n, b): blobs[n] = bytes(b); return n
    snd = music.build(); blob("SND", snd); cards = {}
    TINT = [(9, 24, 31), (12, 18, 31), (12, 29, 9), (31, 20, 5), (31, 9, 9), (22, 14, 31)]
    TXT = [("box", "1", "SOLID 3D", ["Three faces from two windows and", "three colours, changed on every line", "", "D-pad: push it   A: next show"]), ("sea", "2", "LIGHT AND WATER", ["The chip feeds the screen by itself,", "672 numbers in every frame", "", "D-pad: aim the lamp   A: next show"]),
           ("hills", "3", "ROLLING HILLS", ["The SNES can only turn a flat floor.", "The chip bends it, line by line", "", "D-pad: look around   A: next show"]), ("balls", "4", "64 BALLS IN 3D", ["Turned, placed and sorted by depth,", "then sent straight to the sprites", "", "D-pad: turn them   A: next show"]),
           ("flag", "5", "A REAL FLAG", ["32 points, 52 threads, wind and weight.", "Not one square root is needed", "", "D-pad: change the wind   A: next show"])]
    loads = []; recs = []
    def ld(name, items, pal): loads.append((name, items, blob(name + "_pal", pal)))
    for i, (n, no, t, l) in enumerate(TXT):
        g, m, c = art.card(no, t, l, TINT[i]); blob("c%d_g" % i, g); blob("c%d_m" % i, m); ld("card%d" % i, [(0, "c%d_g" % i), (0x5800, "c%d_m" % i)], c)
        blob("v_" + n, pack(voice.level(voice.encode(voice.load(H/"snd"/(n + ".wav"))))))
    blob("v_end", pack(voice.level(voice.encode(voice.load(H/"snd"/"end.wav")))))
    hud = {}
    g, m, c = art.boxback(); blob("box_g", g); blob("box_m", m); blob("solid", b"\xff\0"*8); blob("zero", bytes(2048)); blob("sh_plain", art.sheet({}))
    HP = [(0, 0, 0)]*112 + art.HUD                                       # sprite colours 7
    ld("box", [(0, "solid"), (0x1000, "box_g"), (0x5800, "box_m"), (0x5C00, "zero"), (0x6000, "sh_plain")], art.pal(list(c) + [(0, 0, 0)]*(128-len(c)) + HP))
    g, m, c = art.sea(); blob("sea_g", g); blob("sea_m", m); ld("sea", [(0, "sea_g"), (0x5800, "sea_m"), (0x6000, "sh_plain")], art.pal(c + [(0, 0, 0)]*112 + HP))
    b, c, full = art.land(); blob("land", b); d, ps = art.glider(); blob("sh_hill", art.sheet(d)); ld("hill", [(0, "land"), (0x6000, "sh_hill")], art.pal([(4, 11, 20)] + c[1:] + [(0, 0, 0)]*(128-len(c)) + ps[0] + HP[16:]))
    g, m, c = art.space(); blob("spc_g", g); blob("spc_m", m); d, ps = art.ball(); blob("sh_ball", art.sheet(d)); ld("ball", [(0, "spc_g"), (0x5800, "spc_m"), (0x6000, "sh_ball")], art.pal(c + [(0, 0, 0)]*112 + sum(ps, []) + HP[64:]))
    g, m, c = art.castle(); blob("cas_g", g); blob("cas_m", m); d, ps = art.flagart(); blob("sh_flag", art.sheet(d)); ld("flag", [(0, "cas_g"), (0x5800, "cas_m"), (0x6000, "sh_flag")], art.pal(c + [(0, 0, 0)]*112 + sum(ps, []) + HP[96:]))
    def textcard(name, title, lines, tint, small, x0=30):
        from PIL import Image, ImageDraw
        g, m, c = art.card("", title, [], tint); im = Image.new("L", (256, 224)); q = ImageDraw.Draw(im); q.fontmode = "1"
        tt = Image.new("L", (256, 224)); w = ImageDraw.Draw(tt); w.text((128, 40), title, fill=255, font=art.fnt(30), anchor="mm"); a = np.array(tt); pic = np.zeros((224, 256), np.uint8); pic[a > 90] = 1; pic[a > 190] = 2; pic[62:64, 28:228] = 1
        for y, l in lines: q.text((x0, y), l, fill=255, font=art.fnt(13))
        pic[np.array(im) > 0] = 3; rows = np.zeros((28, 32), int); rows[:] = 2
        for ty in range(8): rows[ty] = 7-ty
        g, m = art.cut(pic, 2, rows); blob(name + "_g", g); blob(name + "_m", m); blob(name + "_s", art.sheet({})); ld(name, [(0, name + "_g"), (0x5800, name + "_m"), (0x6000, name + "_s")], c[:256] + art.pal([(0, 0, 0)]*112 + art.HUD, 128))
    textcard("none", "DSP-X", [(84, "This demo needs its chip"), (102, "program, DSPXSHOW.BIN."), (120, "It is not loaded.")], TINT[4], 1)
    textcard("endc", "RESULTS", [(76, "CPU time left for a game")] + [(100 + 16*i, t[2].capitalize().replace("3d", "3D")) for i, t in enumerate(TXT)] + [(188, "Shows the chip got through")], TINT[5], 1)
    N = [900, 840, 1080, 1140, 900]; W = [box_words(N[0]), sea_words(N[1]), hill_words(N[2]), ball_words(N[3]), flag_words(N[4])]
    for (n, *_), w in zip(TXT, W): w += [w[-1]]*40; blob("w_" + n, pack(w))
    KI = [(1, 2, 0x1E, "p_box", "box", "ht_all", 0, (0, 1), (260, 260)), (1, 4, 0x06, "p_sea", "sea", "ht_all", 0, (0, 0), (90, 90)), (1, 3, 0x3E, "p_hill", "hill", "ht_hil", 0, (2, 4), (260, 4)), (2, 7, 0, "p_pic", "ball", "ht_all", 8, (8, 7), (260, 260)), (2, 6, 0, "p_flag", "flag", "ht_all", 4, (2, 3), (1, 1))]
    # ---- everything into banks
    size = 0x100000; rom = bytearray(b"\xff"*size); at = {}; free = {b: 0 for b in range(1, size >> 15)}
    for n, b in sorted(blobs.items(), key=lambda t: -len(t[1])):
        assert len(b) <= 0x8000, (n, len(b)); k = next(q for q in free if free[q] + len(b) <= 0x8000); rom[(k << 15) + free[k]:(k << 15) + free[k] + len(b)] = b; at[n] = (0x80 + k) << 16 | 0x8000 + free[k]; free[k] += len(b)
    A = lambda n: f"{at[n] & 0xFFFF},{at[n] >> 16}"; t = []
    for n, items, pl in loads: t.append(f"l_{n}:"); t += [f"        dw {v},{A(b)},{len(blobs[b])}" for v, b in items] + [f"        dw 65535,{A(pl)}"]
    names = ["SOLID 3D", "LIGHT AND WATER", "ROLLING HILLS", "64 BALLS", "REAL FLAG"]
    for i, (k, op, hm, setup, sc, ht, noam, ix, st) in enumerate(KI):
        n = TXT[i][0]; nw = len(W[i][0])*2
        t += [f"r_{i}:  dw {k},{op},{nw},{N[i]},{hm},{setup},{A('w_' + n)},n_{i},l_{sc},l_card{i},{A('v_' + n)},{len(blobs['v_' + n])//20},{ix[0]*2},{ix[1]*2},{st[0]},{st[1]},{ht},{noam}", f"n_{i}:  db " + ",".join(str(ord(x)) for x in names[i]) + ",0"]
    t += [f"s_end:  dw 0,0,0,0,0,0,0,0,0,0,l_endc,{A('v_end')},{len(blobs['v_end'])//20}", "s_none: dw 0,0,0,0,0,0,0,0,0,0,l_none", "scenes: dw r_0,r_1,r_2,r_3,r_4,0", "cpufree: db " + ",".join(str(ord(x)) for x in "CPU FREE") + ",0"]
    hz = []
    for y in (0, 8, 16): v = y//4 + 3; hz += [(0x60 | v - v//4) << 8 | 0x80 | v, 0]
    t += ["haze:   dw " + ",".join(map(str, hz + [0]*6)), "glid:   dw " + ",".join(str(v) for y in (0, 16) for x in (0, 16) for v in ((140 + y) << 8 | 112 + x, 0x3004 + x//8 + y//16*32))]
    src = f"C_SIG = {p.ident[0]}\nC_ID = {p.ident[1]}\nSNDSRC = {at['SND']}\nSNDLEN = {len(snd)}\nFLAGX = {FX}\nFLAGY = {FY}\nRESXY = {(103 << 8) + 196}\nOKXY = {(191 << 8) + 212}\n" + (H/"rom.asm").read_text() + "\n".join(t) + "\n        org $80FFE0\n        dw irq,irq,irq,irq,irq,nmi,irq,irq,irq,irq,irq,irq,irq,irq,reset,irq\n"
    assert (len(snd) + 2) & 255 != 0xC4; end = 0; a = sasm.Asm()
    for pc, bs, raw in a.run(src):
        o = pc & 0x7FFF; assert pc >> 16 == 0x80 and o + len(bs) <= 0x8000; rom[o:o+len(bs)] = bytes(bs); end = max(end, o + len(bs)) if o < 0x7FE0 else end
    rom[0x7FB0:0x7FC0] = bytes(16); rom[0x7FC0:0x7FE0] = b"TECH DEMO".ljust(21) + bytes([0x30, 0, 10, 0, 1, 0, 0, 0, 0, 0, 0])
    rom = dspx.make_rom(bytes(rom), p); (O/"DSPX Tech Demo.sfc").write_bytes(rom); (O/"DSPX Tech Demo (Mesen).sfc").write_bytes(rom + p.image); (O/"nochip.sfc").write_bytes(rom)
    print("code and tables", end, "bytes; data", sum(map(len, blobs.values())), "in", sum(1 for v in free.values() if v), "banks; ROM", len(rom)); (O/"labels.txt").write_text("\n".join(f"{k} {v:X}" for k, v in a.labels.items()))
