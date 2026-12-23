"""Writes the Doom chip program (doom.asm) and its tables from the numbers in bake.py and ref.py."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "convert"))
import bake as bk, ref

W, H = bk.W, bk.H
ZT = len(bk.TSIZE)
RTAB = ZT + len(bk.ZT)
ATAB, REC = RTAB + W, RTAB + 2 * W

HEAD = """; Doom DSP-X chip program. Made by gen_chip.py; change that file, not this one.
;
; The SNES sends one wall at a time. The chip answers at once whether any open column of the picture can show it,
; takes the heights and the art addresses, and then names, column by column, the pieces to copy: where to, from
; where, how many rows. It keeps the open part of every column itself and works one column ahead.

.state dview 00-0F,80-FF
.command VIEW dm_view in=8 out=0 state=dview : eye position, cosine, sine, angle, picture address, sky address, columns; opens every column
.command SEG dm_seg in=* out=* state=dview scratch=10-7F : one wall; see gen_chip.py
.command POINT dm_point in=2 out=2 state=dview scratch=10-7F : a point of the map: how far ahead, how far to the side
.command PTEST dm_ptest in=6 out=6 state=dview scratch=10-7F : the words back, upside down; slower than any other pair of words
.command CLIP dm_clip in=2 out=* state=dview : open rows of n columns from c (top * 256 + end)

; ---- RAM
.equ VX 0x00
.equ VY 0x01
.equ COS 0x02
.equ SIN 0x03
.equ ANG 0x04
.equ FB 0x05
.equ SKYB 0x06
.equ OPEN 0x07
.equ RX1 0x10
.equ RY1 0x11
.equ RX2 0x12
.equ RY2 0x13
.equ DX 0x14
.equ DY 0x15
.equ U1 0x16
.equ DIST 0x18
.equ PX1 0x19
.equ PZ1 0x1A
.equ PX2 0x1B
.equ PZ2 0x1C
.equ COL 0x1D
.equ COLE 0x1E
.equ KIND 0x20
.equ FC 0x21
.equ FF 0x22
.equ RC 0x23
.equ RF 0x24
.equ BC 0x25
.equ BF 0x26
.equ UZH 0x50
.equ UXH 0x51
.equ N14 0x52
.equ Q 0x53
.equ SHL 0x54
.equ S 0x55
.equ UF 0x56
.equ CB 0x57
.equ UQ 0x58
.equ IDX 0x59
.equ UOK 0x5A
.equ TOP 0x60
.equ BOT 0x61
.equ T2 0x62
.equ UE 0x63
.equ B2 0x64
.equ NB2 0x65
.equ LENC 0x66
.equ HDR 0x67
.equ MAG 0x68
.equ ROW0 0x69
.equ TMP 0x6E
.equ TM2 0x6F

.prog
dm_view:
    ld VX, dp
    .rept 7
    call read_dp
    .endr
    call read_word          ; columns
    ld OPEN, dp
    mov a, ram
    ld 0x0080, dp
    ld 0x%(H)04X, tr        ; row 0 to the last: open
    ld 0x0008, a            ; 128 columns, 16 at a time
vw_l:
    .rept 16
    mov tr, ram | dpinc
    .endr
    mov dp, b               ; next row of RAM
    ld 0x0010, k
    add k, b
    mov b, dp
    dec a
    jnza vw_l
    jmp main

dm_point:
    call read_word
    ld VX, dp
    sub ram, a
    ld RX1, dp
    mov a, ram
    call read_word
    ld VY, dp
    sub ram, a
    ld RY1, dp
    mov a, ram
@AHEAD@    call write_word
@SIDE@    jmp reply

dm_ptest:
    ld 0x0010, dp
    .rept 6
    call read_dp
    nop
    nop
    .endr
    ld 0x0010, dp
    ld 0xFFFF, tr
    .rept 6
    mov ram, a | dpinc
    xor tr, a
    nop
    nop
    nop
    nop
    jrqm .+0
    mov a, drq
    .endr
    jrqm .+0
    jmp main

