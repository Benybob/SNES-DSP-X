"""More shows for the chip: hills, flag, balls, sea light, voice"""
import chip
from chip import *

# ======================================================================= rolling hills on a Mode 7 floor
TOP = 48; SKY = 24
ZT = []
z = 46*16.0
while z < 730*16: ZT.append(z); z *= 1.0625
def hill_tables(): return [("z_tab", [v for q in reversed(ZT) for v in (round(368640*16/q), round(q))]), ("sc_tab", [128 << e for e in range(5)]), ("zz_tab", [1440 << e for e in range(5)])]
def hills():
    g = chip.g; CX, CY, HD, CH, HOR, AMP, SN, CS, Y0, G0, H0, YB, RP_, Z, H1, Y1, G1, DT, T, DF, SH, E, TMP, R_, L_ = range(0xC0, 0xD9)
    g.t += ["", "; ======== hills on a Mode 7 floor: the whole landscape is marched in vertical blank ========",
        ".command HILLS cmd_hills in=6 out=* : x, y (1/16 pixel), heading, height of the eye (1/128), horizon line * 8, height of the hills; then 224 lines of 6 words"]
    g.lab("cmd_hills"); g.args(CX, 6)
    g.get("a", HD); g.ld("b", SN); g.e("call sico")
    g.ld("a", 224); g.put(YB, "a"); g.ld("a", -8000); g.put(Y0, "a"); g.ld("a", 0); g.put(H0, "a"); g.ld("a", "z_tab"); g.opi("add", "a", 2*len(ZT)-1)
    g.lab("hl_s"); g.e("mov a, rp"); g.put(RP_, "a"); g.e("mov rom, k | rpdec", "mov rom, tr"); g.put(Z, "k"); g.put(G1, "tr")
    # height here: two waves over the map
    g.mul(None, SN); g.op("add", "a", CX); g.e("or b, b", "shl1 a", "shl1 a", "shl1 a", "call wsin"); g.put(TMP, "a")
    g.mul(Z, CS); g.op("sub", "a", CY); g.e("or b, b", "shl1 a", "shl1 a", "mov a, tr", "shl1 a", "add tr, a", "call wsin", "shr1 a", "mov a, b"); g.get("a", TMP); g.e("shr1 a", "sub b, a", "mov a, k"); g.mul(None, AMP); g.put(H1, "a")
    # where that is on the screen, in 1/8 lines
    g.e("mov a, tr"); g.get("a", CH); g.e("sub tr, a", "mov a, k"); g.mul(None, G1); g.op("add", "a", HOR); g.ld("tr", TOP*8); g.e("sub tr, a", "jnsa0 .+2", "ld 0, a", "add tr, a"); g.put(Y1, "a")
    # sunny side: slope towards the lamp, on the same scale near and far
    g.get("a", H1); g.op("sub", "a", H0); g.e("mov a, k"); g.get("l", G1); g.ld("a", 64); g.e("add m, a", "shr1 a", "shr1 a", "shr1 a", "shr1 a"); g.put(SH, "a")
    g.get("a", Y0); g.op("sub", "a", Y1); g.e("jza hl_n", "jsa0 hl_n")                 # going down: hidden
    g.e("ld 4096, tr", "call norm"); g.put(E, "b"); g.e("call recip"); g.put(R_, "a")
    g.get("a", G1); g.op("sub", "a", G0); g.e("shl1 a"); g.put(DF, "a")
    g.get("a", YB); g.e("dec a"); g.put(L_, "a"); g.e("or b, b", "shl1 a", "shl1 a", "shl1 a", "mov a, tr"); g.get("a", Y0); g.e("sub tr, a", "call hl_t"); g.put(T, "a"); g.ld("a", 8); g.e("call hl_t"); g.put(DT, "a")
    # every line this piece of ground shows on: 1 / depth is straight there
    g.lab("hl_f"); g.get("a", L_); g.e("mov a, b", "or b, b", "shl1 a", "shl1 a", "shl1 a"); g.op("sub", "a", Y1); g.e("jsa0 hl_n"); g.mul(DF, T); g.op("add", "a", G0); g.e("or b, b", "shl1 a", "shl1 a", "shl1 a"); g.op("or", "a", SH)
    g.e("mov a, k", "mov b, a"); g.put(YB, "b"); g.opi("sub", "a", TOP); g.e("jsa0 hl_n", "mov a, dp", "mov k, ram"); g.d = None; g.get("a", T); g.op("add", "a", DT); g.put(T, "a"); g.get("a", L_); g.e("dec a"); g.put(L_, "a"); g.e("jmp hl_f")
    g.lab("hl_n")
    for a, b in ((Y1, Y0), (G1, G0), (H1, H0)): g.get("a", a); g.put(b, "a")
    g.get("a", RP_); g.e("dec a", "dec a", "mov a, b"); g.opi("sub", "a", "z_tab"); g.e("jsa0 hl_sky", "mov b, a", "jmp hl_s")
    g.lab("hl_sky"); g.get("a", YB); g.opi("sub", "a", TOP); g.lab("hl_sk"); g.e("dec a", "jsa0 hl_go", "mov a, dp", "ld 0, tr", "mov tr, ram", "jmp hl_sk")
    # ---- the lines
    LI, S_, Z_, G_, V_, U_ = 0xB0, 0xB1, 0xB2, 0xB3, 0xB4, 0xB5
    g.lab("hl_go"); g.ld("a", SKY); g.put(LI, "a"); g.mul(CY, "#2048"); g.opi("add", "a", 16-SKY); g.put(0xE5, "a")
    g.lab("hl_l"); g.get("a", LI); g.opi("sub", "a", TOP); g.e("jsa0 hl_air", "mov a, dp", "mov ram, a", "or a, a", "jza hl_air"); g.d = None
    g.e("mov a, k", "ld 7, tr", "and tr, a"); g.put(V_, "a"); g.e("ld 4096, l", "ld 0, a", "add m, a", "ld 0x1FFF, tr", "and tr, a", "mov a, k", "ld 256, l", "mov a, b", "ld 15, a", "sub m, a", "jnsa0 .+2", "ld 0, a"); g.op("add", "a", V_); g.put(V_, "a")
    g.e("mov b, a", "ld 4096, tr", "call norm"); g.put(U_, "b"); g.e("call recip"); g.get("a", U_); g.opi("add", "a", "sc_tab"); g.e("mov a, rp", "mov rom, l", "ld 0, b", "add m, b"); g.put(S_, "b")
    g.get("a", U_); g.opi("add", "a", "zz_tab"); g.e("mov a, rp", "mov rom, l", "ld 0, b", "add m, b"); g.put(Z_, "b")
    g.mul(S_, CS); g.put(0xE0, "a"); g.mul(None, SN); g.put(0xE2, "a"); g.ld("b", 15); g.op("and", "b", CX); g.mul(Z_, None, None); g.ld("a", 0); g.e("mov b, a", "add m, a"); g.put(0xE1, "a")
    g.get("l", CS); g.ld("a", 15); g.op("and", "a", CY); g.e("sub m, a"); g.put(0xE3, "a"); g.get("a", V_); g.e("jmp hl_c")
    g.lab("hl_air"); g.d = None; g.ld("a", 0); g.put(0xE0, "a"); g.put(0xE2, "a"); g.ld("a", 64); g.op("sub", "a", CX); g.put(0xE1, "a"); g.ld("a", 64); g.op("sub", "a", CY); g.put(0xE3, "a"); g.get("a", LI); g.e("shr1 a", "shr1 a"); g.opi("add", "a", 3)
    # haze and light: a fixed colour, blue strongest
    g.lab("hl_c"); g.e("mov a, tr", "mov a, b", "shr1 a", "shr1 a", "sub b, a", "not a", "inc a", "xchg a", "or tr, a"); g.opi("or", "a", 0x6080); g.put(0xE4, "a")
    g.line_wait(); g.dp(0xE0); g.e(*sum([["mov ram, drq | dpinc", "jrqm .+0"] for _ in range(5)], []), "mov ram, drq"); g.d = 0xE5; g.get("a", 0xE5); g.e("dec a"); g.line_wait(); g.put(0xE5, "a")
    g.get("a", LI); g.e("inc a"); g.put(LI, "a"); g.opi("sub", "a", 224); g.e("jnza hl_l", "jmp main")
    # A * 2^E * 4 * R: a part of the piece, 16384 = all of it
    g.lab("hl_t"); g.get("b", E); g.e("inc b", "inc b"); g.lab("hl_t1"); g.e("dec b", "jcb hl_t2", "or b, b", "shl1 a", "jmp hl_t1"); g.lab("hl_t2"); g.e("mov a, k"); g.mul(None, R_); g.e("ret")

