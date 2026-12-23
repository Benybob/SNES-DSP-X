"""The chip program of the tech demo: seven shows in 2048 instructions."""
import math, re, tempfile
from pathlib import Path
from kit import *

class G:
    """Writes DSP assembly and remembers where DP points, so nobody else has to."""
    def __init__(s): s.t = []; s.d = None; s.n = 0
    def e(s, *l):
        for x in l:
            s.t.append("    " + x)
            if x.startswith(("call", "jmp")): s.d = None
    def lab(s, n): s.t.append(n + ":"); s.d = None
    def new(s, p="z"): s.n += 1; return f"{p}{s.n}_"
    def dp(s, a):
        if s.d == a: return
        if s.d is not None and s.t and s.free(s.t[-1]):         # let the instruction before step the pointer on the side
            lo, hi = a & 15, (s.d ^ a) >> 4; step = {s.d & 15: "", (s.d + 1) & 15: " | dpinc", (s.d - 1) & 15: " | dpdec"}.get(lo, " | dpclr" if lo == 0 else None)
            if step is not None: s.t[-1] += step + (f" | dpx {hi}" if hi else ""); s.d = a; return
        s.e(f"ld 0x{a:02X}, dp"); s.d = a
    def free(s, l):
        l = l.split(";")[0].strip(); w = l.split()
        if not w or w[0] not in ("mov", "add", "sub", "adc", "sbb", "and", "or", "xor", "inc", "dec", "not", "shl1", "shr1", "xchg") or "dp" in l: return False
        for k in range(1, 5):                                    # not if a jump can skip it
            if len(s.t) > k and (m := re.search(r"\.\+(\d+)", s.t[-1-k])) and int(m[1]) > k: return False
        return True
    def get(s, r, a): s.dp(a); s.e(f"mov ram, {r}")
    def put(s, a, r): s.dp(a); s.e(f"mov {r}, ram")
    def ld(s, r, v): s.e(f"ld {v if isinstance(v, str) else v & 0xFFFF}, {r}")
    def op(s, o, acc, src):
        if isinstance(src, int): s.dp(src); src = "ram"
        s.e(f"{o} {src}, {acc}")
    def opi(s, o, acc, v, t="tr"): s.ld(t, v); s.op(o, acc, t)
    def mul(s, k, l, to="a", add=False):
        """to = k * l / 32768; numbers are RAM addresses, '#5' a constant, names registers"""
        for r, v in (("k", k), ("l", l)):
            if v is None: continue
            if isinstance(v, int): s.get(r, v)
            elif v[0] == "#": s.ld(r, int(v[1:]))
            elif v != r: s.e(f"mov {v}, {r}")
        if to:
            if not add: s.ld(to, 0)
            s.e(f"add m, {to}")
    def point(s, base, idx=None):
        """DP = base + A (A changes, TR too)"""
        s.opi("add", "a", base); s.e("mov a, dp"); s.d = None
    def args(s, a, n):
        s.dp(a); s.e(*["call rd4"]*(n//4), *["call read_dp"]*(n % 4)); s.d = None
    def line_wait(s): s.e("jrqm .+0")

g = G()
Q = lambda x: int(round(x*32767))

# ======================================================================= shared
def shared():
    g.t += ["", "; ======== shared ========"]
    # sine of A into A. 256 table steps, straight lines between them
    g.lab("wsin")
    g.e("mov a, trb", "xchg a"); g.opi("and", "a", 255); g.opi("add", "a", "sin_tab"); g.e("inc a", "mov a, rp", "mov rom, a | rpdec", "mov rom, b", "sub b, a",
        "or b, b", "shl1 a", "shl1 a", "shl1 a", "shl1 a", "shl1 a", "mov a, k", "mov trb, a"); g.opi("and", "a", 255); g.e("shl1 a", "shl1 a", "mov a, l", "mov b, a", "add m, a", "ret")
    g.lab("sico"); g.put(0xD6, "a"); g.put(0xD7, "b"); g.e("call wsin"); g.get("dp", 0xD7); g.d = None; g.e("mov a, ram"); g.get("a", 0xD6); g.opi("add", "a", 0x4000); g.e("call wsin"); g.get("dp", 0xD7); g.d = None; g.e("mov none, none | dpinc", "mov a, ram", "ret")
    # K, TRB -> whole pixels in one word in A: K / 128 low, TRB / 128 high
    g.lab("xy8"); g.e("ld 256, l", "ld 255, tr", "ld 0, a", "add m, a", "and tr, a", "mov trb, k", "mov a, trb", "ld 0, a", "add m, a", "and tr, a", "xchg a", "or trb, a", "ret")
    # K = A = 32768 * 4096 / A for 4096 <= A <= 8191
    g.lab("recip")
    g.e("mov a, k", "mov a, trb", "ld 1024, l", "ld rec_tab, a", "add m, a", "ld 127, tr", "sub tr, a", "mov a, rp", "mov rom, a | rpdec", "mov rom, b", "sub b, a", "mov a, k",
        "mov trb, a", "ld 31, tr", "and tr, a", "xchg a", "shl1 a", "shl1 a", "mov a, l", "mov b, a", "add m, a", "mov a, k", "ret")
    # shift A left until it is 4096 or more; B counts. A must be 1 or more
    g.lab("norm")
    g.e("ld 0, b")
    g.lab("nm_l"); g.e("sub tr, a", "jnsa0 nm_x", "add tr, a", "or a, a", "shl1 a", "inc b", "jmp nm_l"); g.lab("nm_x"); g.e("add tr, a", "ret")
    g.lab("rd4"); g.e("call read_dp", "call read_dp", "call read_dp", "jmp read_dp")
    g.t += EDGE.splitlines()

EDGE = """; One edge at DP on this line: widen TR (leftmost) and TRB (rightmost), step it.
edge:
    mov ram, a
    dec a
    jsa0 ed_on
    mov a, ram | ret
ed_on:
    mov none, none | dpinc
    mov ram, a
    dec a
    jsa0 ed_ret
    mov a, ram | dpinc
    mov ram, a | dpinc
    mov ram, b | dpinc
    mov b, k
    add ram, a | dpinc
    adc ram, b | dpdec
    mov none, none | dpdec
    mov b, ram | dpdec
    mov a, ram
    mov k, a
    sub tr, a
    jnsa0 .+2
    mov k, tr
    mov k, a
    sub trb, a
    jsa0 .+2
    mov k, trb
ed_ret:
    ret
; four edges, 8 words apart from DP on
edge4:
    ld 1000, tr
    ld 0xFC18, trb
    call edge
    mov dp, a
    mov a, l
    ld 8, a
    or l, a
    mov a, dp
    call edge
    ret"""

# edge4 has to know its base: DP after an edge is somewhere inside its 8 words, so the callers pass it unrolled
EDGE = EDGE[:EDGE.index("; four edges, 8 words")]

def edges4(base):
    g.ld("tr", 1000); g.ld("trb", -1000)
    for j in range(4): g.d = None; g.dp(base + 8*j); g.e("call edge")

def shape():
    """Four edges at A from the corners at C0-C7 (x, y); an edge knows its lines, x and slope as 16.16"""
    EP, VP, CNT, XA, YA, XB, YB, N = 0xD3, 0xD4, 0xD5, 0xD8, 0xD9, 0xDA, 0xDB, 0xDC
    g.lab("shape"); g.put(EP, "a"); g.ld("a", 0xC8); g.put(VP, "a"); g.ld("a", 4)
    g.lab("sh_loop"); g.put(CNT, "a"); g.get("dp", VP); g.d = None
    g.e("mov ram, k | dpinc", "mov ram, l | dpinc", "mov dp, a"); g.opi("and", "a", 7); g.opi("add", "a", 0xC8); g.e("mov a, dp", "mov ram, tr | dpinc", "mov ram, b"); g.d = None
    g.put(VP, "a"); g.put(XA, "k"); g.put(YA, "l"); g.put(XB, "tr"); g.put(YB, "b")
    g.e("mov b, a", "sub l, a"); g.e("jnsa0 sh_down")
    g.e("ld 0, a"); g.op("sub", "a", YB); g.op("add", "a", YA); g.e("mov a, trb", "mov b, k"); g.get("tr", XB); g.get("a", XA); g.e("sub tr, a", "jmp sh_put")
    g.lab("sh_down"); g.e("mov a, trb", "mov l, k"); g.get("tr", XA); g.get("a", XB); g.e("sub tr, a")
    g.lab("sh_put")          # K first line, TRB lines, TR x there, A how far x goes
    g.get("dp", EP); g.d = None
    g.e("mov k, ram | dpinc", "mov trb, ram | dpinc", "ld 0, b", "mov b, ram | dpinc", "mov tr, ram | dpinc", "mov dp, l"); g.put(XA, "a"); g.put(N, "l"); g.e("mov trb, a", "or a, a", "jza sh_next")
    g.e("ld 128, tr", "call norm"); g.opi("sub", "a", 128); g.opi("add", "a", "rec_tab"); g.e("mov a, rp"); g.get("a", XA); g.e("or a, a")       # way * 2^B
    g.lab("sh_s"); g.e("dec b", "jcb sh_t", "or b, b", "shl1 a", "jmp sh_s"); g.lab("sh_t")
    # M:N is way / lines * 2^23: shift right by 7, as one left and eight right
    g.e("mov a, klr", "ld 0, a", "add n, a", "ld 0, b", "add m, b", "shl1 a", "shl1 b", "ld 255, tr", "xchg a", "and tr, a", "mov a, trb", "mov b, a", "xchg a", "mov a, k", "and tr, a", "mov a, l",
        "mov k, a", "ld 0xFF00, tr", "and tr, a", "or trb, a"); g.get("dp", N); g.d = None; g.e("mov a, ram | dpinc", "mov l, a", "ld 128, tr", "xor tr, a", "sub tr, a", "mov a, ram")
    g.lab("sh_next")         # starts above the screen: walk down to line 0
    g.get("dp", EP); g.d = None; g.e("mov ram, a", "or a, a", "jnsa0 sh_end", "inc a", "mov a, ram", "call ed_on", "jmp sh_next")
    g.lab("sh_end"); g.get("a", EP); g.opi("add", "a", 8); g.put(EP, "a"); g.get("a", CNT); g.e("dec a", "jnza sh_loop", "ret")

# ======================================================================= solid 3D
def box():
    SA, CA, SB, CB = 0x28, 0x29, 0x2A, 0x2B; I, SG, RC = 0x2C, 0x2D, 0x2E; F = 0x2F
    g.t += ["", "; ======== solid 3D out of two windows and three colours a line ========",
        ".command BOX cmd_box in=8 out=* : turn a, turn b, half sizes x y z (1/128 px), distance (1/16 px, 4096-8191), middle x, y; then 224 lines of 8 words"]
    g.lab("cmd_box"); g.args(0x20, 8)
    for ang, s, c in ((0x20, SA, CA), (0x21, SB, CB)):
        g.get("a", ang); g.ld("b", s); g.e("call sico")
    # axes by coordinate: 30-32 x of the three, 33-35 y, 36-38 z
    g.get("a", CA); g.put(0x30, "a"); g.mul(SA, SB); g.put(0x31, "a"); g.mul(None, CB); g.put(0x32, "a")
    g.ld("a", 0); g.put(0x33, "a"); g.op("sub", "a", SB); g.put(0x35, "a"); g.get("a", CB); g.put(0x34, "a")
    g.ld("a", 0); g.op("sub", "a", SA); g.put(0x36, "a"); g.mul(CA, SB); g.put(0x37, "a"); g.mul(None, CB); g.put(0x38, "a")
    g.ld("b", 0x32)
    for k in range(3):       # columns: one size each
        g.get("l", 0x24 - k); g.e("call bx_col"); 
        if k < 2: g.e("dec b")
    # eight corners, three one-step multiply-adds a coordinate
    g.ld("a", "sign_tab"); g.opi("add", "a", 23); g.put(SG, "a"); g.ld("b", 14)
    g.lab("bx_c"); g.put(I, "b"); g.ld("tr", 0x16); g.e("call bx_sum", "shr1 a", "shr1 a"); g.op("add", "a", 0x25); g.e("call recip"); g.put(RC, "a")
    g.ld("tr", 0x13); g.e("call bx_sum", "call bx_p"); g.op("add", "a", 0x27); g.put(F, "a"); g.ld("tr", 0x10); g.e("call bx_sum", "call bx_p"); g.op("add", "a", 0x26)
    g.get("b", F); g.get("dp", I); g.d = None; g.e("mov a, ram | dpinc", "mov b, ram"); g.d = None
    g.get("a", SG); g.opi("sub", "a", 3); g.put(SG, "a"); g.get("b", I); g.e("dec b", "jcb bx_c2", "dec b", "jmp bx_c"); g.lab("bx_c2")
    # faces
    g.ld("a", 0)
    g.lab("bx_f"); g.put(I, "a"); g.point(0x36); g.e("mov ram, k"); g.d = None; g.get("a", I); g.point(0x22); g.e("mov ram, b"); g.d = None; g.get("l", 0x25)
    g.e("shr1 b", "shr1 b", "shr1 b", "mov b, tr", "ld 0, b", "ld 0, a", "add m, a", "jnsa0 .+4", "not a", "inc a", "inc b", "sub tr, a", "jsa0 bx_off", "jza bx_off")
    # corners of the face: table of 4, picked by axis and side
    g.get("a", I); g.e("or b, b", "shl1 a", "mov b, tr", "or tr, a"); g.put(F, "a"); g.e("shl1 a", "shl1 a"); g.opi("add", "a", "face_tab"); g.e("mov a, rp")
    g.ld("b", 0xC8); g.lab("bx_v"); g.e("mov rom, dp", "mov ram, k | dpinc", "mov ram, l", "mov b, dp", "mov k, ram | dpinc", "mov l, ram | dpinc", "inc b", "inc b", "inc a", "mov a, rp", "jdpln0 bx_v"); g.d = None
    # light: how much the face looks at the lamp
    g.get("a", I); g.point(0x30); g.e("mov ram, k"); g.d = None; g.ld("l", Q(-.45)); g.e("ld 0, b", "add m, b"); g.get("a", I); g.point(0x33); g.e("mov ram, k"); g.d = None; g.ld("l", Q(-.62)); g.e("add m, b")
    g.get("a", I); g.point(0x36); g.e("mov ram, k"); g.d = None; g.ld("l", Q(-.64)); g.e("add m, b"); g.get("a", F); g.e("shr1 a", "jca .+3", "not b", "inc b", "mov b, k", "ld 8, l"); g.get("a", I)
    g.e("or b, b", "shl1 a", "shl1 a", "shl1 a", "shl1 a", "add m, a"); g.opi("add", "a", 8); g.opi("add", "a", "ramp_tab"); g.e("mov a, rp"); g.get("a", I); g.point(0x50); g.e("mov rom, ram"); g.d = None
    g.e("jmp bx_sh")
    g.lab("bx_off"); g.e("ld 0, tr"); g.put(0xC9, "tr"); g.put(0xCB, "tr"); g.put(0xCD, "tr"); g.put(0xCF, "tr"); g.lab("bx_sh"); g.get("a", I); g.e("xchg a", "shr1 a", "shr1 a", "shr1 a"); g.opi("add", "a", 0x60); g.e("call shape")
    g.lab("bx_n"); g.get("a", I); g.e("inc a", "ld 3, tr", "xor tr, a", "jza bx_go", "xor tr, a", "jmp bx_f")
    # the lines
    g.lab("bx_go"); g.ld("a", 0x0101); g.put(0xE2, "a"); g.ld("a", 0x2121); g.put(0xE4, "a"); g.ld("a", 0x4141); g.put(0xE6, "a"); g.ld("a", 255); g.put(0x43, "a"); g.ld("a", 224)
    g.lab("bx_l"); g.put(I, "a"); g.ld("a", 0); g.put(F, "a")
    for k in range(3):       # key: the middle of the span, so neighbours that touch stay in order
        edges4(0x60 + 32*k); g.e("mov trb, a", "or a, a", f"jsa0 bx_e{k}"); g.put(0x40 + k, "tr"); g.op("sub", "a", F); g.e("jsa0 .+2", "mov trb, ram", "mov tr, a", "add trb, a", "mov a, k", "ld 32, l"); g.ld("a", k); g.e("add n, a", f"jmp bx_k{k}")
        g.lab(f"bx_e{k}"); g.ld("a", 0x7FFF); g.lab(f"bx_k{k}")
        if k < 2: g.put(0x3D + k, "a")
    # sort three keys: left edge * 128 + face
    g.e("mov a, tr"); g.get("a", 0x3D); g.get("b", 0x3E)
    g.e("mov a, k", "sub b, a", "jsa0 bx_s1", "mov b, a", "mov k, b", "jmp bx_s2"); g.lab("bx_s1"); g.e("mov k, a"); g.lab("bx_s2")
    g.e("mov a, trb", "mov b, k", "mov b, a", "sub tr, a", "jsa0 bx_s3", "mov tr, b", "mov k, tr"); g.lab("bx_s3")         # B and TR in order, TR the last
    g.e("mov trb, a", "mov a, k", "sub b, a", "jsa0 bx_s4", "mov b, a", "mov k, b", "jmp bx_s5"); g.lab("bx_s4"); g.e("mov k, a"); g.lab("bx_s5")
    # A <= B <= TR: window 1 runs from the first left end to the third, or to the end; window 2 from the second
    g.put(0x3E, "b"); g.put(0x3F, "tr"); g.e("call bx_pick"); g.put(0xE3, "k"); g.put(0x3D, "a")
    g.get("a", 0x3E); g.e("call bx_pick"); g.put(0xE5, "k"); g.e("mov a, trb"); g.get("a", F); g.e("mov a, tr", "xchg a", "or trb, a"); g.put(0xE1, "a")
    g.get("a", 0x3F); g.e("call bx_pick"); g.put(0xE7, "k"); g.e("dec a"); g.op("sub", "a", F); g.e("jsa0 .+2", "ld 0, a"); g.op("add", "a", F); g.e("xchg a"); g.op("or", "a", 0x3D); g.put(0xE0, "a")
    g.line_wait(); g.dp(0xE0); g.e(*sum([["mov ram, drq | dpinc", "jrqm .+0"] for _ in range(7)], []), "mov ram, drq"); g.d = None
    g.get("a", I); g.e("dec a", "jnza bx_l", "jrqm .+0", "jmp main")
    g.lab("bx_pick"); g.e("ld 3, tr", "and tr, a", "ld 0x50, tr", "or tr, a", "mov a, dp", "mov ram, k | dpx 1", "mov ram, a", "ret")
    # the column of B times L, 10 below 30
    g.lab("bx_col"); g.e("mov b, dp")
    for c in range(3): g.e("mov ram, k | dpx 2", "ld 0, a", "add m, a", "mov a, ram | dpx 2 | dpinc", "mov none, none | dpinc", "mov none, none | dpinc") if c < 2 else g.e("mov ram, k | dpx 2", "ld 0, a", "add m, a", "mov a, ram", "ret")
    g.d = None
    # half the sum of three signed parts at TR
    g.lab("bx_sum"); g.get("rp", SG); g.e("mov tr, dp"); g.d = None; g.e("ld 0, a", "mov ram, klr | dpinc | rpdec", "add m, a | mov ram, klr | dpinc | rpdec", "add m, a | mov ram, klr | rpdec", "add m, a", "ret")
    g.lab("bx_p"); g.e("mov a, k"); g.get("l", RC); g.e("ld 0, a", "add m, a", "mov a, k", "ld 512, l", "ld 0, a", "add m, a", "ret")

def box_tables():
    sin = [Q(math.sin(i*math.pi/128)) for i in range(257)]
    rec = [min(32767, round(32768*128/n)) for n in range(128, 257)]
    d = [("sin_tab", sin), ("rec_tab", rec)]
    signs = []
    for i in range(7, -1, -1): signs += [16384 if i >> b & 1 else -16384 for b in (2, 1, 0)]
    # read backwards: corner 7 first, X (bit 0) first
    signs = [16384 if i >> b & 1 else -16384 for i in range(8) for b in (2, 1, 0)]
    d += [("sign_tab", signs)]
    faces = []
    for ax in range(3):
        b1, b2 = [1 << b for b in range(3) if b != ax]
        for side in (0, 1): s = side << ax; faces += [2*(s | q) for q in (0, b1, b1 | b2, b2)]
    d.append(("face_tab", faces))
    ramp = []
    for col in ((1.0, .30, .22), (1.0, .82, .30), (.30, .62, 1.0)):
        for i in range(16):
            v = .22 + .78*(i/15); r, gg, b = [min(31, int(31*(c*v + max(0, v-.85)*.8))) for c in col]; ramp.append(r | gg << 5 | b << 10)
    d.append(("ramp_tab", ramp))
    return d

tables = box_tables

def program(parts):
    global g; g = G()
    for p in parts: p()
    out = "\n".join(g.t) + "\n.data\n"
    for n, v in tables():
        out += n + ":\n" + "\n".join("    .dw " + ",".join(str(x & 0xFFFF) for x in v[i:i+16]) for i in range(0, len(v), 16)) + "\n"
    return out + ".prog\n"

def build(parts=(shared, shape, box), cmds={"BOX": 1}, O=None):
    O = O or Path(tempfile.mkdtemp())            # the checks each get a folder of their own
    (O/"demo_chip.asm").write_text(program(parts))
    (O/"demo.toml").write_text('code = "SHOW"\ntitle = "TECH DEMO"\nsource = ["demo_chip.asm"]\n\n[commands]\n' + "\n".join(f"{k} = {v}" for k, v in cmds.items()) + "\n")
    return dspx.build(O/"demo.toml", O)

if __name__ == "__main__": print(dspx.report(build()))