dm_clip:
    call read_word
    ld 0x0080, tr
    add tr, a
    ld TM2, dp
    mov a, ram
    call read_word
    ld TMP, dp
    mov a, ram
cl_l:
    ld TM2, dp
    mov ram, a
    inc a
    mov ram, dp
    mov ram, b
    ld TM2, dp
    mov a, ram
    mov b, a
    call write_word
    ld TMP, dp
    mov ram, a
    dec a
    mov a, ram
    jnza cl_l
    jmp main

; |X| in A, depth in TR, |X| <= depth: A = 56 * 256 * X / Z
dm_ratio:
    mov a, k
    ld 0x0001, b
    and k, b
    shr1 a
    jzb rt_even
    ld 0x8000, b
rt_even:
    call div
    or a, a
    jnsa0 rt_ok
    ld 0x7FFF, a
rt_ok:
    mov a, k
    ld 0x3800, l
    ld 0x0000, a
    or m, a | ret

; screen column (+ 0x80) of the point at DP (x, then depth) in A
dm_proj:
    mov ram, a | dpinc
    mov ram, tr
    or a, a
    jsa0 pj_left
    call dm_ratio
    ld 14463, tr
    add tr, a
    jmp pj_out
pj_left:
    mov a, k
    ld 0x0000, a
    sub k, a
    call dm_ratio
    mov a, tr
    ld 14463, a
    sub tr, a
pj_out:
    ld 0x00FF, tr
    xchg a
    and tr, a
    ld 0x0080, tr
    add tr, a | ret

; once per column that shows a wall: stored size and texture position, both from the table word of the scale.
; The distance guess in it gets one correcting step; below 128 the table holds the distance itself.
dm_uv:
    ld S, dp
    mov ram, a
    ld 128, tr
    sub tr, a
    jsa0 uv_far
    ld 512, tr
    sub tr, a
    jsa0 uv_r1
    ld 4992, tr
    sub tr, a
    jsa0 uv_r2
    mov ram, k
    ld 0x0080, l
    ld 294, a
    add m, a
    mov a, rp
    ld 128, l
    jmp uv_guess
uv_far:
    mov ram, k
    mov ram, a
    ld %(ZT)d, tr
    add tr, a
    ld 0x2000, l
    ld 0x0000, b
    or m, b
    mov b, rp
    ld IDX, dp
    ld 63, b
    and rom, b
    mov b, ram
    mov a, rp
    mov rom, l
    jmp uv_u
uv_r1:
    mov ram, k
    ld 0x2000, l
    ld 0x0000, a
    or m, a
    mov a, rp
    ld 8192, l
    jmp uv_guess
uv_r2:
    mov ram, k
    ld 0x0400, l
    ld 140, a
    add m, a
    mov a, rp
    ld 1024, l
uv_guess:
    ld IDX, dp
    ld 63, a
    and rom, a | mov rom, k
    mov a, ram
    ld 0x0000, a
    or m, a
    ld S, dp
    mov ram, k
    mov a, l
    mov a, tr
    ld 0x0000, a
    sub n, a
    mov a, k
    ld 910, l
    ld 0x0000, a
    or m, a
    mov a, k
    mov tr, l
    mov tr, a
    add m, a
    mov a, l
uv_u:
    ld N14, dp
    mov ram, k
    ld UF, dp
    mov ram, a
    add m, a
    add m, a
    ld UQ, dp
    mov a, ram | dpinc | ret
"""


def row(h, first=False):
    """A = screen row of height h (K = scale), between TOP and BOT, or T2 and BOT. DP is left on T2."""
    s = f"    ld {h}, dp\n    mov ram, l\n    ld {bk.CY}, a\n    sub m, a\n"
    if first:
        return s + """    ld TOP, dp
    sub ram, a
    jnsa0 .+2
    ld 0x0000, a
    add ram, a | dpinc
    sub ram, a
    jsa0 .+2
    ld 0x0000, a
    add ram, a | dpinc
"""
    return s + """    ld BOT, dp
    sub ram, a
    jsa0 .+2
    ld 0x0000, a
    add ram, a | dpinc
    sub ram, a
    jnsa0 .+2
    ld 0x0000, a
    add ram, a