# ======================================================================= DMA pulls 32 sprites a time straight out of here
def stream():
    g = chip.g; one = lambda x: g.e("mov ram, drq | dpx 4", "jrqm .+0", f"mov ram, drq | dpx {x} | dpinc", "jrqm .+0")
    g.t += ["", "; 32 sprites in rows of 8 from A on: x and y, then tile and colours 40 further. DMA fetches 8 at a time;", "; inside a row there is one step between words, no more."]
    g.lab("s32"); g.e("ld 4, b"); g.lab("s8"); g.e("mov a, dp")
    for i in range(8): one(4)
    g.e("ld 8, tr", "add tr, a", "dec b", "jnzb s8", "ret")

# ======================================================================= a flag of 8 x 4 points
PAIRS = [(r*8+c, r*8+c+1) for r in range(4) for c in range(7)] + [(r*8+c, r*8+c+8) for r in range(3) for c in range(8)]
SP = 1856
def flag_tables(): return [("pair_tab", [v for a, b in PAIRS for v in (a, b)])]
def flag():
    g = chip.g; PX, PY, WI, WE, GA, GP, CO, I = 0xB0, 0xB1, 0xB2, 0xB3, 0xB4, 0xB5, 0xB6, 0xB7
    g.t += ["", "; ======== a flag: 32 points, 52 threads, no square root ========",
        ".command RAISE cmd_raise in=2 out=1 : hang the flag at x, y (1/128 pixel)", ".command FLY cmd_fly in=6 out=64 : pole x, y, wind, weight, gust, gust angle; then 32 sprites of 2 words"]
    g.lab("cmd_raise"); g.args(PX, 2); g.ld("a", 31); g.lab("ra_l"); g.put(I, "a"); g.e("ld 7, tr", "and tr, a", "mov a, k", f"ld {SP//2}, l", "nop"); g.get("a", PX); g.e("add n, a", "mov a, b"); g.get("dp", I); g.d = None; g.e("mov b, ram | dpx 8", "mov b, ram"); g.d = None
    g.get("a", I); g.e("shr1 a", "shr1 a", "shr1 a", "mov a, k"); g.get("a", PY); g.e("add n, a", "mov a, b"); g.get("a", I); g.point(0x40); g.e("mov b, ram | dpx 8", "mov b, ram"); g.d = None; g.get("a", I); g.e("dec a", "jnsa0 ra_l", "ld 0, a", "jmp reply")
    g.lab("cmd_fly"); g.args(PX, 6)
    # the gust runs along the cloth: 8 forces
    g.ld("a", 7); g.lab("fl_g"); g.put(I, "a"); g.e("xchg a", "mov a, k", "ld 0xFFF6, l"); g.get("a", GP); g.e("add n, a", "call wsin", "mov a, k"); g.mul(None, GA); g.e("mov a, b"); g.get("a", I); g.point(0xA0); g.e("mov b, ram"); g.d = None; g.get("a", I); g.e("dec a", "jnsa0 fl_g")
    # every point keeps going as it went
    g.ld("a", 31); g.lab("fl_m"); g.put(I, "a"); g.e("ld 7, tr", "and tr, a"); g.point(0xA0); g.e("mov ram, b"); g.d = None; g.op("add", "b", WE); g.e("mov b, trb"); g.get("tr", WI); g.get("dp", I); g.d = None
    for x, t in ((4, "tr"), (0, "trb")): g.e("mov ram, a | dpx 8", "mov a, k", "add k, a", f"sub ram, a", f"add {t}, a", "mov k, ram | dpx 8", f"mov a, ram | dpx {x}")
    g.get("a", I); g.e("dec a", "jnsa0 fl_m")
    g.ld("a", 4); g.lab("fl_r"); g.put(CO, "a"); g.e("call fl_pin"); g.ld("a", "pair_tab"); g.opi("add", "a", 2*len(PAIRS)-1); g.e("mov a, rp")
    g.t += PULL.splitlines()
    g.d = None; g.get("a", CO); g.e("dec a", "jnza fl_r", "call fl_pin")
    # to sprites; the slope of the cloth picks one of four shades
    g.ld("a", 31); g.lab("fl_o"); g.put(I, "a"); g.e("mov a, dp", "mov ram, k | dpx 4", "mov ram, trb", "call xy8", "mov a, b"); g.d = None
    g.get("a", I); g.point(0x20); g.e("mov b, ram"); g.d = None; g.get("a", I); g.e("mov a, b", "ld 7, tr", "and tr, a", "xor tr, a", "jnza .+2", "dec b", "mov b, a"); g.point(0x41); g.e("mov ram, b", "dec a", "mov a, dp"); g.d = None; g.e("sub ram, b", "shr1 b"); g.opi("and", "b", 0xFE00)
    g.get("a", I); g.e("ld 0x18, tr", "and tr, a"); g.op("add", "a", I); g.e("or b, b", "shl1 a"); g.opi("add", "a", 0x2400); g.e("add a, b"); g.get("a", I); g.point(0x60); g.e("mov b, ram"); g.d = None
    g.get("a", I); g.e("dec a", "jnsa0 fl_o", "ld 0x20, a", "call s32", "jmp main")
    g.lab("fl_pin"); g.get("a", PX); g.get("b", PY); g.ld("tr", SP)
    for r in range(4): g.d = None; g.dp(8*r); g.e("mov a, ram | dpx 4", "mov b, ram", "add tr, b"); g.d = None
    g.e("ret")

PULL = """fl_p:
    mov rp, tr
    mov rom, dp | rpdec
    mov ram, k | dpx 4
    mov ram, l
    mov rom, dp
    mov k, a
    sub ram, a | dpx 4
    mov l, b
    sub ram, b
    mov a, trb              ; across
    mov b, rp               ; down; the table pointer is the last free register
    or b, b
    shl1 a
    shl1 a
    shl1 a
    shl1 b
    shl1 b
    shl1 b
    mov a, k
    mov a, l
    ld 6728, a              ; the square of a thread, 14.5 pixels
    sub m, a | mov b, k
    mov b, l
    ld 2048, b              ; never more than a quarter of the way
    sub m, a
    add b, a
    jnsa0 .+2
    ld 0, a
    sub b, a
    mov a, b
    shr1 b
    shr1 b
    add b, a
    mov a, k
    mov trb, l
    ld 0, a
    add m, a | mov rp, l
    ld 0, b
    add m, b
    mov a, k
    mov b, l
    mov tr, rp
    mov rom, dp | rpdec
    add ram, a
    mov a, ram | dpx 4
    add ram, b
    mov b, ram
    mov rom, dp | rpdec
    mov ram, a
    sub k, a
    mov a, ram | dpx 4
    mov ram, b
    sub l, b
    mov b, ram
    mov rp, a
    ld pair_tab, tr
    sub tr, a
    jnsa0 fl_p
"""