"""


def out(v=None):
    return "    jrqm .+0\n" + ("    mov a, drq\n" if v is None else f"    mov {v}, drq\n")


def wall(m, y0):
    """Address of the stored column of surface a or b (0x30, 0x40): A = byte of the screen's top row. Size in A on entry."""
    b = {"a": 0x30, "b": 0x40}[m]
    f = lambda k: f"0x{b + k:04X}"
    # 0 width/16, 1 top, 2 V, 3 address, 4 V2, 5 address of the near part, 6 cut, 7 largest size, 8 mask, 9 column scale, 10 stride, 11 row 0, 12 size
    return f"""
dm_src{m}:
    mov a, tr
    ld {f(12)}, dp
    xor ram, a
    jza s{m}_same
    mov tr, ram
    mov tr, a
    add tr, a
    mov a, tr
    add tr, a
    ld {{REC}}+3, tr
    add tr, a
    mov a, rp
    mov ram, a
    ld {bk.SPLIT}, tr
    sub tr, a
    jsa0 s{m}_far
    ld {f(6)}, dp           ; near part: starts lower, has its own address
    mov ram, tr
    ld {f(1)}, dp
    mov ram, a
    sub tr, a
    ld {f(5)}, dp
    mov ram, b
    ld {f(4)}, dp
    jmp s{m}_calc
s{m}_far:
    ld {f(1)}, dp
    mov ram, a
    ld {f(3)}, dp
    mov ram, b
    ld {f(2)}, dp
s{m}_calc:                      ; DP at the height of the part, its top in A, its address in B
    mov rom, k | rpdec
    mov a, l
    mov ram, tr
    add m, b
    mov tr, l
    ld 0x0000, a
    or m, a
    shr1 a
    ld 0x0004, k
    add k, a
    ld {f(10)}, dp
    mov a, ram              ; half the length of a stored column
    mov tr, a
    add tr, a
    mov a, tr
    add tr, a
    mov a, k
    mov rom, l | rpdec
    mov rom, a | rpdec
    add m, a
    mov a, k
    ld {f(0)}, dp
    mov ram, l
    ld {f(9)}, dp
    add n, b
    mov rom, ram
    ld {f(11)}, dp
    mov b, ram
s{m}_same:
    ld UQ, dp
    mov ram, a
    ld {f(8)}, dp
    and ram, a | dpinc
    mov a, k
    mov ram, l | dpinc
    ld 0x0000, a
    or m, a
    mov a, k
    mov ram, l | dpinc
    mov ram, a
    add n, a | ret
"""


def mag(code, m, y0, y1):
    """larger than anything stored: name the piece and let the SNES stretch it"""
    b = {"a": 0x30, "b": 0x40}[m]
    return f"""    ld {code}, a
{out()}    ld CB, dp
    mov ram, a
    ld {y0}, dp
    add ram, a
{out()}    ld 0x{b + 7:04X}, dp
    mov ram, a
    call dm_src{m}
{out()}    ld MAG, dp
{out("ram")}    ld {y0}, dp
{out("ram")}    ld {y1}, dp
{out("ram")}"""


def rel(r, v):
    return f"""    ld {r}, dp
    mov ram, a
    ld {v}, dp
    sub ram, a
    ld {r}, dp
    mov a, ram
"""


def mm(a, b, c, d, minus=False):
    """A = high word of 2ab +- 2cd"""
    s = ("sub n, b", "sbb m, a") if minus else ("add n, b", "adc m, a")
    return f"""    ld {a}, dp
    mov ram, k
    ld {b}, dp
    mov ram, l
    ld 0x0000, b
    or n, b
    ld 0x0000, a
    or m, a
    ld {c}, dp
    mov ram, k
    ld {d}, dp
    mov ram, l
    {s[0]}
    {s[1]}
"""


def sto(v):
    return f"    ld {v}, dp\n    mov a, ram\n"


def put(r):
    return f"    ld {r}, dp\n    jrqm .+0\n    mov ram, drq\n"


def test(bits, label):
    return f"    ld FLAG, dp\n    mov ram, a\n    ld {bits}, tr\n    and tr, a\n    jza {label}\n"