def mm(k, l, acc="a", o="add"): chip.g.mul(k, l, None); chip.g.e(f"{o} m, {acc}")

# ======================================================================= 64 balls, in order of depth
def balls():
    g = chip.g; U0, US, V0, VS, RA, RB, RC, AL, BE, CZ, CX, CY = range(0x40, 0x4C); SA, CA, SB, CB, I, U, V, SU, CU, SV, CV, RR, X, Y, Z, Y1, Z1, X2, Z2, T, J, W = range(0xC0, 0xD6)
    g.t += ["", "; ======== 64 balls on a bent ring, sorted by depth while they are made ========",
        ".command BALLS cmd_balls in=12 out=128 : u, u step, v, v step, ring, tube across, tube along (1/128 pixel), turn a, turn b, distance (1/16), middle x, y; then twice 32 sprites, nearest first"]
    g.lab("cmd_balls"); g.args(U0, 8); g.args(BE, 4)
    for ang, s_, c_ in ((AL, SA, CA), (BE, SB, CB)):
        g.get("a", ang); g.ld("b", s_); g.e("call sico")
    g.get("a", U0); g.put(U, "a"); g.get("a", V0); g.put(V, "a"); g.ld("a", 0)
    g.lab("bl_n"); g.put(I, "a")
    for ang, s_, c_ in ((U, SU, CU), (V, SV, CV)):
        g.get("a", ang); g.ld("b", s_); g.e("call sico")
    g.get("a", RA); mm(RB, CV); g.put(RR, "a"); g.mul(RR, CU); g.put(X, "a"); g.mul(None, SU); g.put(Y, "a"); g.mul(RC, SV); g.put(Z, "a")
    g.mul(Y, CA); mm(Z, SA, "a", "sub"); g.put(Y1, "a"); g.mul(Y, SA); mm(Z, CA); g.put(Z1, "a")
    g.mul(X, CB); mm(Z1, SB); g.put(X2, "a"); g.mul(Z1, CB); mm(X, SB, "a", "sub"); g.e("shr1 a", "shr1 a", "shr1 a"); g.put(Z2, "a")
    g.op("add", "a", CZ); g.e("call recip"); g.get("l", Y1); g.get("a", CY); g.e("add m, a", "mov a, trb"); g.get("l", X2); g.get("a", CX); g.e("add m, a", "mov a, k", "call xy8"); g.put(W, "a")
    g.get("a", Z2); g.e("shr1 a"); g.opi("and", "a", 0xFE00); g.opi("add", "a", 0x2400); g.put(T, "a")
    # make room: the farther ones move one place back
    g.get("a", I)
    g.lab("bl_i"); g.put(J, "a"); g.e("dec a", "jsa0 bl_p", "call bl_a", "mov ram, k"); g.d = None; g.e("mov dp, a", "mov a, trb"); g.get("tr", Z2); g.e("mov k, a", "sub tr, a", "jsa0 bl_p", "mov trb, dp", "mov none, none | dpx 2", "mov ram, l | dpx 4", "mov ram, b"); g.d = None
    g.get("a", J); g.e("call bl_a", "mov k, ram | dpx 2", "mov l, ram | dpx 4", "mov b, ram"); g.d = None; g.get("a", J); g.e("dec a", "jmp bl_i")
    g.lab("bl_p"); g.get("k", Z2); g.get("l", W); g.get("b", T); g.get("a", J); g.e("call bl_a", "mov k, ram | dpx 2", "mov l, ram | dpx 4", "mov b, ram"); g.d = None
    g.get("a", U); g.op("add", "a", US); g.put(U, "a"); g.get("a", V); g.op("add", "a", VS); g.put(V, "a"); g.get("a", I); g.e("inc a", "ld 64, tr", "xor tr, a", "jza bl_s", "xor tr, a", "jmp bl_n")
    g.lab("bl_s"); g.e("ld 0x20, a", "call s32", "ld 0xA0, a", "call s32", "jmp main")
    g.lab("bl_a"); g.e("ld 32, tr", "sub tr, a", "jsa0 .+2", "ld 0x80, tr", "add tr, a", "mov a, dp", "ret")