def near_msg(bit, code, rec, lab):
    return f"""    ld NEARF, dp
    mov ram, a
    ld {bit}, tr
    and tr, a
    jza {lab}
    ld {code}, a
    jrqm .+0
    mov a, drq
    ld CB, dp
    mov ram, a
    ld {rec}+2, dp
    add ram, a
    jrqm .+0
    mov a, drq
    ld {rec}, dp
    .rept 4
    jrqm .+0
    mov ram, drq | dpinc
    .endr
{lab}:
"""


def program():
    o = [HEAD % dict(H=H, ZT=ZT - 24)]
    o.append((wall("a", 0) + wall("b", 0)).replace("{REC}+3", str(REC + 3)))
    o.append("""
; start of a run from TOP: A = pieces after the ceiling (0 with no ceiling: say nothing)
dm_up:
    ld HDR, dp
    mov a, ram
    ld T2, dp
    mov ram, a
    ld TOP, dp
    sub ram, a
    jza up_noc
    ld LENC, dp
    mov a, ram | dpinc
    mov ram, a
    ld 0x0002, tr
    add tr, a
""" + out() + """    ld CB, dp
    mov ram, a
    ld TOP, dp
    add ram, a
""" + out() + """    ld RC, dp
    mov ram, tr
    ld KIND, dp
    mov ram, a
    ld 0x0002, b
    and ram, b
    jzb up_nosky
    ld COL, dp              ; the sky turns with the view
    mov ram, a
    ld @ATAB@, tr
    add tr, a
    mov a, rp
    ld ANG, dp
    mov ram, a
    add rom, a
    ld 0x3F80, tr
    and tr, a
    ld SKYB, dp
    add ram, a
    mov a, tr
up_nosky:
    mov tr, a
    ld TOP, dp
    add ram, a
""" + out() + """    ld LENC, dp
""" + out("ram") + """    ret
up_noc:
    ld HDR, dp
    mov ram, a
    or a, a
    jza fl_none
""" + out() + """    ld CB, dp
    mov ram, a
    ld TOP, dp
    add ram, a
""" + out() + """    ret

; the upper or whole wall, rows T2 to UE
dm_mid:
    ld IDX, dp
    mov ram, a
    call dm_srca
    ld T2, dp
    add ram, a
""" + out() + """    ld T2, dp
    mov ram, tr
    ld UE, dp
    mov ram, a
    sub tr, a
""" + out() + """    ret

; the floor, rows B2 to BOT, as a run of its own
dm_flo:
    ld BOT, dp
    mov ram, a
    ld B2, dp
    sub ram, a
    jza fl_none
    ld 0x0010, a
""" + out() + """    ld CB, dp
    mov ram, a
    ld B2, dp
    add ram, a
""" + out() + """; the same, going on with a run
dm_flow:
    ld B2, dp
    mov ram, a
    mov ram, tr
    ld RF, dp
    add ram, a
""" + out() + """    ld BOT, dp
    mov ram, a
    sub tr, a
""" + out() + """fl_none:
    ret

; what stays open: T2 to NB2
dm_clip2:
    ld T2, dp
    mov ram, tr
    mov ram, a
    ld NB2, dp
    mov ram, b
    sub ram, a
    jnsa0 cp_shut
    mov tr, a               ; top * 256 + end
    xchg a
    or b, a
    ld COL, dp
    mov ram, dp
    mov a, ram | ret
cp_shut:
    ld COL, dp
    mov ram, dp
    ld 0x0000, a
    mov a, ram
    ld OPEN, dp
    mov ram, a
    dec a
    mov a, ram | ret

; ------------------------------------------------ one wall
dm_seg:
    ld RX1, dp
    .rept 7
    call read_dp
    .endr
""" + rel("RX1", "VX") + rel("RY1", "VY") + rel("RX2", "VX") + rel("RY2", "VY"))
    o.append("; which side is the eye on, and how far from the wall's line\n" + mm("RY1", "DX", "RX1", "DY", True) + "    or a, a\n    jza sg_no\n    jsa0 sg_no\n" + sto("DIST"))
    o.append(mm("RX1", "COS", "RY1", "SIN") + sto("PZ1") + mm("RX1", "SIN", "RY1", "COS", True) + sto("PX1"))
    o.append(mm("RX2", "COS", "RY2", "SIN") + sto("PZ2") + mm("RX2", "SIN", "RY2", "COS", True) + sto("PX2"))
    o.append(f"""; first column
    ld PX1, dp
    mov ram, a
    ld PZ1, dp
    add ram, a
    jnsa0 sg_a
    ld PX2, dp
    mov ram, a
    ld PZ2, dp
    add ram, a
    jsa0 sg_no              ; all of it left of the view
    ld 0x0080, a
    jmp sg_b
sg_a:
    ld PZ1, dp
    mov ram, a
    ld PX1, dp
    sub ram, a
    jsa0 sg_no              ; right of the view
    call dm_proj
sg_b:
    ld COL, dp
    mov a, ram
; column after the last
    ld PZ2, dp
    mov ram, a
    ld PX2, dp
    sub ram, a
    jnsa0 sg_c
    ld 0x{0x80 + W:04X}, a
    jmp sg_d
sg_c:
    mov ram, a
    ld PZ2, dp
    add ram, a
    jsa0 sg_no
    ld PX2, dp
    call dm_proj
sg_d:
    ld COLE, dp
    mov a, ram
    mov a, tr
    ld COL, dp
    mov ram, b
    mov b, a
    sub tr, a
    jnsa0 sg_no
sg_scan:                    ; skip columns that are full
    mov b, dp
    mov ram, a
    or a, a
    jnza sg_yes
    inc b
    mov b, a
    xor tr, a
    jnza sg_scan
sg_no:
    ld 0x0000, a
    jmp reply
sg_yes:
    ld COL, dp
    mov b, ram
    mov b, drq              ; not 0: "send the rest"

""" + "; meanwhile: direction of the wall as the view sees it, texture position at the foot, 1 / distance\n" +
             mm("DX", "SIN", "DY", "COS", True) + "    shr1 a\n" + sto("UXH") + mm("DX", "COS", "DY", "SIN") + "    shr1 a\n" + sto("UZH") +
             mm("DX", "RX1", "DY", "RY1") + f"""    mov a, tr
    ld U1, dp
    mov ram, a
    sub tr, a
    ld UF, dp
    mov a, ram
    ld DIST, dp
    mov ram, a
    ld 0x0040, tr           ; nearer than 16 units counts as 16
    sub tr, a
    jnsa0 .+2
    ld 0x0000, a
    add tr, a
    mov a, tr
    ld 0x4000, k
    ld 0x0040, b
sg_norm:
    mov tr, a
    and k, a
    jnza sg_nd
    mov tr, a
    add tr, a
    mov a, tr
    mov b, l
    add l, b
    jmp sg_norm
sg_nd:
    ld SHL, dp
    mov b, ram
    ld 0x1200, a
    ld 0x0000, b
    call div
    ld Q, dp
    mov a, ram
    ld 0xFFFF, a            ; no size worked out yet
    ld 0x003C, dp
    mov a, ram
    ld 0x004C, dp
    mov a, ram
    ld COL, dp              ; address of the first column in the picture
    mov ram, a
    ld 0x0080, tr
    sub tr, a
    mov a, k
    ld {H // 2}, l
    ld FB, dp
    mov ram, a
    add n, a
    ld CB, dp
    mov a, ram
; heights and art
    jrqm .+0
    ld KIND, dp
    .rept 5
    call read_dp
    .endr
    ld KIND, dp
    mov ram, a
    shr1 a
    jnca sg_solid
    ld BC, dp
    call read_dp
    call read_dp
sg_solid:
    ld KIND, dp
    mov ram, a
    ld 0x0004, tr
    and tr, a
    jza sg_noa
    ld 0x0030, dp
    .rept 9
    call read_dp
    .endr
sg_noa:
    ld KIND, dp
    mov ram, a
    ld 0x0008, tr
    and tr, a
    jza dm_col
    ld 0x0040, dp
    .rept 9
    call read_dp
    .endr

; ------------------------------------------------ one column
dm_col:
    ld COL, dp
    mov ram, a
    mov a, dp
    mov ram, b
    or b, b
    jzb dc_next
    ld {RTAB - 0x80}, tr
    add tr, a
    mov a, rp
    ld 0x00FF, tr
    mov b, a
    ld BOT, dp
    and tr, b
    xchg a | mov b, ram | dpdec
    and tr, a
    mov a, ram
    mov rom, k              ; D = ux - r * uz, N = uz + r * ux
    ld UZH, dp
    mov ram, l
    mov ram, b | dpinc
    mov ram, a
    sub m, a | mov ram, l | dpinc
    add m, b
    jza dc_d1
    jnsa0 dc_d2
dc_d1:
    ld 0x0001, a
dc_d2:
    mov b, ram | dpinc
    mov a, k                ; scale
    mov ram, l | dpinc
    ld 0x0000, a
    add m, a
    add m, a
    mov a, k
    mov ram, l | dpinc
    ld 24, tr
    ld 0x0000, a
    or m, a
    sub tr, a
    jnsa0 .+2
    ld 0x0000, a
    add tr, a
    mov a, ram
    mov a, k
""" + row("FC", True) + """    mov a, ram              ; T2: end of the ceiling
    ld KIND, dp
    mov ram, a
    shr1 a
    jca dc_portal

; ---- a wall that fills the column
""" + row("FF") + """    ld UE, dp
    mov a, ram
    ld T2, dp
    sub ram, a
    jza dc_upper
    call dm_uv
    ld IDX, dp
    mov ram, a
    ld 0x0037, dp
    sub ram, a
    jsa0 ds_plain
    jza ds_plain
    ld MAG, dp
    mov a, ram
    ld 0x0000, a
    call dm_up
""" + mag(0x20, "a", "T2", "UE") + """    ld UE, dp
    mov ram, a
    ld B2, dp
    mov a, ram
    ld 0x0010, a
    call dm_flo
    jmp dc_shut
ds_plain:
    ld BOT, dp
    mov ram, a
    ld UE, dp
    sub ram, a
    jnza ds_floor
    ld 0x0004, a            ; the wall reaches the last row
    call dm_up
    call dm_mid
    jmp dc_shut
ds_floor:
    ld 0x0094, a
    call dm_up
    call dm_mid
    ld UE, dp
    mov ram, a
    ld B2, dp
    mov a, ram
    call dm_flow
    jmp dc_shut
dc_upper:                   ; no wall in sight, only ceiling and floor
    ld BOT, dp
    mov ram, a
    ld UE, dp
    sub ram, a
    ld 0x0000, a
    jnza du_floor
    call dm_up
    jmp dc_shut
du_floor:
    ld 0x0090, a
    call dm_up
    ld UE, dp
    mov ram, a
    ld B2, dp
    mov a, ram
    call dm_flow
    jmp dc_shut

; ---- an opening
dc_portal:
    ld UOK, dp
    ld 0x0000, tr
    mov tr, ram
    shr1 a
    shr1 a
    jnca dp_noup
""" + row("BC") + """    ld UE, dp
    mov a, ram
    ld T2, dp
    sub ram, a
    jza dp_noup
    call dm_uv
    ld UOK, dp
    ld 0x0001, tr
    mov tr, ram
    ld IDX, dp
    mov ram, a
    ld 0x0037, dp
    sub ram, a
    jsa0 dp_plain
    jza dp_plain
    ld MAG, dp
    mov a, ram
    ld 0x0000, a
    call dm_up
""" + mag(0x20, "a", "T2", "UE") + """    jmp dp_updone
dp_plain:
    ld 0x0004, a
    call dm_up
    call dm_mid
dp_updone:
    ld S, dp
    mov ram, k
    ld UE, dp
    mov ram, a
    ld T2, dp
    mov a, ram
    jmp dp_low
dp_noup:
    ld 0x0000, a
    call dm_up
dp_low:
""" + row("FF") + """    ld B2, dp
    mov a, ram | dpinc
    mov a, ram
    ld KIND, dp
    mov ram, a
    ld 0x0008, tr
    and tr, a
    jza dp_nolow
    ld BF, dp
    mov ram, l
    ld @CY@, a
    sub m, a
    ld B2, dp
    sub ram, a
    jsa0 .+2
    ld 0x0000, a
    add ram, a
    ld T2, dp
    sub ram, a
    jnsa0 .+2
    ld 0x0000, a
    add ram, a
    ld NB2, dp
    mov a, ram
    ld B2, dp
    sub ram, a
    jza dp_nolow
    ld UOK, dp
    mov ram, a
    or a, a
    jnza dp_uvok
    call dm_uv
dp_uvok:
    call dm_clip2
    ld IDX, dp
    mov ram, a
    ld 0x0047, dp
    sub ram, a
    jsa0 dl_plain
    jza dl_plain
    ld MAG, dp
    mov a, ram
""" + mag(0x40, "b", "NB2", "B2") + """    jmp dl_flo
dl_plain:                   ; lower wall, and the floor under it in the same run
    ld BOT, dp
    mov ram, a
    ld B2, dp
    sub ram, a
    ld 0x0018, a
    jnza .+2
    ld 0x0008, a
""" + out() + """    ld HDR, dp
    mov a, ram
    ld CB, dp
    mov ram, a
    ld NB2, dp
    add ram, a
""" + out() + """    ld IDX, dp
    mov ram, a
    call dm_srcb
    ld NB2, dp
    add ram, a
""" + out() + """    mov ram, tr
    ld B2, dp
    mov ram, a
    sub tr, a
""" + out() + """    ld HDR, dp
    mov ram, a
    ld 0x0010, tr
    and tr, a
    jza dc_next
    call dm_flow
    jmp dc_next
dp_nolow:
    call dm_clip2
dl_flo:
    ld 0x0010, a
    call dm_flo
    jmp dc_next

dc_shut:
    ld COL, dp
    mov ram, dp
    ld 0x0000, a
    mov a, ram
    ld OPEN, dp
    mov ram, a
    dec a
    mov a, ram
""" + f"""
dc_next:
    ld CB, dp
    mov ram, a
    ld {H}, tr
    add tr, a
    mov a, ram
    ld COL, dp
    mov ram, a
    inc a
    mov a, ram
    ld COLE, dp
    xor ram, a
    jnza dm_col
    ld OPEN, dp
    mov ram, a
    or a, a
    ld 0x0000, a
    jnza dc_end
    ld 0x0060, a            ; no open column left in the picture
dc_end:
    jrqm .+0
    jmp reply
""")
    t = []
    dat = list(bk.TSIZE) + list(bk.ZT) + [v & 0xFFFF for v in ref.RTAB] + [v & 0xFFFF for v in ref.ATAB]
    for l in bk.SIZES:
        dat += [1 << (13 - l["sh"]), l["B"], l["A"], l["S"]]
    assert len(dat) <= 1024, len(dat)
    t.append("\n.data 0\ndm_tab:                     ; size and distance by scale, column directions, column angles, size records\n")
    for k in range(0, len(dat), 8):
        t.append("    .dw " + ", ".join(str(v) for v in dat[k:k + 8]) + "\n")
    s = "".join(o)
    s = s.replace("@AHEAD@", mm("RX1", "COS", "RY1", "SIN")).replace("@SIDE@", mm("RX1", "SIN", "RY1", "COS", True))
    s = s.replace("@CY@", str(bk.CY)).replace("@ATAB@", str(ATAB - 0x80))
    s = s.replace("dm_seg:\n", "dm_seg:\n    .needs dm_tab\n", 1)
    return s + "".join(t)


if __name__ == "__main__":
    import re
    s = program()
    # "ld NAME+2, dp": the assembler has no sums
    equ = dict(re.findall(r"^\.equ (\w+) (0x[0-9A-F]+)", s, re.M))
    s = re.sub(r"ld (\w+)\+(\d+), dp", lambda m: f"ld 0x{int(equ[m[1]], 16) + int(m[2]):04X}, dp", s)
    open(os.path.join(HERE, "doom.asm"), "w", newline="\n").write(s)