# ======================================================================= the sea: a searchlight, a kite and 48 springs of water
def sea():
    g = chip.g; ANG, NODE, PUSH, KA, KX, KY, A_, RAD, MX, MY, VPT, LI = range(0xF0, 0xFC)
    g.t += ["", "; ======== the sea: two shapes of light, and 48 springs of water ========",
        ".command SEA cmd_sea in=6 out=* : lamp angle, spring to push, how hard, kite angle, kite x, y; then 224 lines of 3 words"]
    g.lab("cmd_sea"); g.args(ANG, 6); g.get("a", NODE); g.get("b", PUSH); g.point(0x40); g.e("add ram, b", "mov b, ram"); g.d = None
    g.t += WATER.splitlines()
    g.ld("a", 0xC8); g.put(VPT, "a"); g.ld("a", 60); g.put(MX, "a"); g.ld("a", 70); g.put(MY, "a"); g.ld("a", 0); g.put(RAD, "a"); g.e("call cnr"); g.ld("a", 240); g.put(RAD, "a")
    g.get("a", ANG); g.opi("sub", "a", 0x200); g.e("call cnr"); g.get("a", ANG); g.opi("add", "a", 0x200); g.e("call cnr"); g.ld("a", 0); g.put(RAD, "a"); g.e("call cnr"); g.ld("a", 0x80); g.e("call shape")
    g.ld("a", 0xC8); g.put(VPT, "a"); g.ld("a", 34); g.put(RAD, "a"); g.get("a", KX); g.put(MX, "a"); g.get("a", KY); g.put(MY, "a"); g.get("a", KA)
    g.lab("se_k"); g.e("call cnr"); g.get("a", A_); g.opi("add", "a", 0x4000); g.put(A_, "a"); g.get("b", VPT); g.ld("tr", 0xD0); g.e("xor tr, b", "jnzb se_k"); g.ld("a", 0xA0); g.e("call shape"); g.ld("a", 0)
    g.lab("se_l"); g.put(LI, "a"); edges4(0x80); g.e("call pack"); g.put(0xE1, "a"); edges4(0xA0); g.e("call pack"); g.put(0xE2, "a")
    g.get("a", LI); g.opi("sub", "a", 128); g.e("jnsa0 .+2", "ld 0, a", "shr1 a", "mov a, dp", "mov ram, a", "shr1 a", "shr1 a", "shr1 a"); g.d = None; g.put(0xE3, "a")
    g.line_wait(); g.dp(0xE1); g.e("mov ram, drq | dpinc", "jrqm .+0", "mov ram, drq | dpinc", "jrqm .+0", "mov ram, drq"); g.d = None
    g.get("a", LI); g.e("inc a", "ld 224, tr", "xor tr, a", "jza se_x", "xor tr, a", "jmp se_l"); g.lab("se_x"); g.line_wait(); g.e("jmp main")
    # a corner at angle A, RAD away from the middle
    g.lab("cnr"); g.put(A_, "a"); g.opi("add", "a", 0x4000); g.e("call wsin", "mov a, k"); g.get("l", RAD); g.get("a", MX); g.e("add m, a"); g.get("dp", VPT); g.d = None; g.e("mov a, ram"); g.get("a", A_); g.e("call wsin", "mov a, k"); g.get("l", RAD); g.get("a", MY); g.e("add m, a", "mov a, b")
    g.get("a", VPT); g.e("inc a", "mov a, dp", "mov b, ram", "inc a"); g.d = None; g.put(VPT, "a"); g.e("ret")
    g.t += """; TR and TRB to one word, left end low, right end high; nothing on this line: 00FF
pack:
    mov trb, a
    or a, a
    jsa0 pk_none
    mov tr, a
    ld 255, k
    sub k, a
    jsa0 pk_some
    jnza pk_none
pk_some:
    mov tr, a
    call clamp
    mov a, tr
    mov trb, a
    call clamp
    xchg a
    or tr, a | ret
pk_none:
    ld 0x00FF, a
    ret
clamp:
    or a, a
    jnsa0 .+2
    ld 0, a
    mov a, l
    sub k, a
    jsa0 .+2
    mov k, l
    mov l, a | ret""".splitlines(); g.d = None

WATER = """    ld 1, b
wv_loop:
    mov b, dp
    mov ram, k
    mov b, a
    inc a
    mov a, dp
    mov ram, tr
    dec a
    dec a
    mov a, dp
    mov ram, a | dpx 4
    sub ram, a              ; where the one above was before it moved
    add tr, a
    sub k, a
    sub k, a
    shr1 a
    shr1 a
    mov a, trb
    ld 0x40, tr
    mov b, a
    add tr, a
    mov a, dp
    mov trb, a
    add ram, a
    mov a, k
    ld 32100, l
    ld 0, a
    add m, a
    mov a, ram
    mov b, dp
    add ram, a
    mov a, ram
    inc b
    mov b, a
    ld 47, tr
    xor tr, a
    jnza wv_loop"""

# ======================================================================= a voice
def voice_tables():
    rs = range(2, 13)
    return [("rng_tab", [min(32767, int(7*2**(r-1))) for r in rs]), ("q_tab", [v for r in rs for v in (2**(r-2), 2**(16-r), 2**(r-2))])]
def voice():
    g = chip.g; g.t += ["", "; ======== a throat: 10 words make 20 ms of speech, packed the way the sound chip plays it ========"] + VOICE.splitlines(); g.d = None
VOICE = """.equ GAIN  0x30
.equ PITCH 0x31
.equ PCNT  0x32
.equ SEED  0x33
.equ DEEM  0x34
.equ PEAK  0x35
.equ BLK   0x36
.equ F0    0x38
.equ QDEC  0x3C
.equ PREV  0x3D
.command SPEAK cmd_speak in=10 out=50 : 8 numbers for the throat, loudness, pitch; ten sound blocks of 5 words out
cmd_speak:
    ld 0x01, dp
    call rd4
    call rd4
    ld GAIN, dp
    call read_dp
    call read_dp
    ld BLK, dp
    ld 10, a
    mov a, ram
sp_block:
    ld PEAK, dp
    ld 0, a
    mov a, ram
    ld 0x20, a
sp_sample:
    ld F0, dp
    mov a, ram
    ld PITCH, dp
    mov ram, a | dpinc
    or a, a
    jza sp_hiss
    mov ram, b
    dec b
    jnzb sp_quiet
    mov a, ram
    ld GAIN, dp
    mov ram, a
    jmp sp_throat
sp_quiet:
    mov b, ram
    ld 0, a
    jmp sp_throat
sp_hiss:
    ld SEED, dp
    mov ram, a
    or b, b
    shl1 a
    jnca .+3
    ld 0x002D, tr
    xor tr, a
    mov a, ram
    ld GAIN, dp
    or a, a
    mov ram, a
    jnsa0 .+2
    not a
sp_throat:
    ld 0x08, dp
sp_tube:
    mov ram, k | dpx 1
    mov ram, l
    sub m, a | mov l, b
    mov a, l | dpinc
    add m, b
    mov b, ram | dpdec | dpx 1
    mov none, none | dpdec
    jdpln0 sp_tube
    ld 0x11, dp
    mov a, ram
    ld DEEM, dp
    mov ram, k
    ld 29491, l
    add m, a
    mov a, ram
    ld F0, dp
    mov ram, dp
    mov a, ram
    ld PREV, dp
    mov ram, k
    mov a, ram
    ld 30720, l
    sub m, a
    jnsa0 .+3
    not a
    inc a
    mov a, tr
    ld PEAK, dp
    sub ram, a
    jsa0 .+2
    mov tr, ram
    ld F0, dp
    mov ram, a
    inc a
    ld 0x30, tr
    xor tr, a
    jza sp_pack
    xor tr, a
    jmp sp_sample
sp_pack:
    ld PEAK, dp
    mov ram, k
    ld rng_tab, tr
    ld 0, b
sp_rng:
    mov b, a
    add tr, a
    mov a, rp
    mov k, a
    inc b
    sub rom, a
    jnsa0 sp_rng
    mov b, a
    inc a
    xchg a
    .rept 4
    shr1 a
    .endr
    ld 4, tr
    or tr, a
    call write_word
    mov b, a
    ld q_tab, tr
    add tr, a
    add b, a
    add b, a
    dec a
    mov a, rp
    ld QDEC, dp
    mov ram, k
    ld 0x20, dp
sp_q:
    mov rp, tr
    ld 30720, l
    ld 0, a
    add m, a
    mov a, trb
    mov ram, a
    sub trb, a
    add rom, a | rpdec
    mov a, k
    mov rom, l | rpdec
    ld 0, a
    add m, a
    mov a, k
    mov k, ram | dpinc
    mov rom, l
    ld 0, a
    add n, a
    add trb, a
    mov a, k
    mov tr, rp
    jdpln0 sp_q
    ld QDEC, dp
    mov k, ram
    ld 15, tr
    ld 0x20, dp
sp_w:
    .rept 4
    mov ram, a | dpinc
    and tr, a
    shl1 b
    shl1 b
    shl1 b
    shl1 b
    or a, b
    .endr
    xchg b
    mov b, drq
    jrqm .+0
    jdpln0 sp_w
    ld BLK, dp
    mov ram, a
    dec a
    mov a, ram
    jnza sp_block
    jmp main
; a new scene: all of RAM 0, the seed 1
.command WIPE cmd_wipe in=0 out=1 : forget everything
cmd_wipe:
    ld 0xFF, a
wi_l:
    mov a, dp
    ld 0, tr
    mov tr, ram | dec a
    jnsa0 wi_l
    ld PCNT, dp             ; the first click comes at once
    ld 1, a
    mov a, ram | dpinc
    mov a, ram
    jmp reply"""

def tables(): return chip.box_tables() + hill_tables() + flag_tables() + voice_tables()
CMDS = {"WIPE": 1, "BOX": 2, "HILLS": 3, "SEA": 4, "RAISE": 5, "FLY": 6, "BALLS": 7, "SPEAK": 8}
ALL = (shared, shape, box, sea, hills, stream, flag, balls, voice)
def make(O=None): chip.tables = tables; return chip.build(ALL, CMDS, O)
if __name__ == "__main__":
    p = make(); print(dspx.report(p)); L = sorted((v, k) for k, v in p.labels.items())
    keep = [(a, n) for a, n in L if n in ("main", "wsin", "shape", "cmd_box", "cmd_sea", "cnr", "cmd_hills", "s32", "cmd_raise", "cmd_balls", "cmd_speak", "cmd_wipe")]
    print("; ".join(f"{n} {b-a}" for (a, n), (b, _) in zip(keep, keep[1:] + [(p.used, "")])))
