; Doom DSP-X chip program. Made by gen_chip.py; change that file, not this one.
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
    ld 0x0048, tr        ; row 0 to the last: open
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
    ld RX1, dp
    mov ram, k
    ld COS, dp
    mov ram, l
    ld 0x0000, b
    or n, b
    ld 0x0000, a
    or m, a
    ld RY1, dp
    mov ram, k
    ld SIN, dp
    mov ram, l
    add n, b
    adc m, a
    call write_word
    ld RX1, dp
    mov ram, k
    ld SIN, dp
    mov ram, l
    ld 0x0000, b
    or n, b
    ld 0x0000, a
    or m, a
    ld RY1, dp
    mov ram, k
    ld COS, dp
    mov ram, l
    sub n, b
    sbb m, a
    jmp reply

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
    ld 398, tr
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

dm_srca:
    mov a, tr
    ld 0x003C, dp
    xor ram, a
    jza sa_same
    mov tr, ram
    mov tr, a
    add tr, a
    mov a, tr
    add tr, a
    ld 753, tr
    add tr, a
    mov a, rp
    mov ram, a
    ld 33, tr
    sub tr, a
    jsa0 sa_far
    ld 0x0036, dp           ; near part: starts lower, has its own address
    mov ram, tr
    ld 0x0031, dp
    mov ram, a
    sub tr, a
    ld 0x0035, dp
    mov ram, b
    ld 0x0034, dp
    jmp sa_calc
sa_far:
    ld 0x0031, dp
    mov ram, a
    ld 0x0033, dp
    mov ram, b
    ld 0x0032, dp
sa_calc:                      ; DP at the height of the part, its top in A, its address in B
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
    ld 0x003A, dp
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
    ld 0x0030, dp
    mov ram, l
    ld 0x0039, dp
    add n, b
    mov rom, ram
    ld 0x003B, dp
    mov b, ram
sa_same:
    ld UQ, dp
    mov ram, a
    ld 0x0038, dp
    and ram, a | dpinc
    mov a, k
    mov ram, l | dpinc
    ld 0x0000, a
    or m, a
    mov a, k
    mov ram, l | dpinc
    mov ram, a
    add n, a | ret

dm_srcb:
    mov a, tr
    ld 0x004C, dp
    xor ram, a
    jza sb_same
    mov tr, ram
    mov tr, a
    add tr, a
    mov a, tr
    add tr, a
    ld 753, tr
    add tr, a
    mov a, rp
    mov ram, a
    ld 33, tr
    sub tr, a
    jsa0 sb_far
    ld 0x0046, dp           ; near part: starts lower, has its own address
    mov ram, tr
    ld 0x0041, dp
    mov ram, a
    sub tr, a
    ld 0x0045, dp
    mov ram, b
    ld 0x0044, dp
    jmp sb_calc
sb_far:
    ld 0x0041, dp
    mov ram, a
    ld 0x0043, dp
    mov ram, b
    ld 0x0042, dp
sb_calc:                      ; DP at the height of the part, its top in A, its address in B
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
    ld 0x004A, dp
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
    ld 0x0040, dp
    mov ram, l
    ld 0x0049, dp
    add n, b
    mov rom, ram
    ld 0x004B, dp
    mov b, ram
sb_same:
    ld UQ, dp
    mov ram, a
    ld 0x0048, dp
    and ram, a | dpinc
    mov a, k
    mov ram, l | dpinc
    ld 0x0000, a
    or m, a
    mov a, k
    mov ram, l | dpinc
    mov ram, a
    add n, a | ret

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
    jrqm .+0
    mov a, drq
    ld CB, dp
    mov ram, a
    ld TOP, dp
    add ram, a
    jrqm .+0
    mov a, drq
    ld RC, dp
    mov ram, tr
    ld KIND, dp
    mov ram, a
    ld 0x0002, b
    and ram, b
    jzb up_nosky
    ld COL, dp              ; the sky turns with the view
    mov ram, a
    ld 510, tr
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
    jrqm .+0
    mov a, drq
    ld LENC, dp
    jrqm .+0
    mov ram, drq
    ret
up_noc:
    ld HDR, dp
    mov ram, a
    or a, a
    jza fl_none
    jrqm .+0
    mov a, drq
    ld CB, dp
    mov ram, a
    ld TOP, dp
    add ram, a
    jrqm .+0
    mov a, drq
    ret

; the upper or whole wall, rows T2 to UE
dm_mid:
    ld IDX, dp
    mov ram, a
    call dm_srca
    ld T2, dp
    add ram, a
    jrqm .+0
    mov a, drq
    ld T2, dp
    mov ram, tr
    ld UE, dp
    mov ram, a
    sub tr, a
    jrqm .+0
    mov a, drq
    ret

; the floor, rows B2 to BOT, as a run of its own
dm_flo:
    ld BOT, dp
    mov ram, a
    ld B2, dp
    sub ram, a
    jza fl_none
    ld 0x0010, a
    jrqm .+0
    mov a, drq
    ld CB, dp
    mov ram, a
    ld B2, dp
    add ram, a
    jrqm .+0
    mov a, drq
; the same, going on with a run
dm_flow:
    ld B2, dp
    mov ram, a
    mov ram, tr
    ld RF, dp
    add ram, a
    jrqm .+0
    mov a, drq
    ld BOT, dp
    mov ram, a
    sub tr, a
    jrqm .+0
    mov a, drq
fl_none:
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
    .needs dm_tab
    ld RX1, dp
    .rept 7
    call read_dp
    .endr
    ld RX1, dp
    mov ram, a
    ld VX, dp
    sub ram, a
    ld RX1, dp
    mov a, ram
    ld RY1, dp
    mov ram, a
    ld VY, dp
    sub ram, a
    ld RY1, dp
    mov a, ram
    ld RX2, dp
    mov ram, a
    ld VX, dp
    sub ram, a
    ld RX2, dp
    mov a, ram
    ld RY2, dp
    mov ram, a
    ld VY, dp
    sub ram, a
    ld RY2, dp
    mov a, ram
; which side is the eye on, and how far from the wall's line
    ld RY1, dp
    mov ram, k
    ld DX, dp
    mov ram, l
    ld 0x0000, b
    or n, b
    ld 0x0000, a
    or m, a
    ld RX1, dp
    mov ram, k
    ld DY, dp
    mov ram, l
    sub n, b
    sbb m, a
    or a, a
    jza sg_no
    jsa0 sg_no
    ld DIST, dp
    mov a, ram
    ld RX1, dp
    mov ram, k
    ld COS, dp
    mov ram, l
    ld 0x0000, b
    or n, b
    ld 0x0000, a
    or m, a
    ld RY1, dp
    mov ram, k
    ld SIN, dp
    mov ram, l
    add n, b
    adc m, a
    ld PZ1, dp
    mov a, ram
    ld RX1, dp
    mov ram, k
    ld SIN, dp
    mov ram, l
    ld 0x0000, b
    or n, b
    ld 0x0000, a
    or m, a
    ld RY1, dp
    mov ram, k
    ld COS, dp
    mov ram, l
    sub n, b
    sbb m, a
    ld PX1, dp
    mov a, ram
    ld RX2, dp
    mov ram, k
    ld COS, dp
    mov ram, l
    ld 0x0000, b
    or n, b
    ld 0x0000, a
    or m, a
    ld RY2, dp
    mov ram, k
    ld SIN, dp
    mov ram, l
    add n, b
    adc m, a
    ld PZ2, dp
    mov a, ram
    ld RX2, dp
    mov ram, k
    ld SIN, dp
    mov ram, l
    ld 0x0000, b
    or n, b
    ld 0x0000, a
    or m, a
    ld RY2, dp
    mov ram, k
    ld COS, dp
    mov ram, l
    sub n, b
    sbb m, a
    ld PX2, dp
    mov a, ram
; first column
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
    ld 0x00F0, a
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

; meanwhile: direction of the wall as the view sees it, texture position at the foot, 1 / distance
    ld DX, dp
    mov ram, k
    ld SIN, dp
    mov ram, l
    ld 0x0000, b
    or n, b
    ld 0x0000, a
    or m, a
    ld DY, dp
    mov ram, k
    ld COS, dp
    mov ram, l
    sub n, b
    sbb m, a
    shr1 a
    ld UXH, dp
    mov a, ram
    ld DX, dp
    mov ram, k
    ld COS, dp
    mov ram, l
    ld 0x0000, b
    or n, b
    ld 0x0000, a
    or m, a
    ld DY, dp
    mov ram, k
    ld SIN, dp
    mov ram, l
    add n, b
    adc m, a
    shr1 a
    ld UZH, dp
    mov a, ram
    ld DX, dp
    mov ram, k
    ld RX1, dp
    mov ram, l
    ld 0x0000, b
    or n, b
    ld 0x0000, a
    or m, a
    ld DY, dp
    mov ram, k
    ld RY1, dp
    mov ram, l
    add n, b
    adc m, a
    mov a, tr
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
    ld 36, l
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
    ld 398, tr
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
    ld FC, dp
    mov ram, l
    ld 36, a
    sub m, a
    ld TOP, dp
    sub ram, a
    jnsa0 .+2
    ld 0x0000, a
    add ram, a | dpinc
    sub ram, a
    jsa0 .+2
    ld 0x0000, a
    add ram, a | dpinc
    mov a, ram              ; T2: end of the ceiling
    ld KIND, dp
    mov ram, a
    shr1 a
    jca dc_portal

; ---- a wall that fills the column
    ld FF, dp
    mov ram, l
    ld 36, a
    sub m, a
    ld BOT, dp
    sub ram, a
    jsa0 .+2
    ld 0x0000, a
    add ram, a | dpinc
    sub ram, a
    jnsa0 .+2
    ld 0x0000, a
    add ram, a
    ld UE, dp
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
    ld 32, a
    jrqm .+0
    mov a, drq
    ld CB, dp
    mov ram, a
    ld T2, dp
    add ram, a
    jrqm .+0
    mov a, drq
    ld 0x0037, dp
    mov ram, a
    call dm_srca
    jrqm .+0
    mov a, drq
    ld MAG, dp
    jrqm .+0
    mov ram, drq
    ld T2, dp
    jrqm .+0
    mov ram, drq
    ld UE, dp
    jrqm .+0
    mov ram, drq
    ld UE, dp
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
    ld BC, dp
    mov ram, l
    ld 36, a
    sub m, a
    ld BOT, dp
    sub ram, a
    jsa0 .+2
    ld 0x0000, a
    add ram, a | dpinc
    sub ram, a
    jnsa0 .+2
    ld 0x0000, a
    add ram, a
    ld UE, dp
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
    ld 32, a
    jrqm .+0
    mov a, drq
    ld CB, dp
    mov ram, a
    ld T2, dp
    add ram, a
    jrqm .+0
    mov a, drq
    ld 0x0037, dp
    mov ram, a
    call dm_srca
    jrqm .+0
    mov a, drq
    ld MAG, dp
    jrqm .+0
    mov ram, drq
    ld T2, dp
    jrqm .+0
    mov ram, drq
    ld UE, dp
    jrqm .+0
    mov ram, drq
    jmp dp_updone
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
    ld FF, dp
    mov ram, l
    ld 36, a
    sub m, a
    ld BOT, dp
    sub ram, a
    jsa0 .+2
    ld 0x0000, a
    add ram, a | dpinc
    sub ram, a
    jnsa0 .+2
    ld 0x0000, a
    add ram, a
    ld B2, dp
    mov a, ram | dpinc
    mov a, ram
    ld KIND, dp
    mov ram, a
    ld 0x0008, tr
    and tr, a
    jza dp_nolow
    ld BF, dp
    mov ram, l
    ld 36, a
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
    ld 64, a
    jrqm .+0
    mov a, drq
    ld CB, dp
    mov ram, a
    ld NB2, dp
    add ram, a
    jrqm .+0
    mov a, drq
    ld 0x0047, dp
    mov ram, a
    call dm_srcb
    jrqm .+0
    mov a, drq
    ld MAG, dp
    jrqm .+0
    mov ram, drq
    ld NB2, dp
    jrqm .+0
    mov ram, drq
    ld B2, dp
    jrqm .+0
    mov ram, drq
    jmp dl_flo
dl_plain:                   ; lower wall, and the floor under it in the same run
    ld BOT, dp
    mov ram, a
    ld B2, dp
    sub ram, a
    ld 0x0018, a
    jnza .+2
    ld 0x0008, a
    jrqm .+0
    mov a, drq
    ld HDR, dp
    mov a, ram
    ld CB, dp
    mov ram, a
    ld NB2, dp
    add ram, a
    jrqm .+0
    mov a, drq
    ld IDX, dp
    mov ram, a
    call dm_srcb
    ld NB2, dp
    add ram, a
    jrqm .+0
    mov a, drq
    mov ram, tr
    ld B2, dp
    mov ram, a
    sub tr, a
    jrqm .+0
    mov a, drq
    ld HDR, dp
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

dc_next:
    ld CB, dp
    mov ram, a
    ld 72, tr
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

.data 0
dm_tab:                     ; size and distance by scale, column directions, column angles, size records
    .dw 0, 0, 0, 0, 0, 0, 0, 0
    .dw 0, 1, 2, 3, 4, 5, 5, 6
    .dw 6, 7, 8, 8, 9, 9, 9, 10
    .dw 10, 11, 11, 11, 12, 12, 12, 13
    .dw 18125, 17613, 17102, 16590, 16142, 15758, 15311, 14927
    .dw 14543, 14223, 13904, 13584, 13264, 12944, 12688, 12433
    .dw 12177, 11921, 11665, 11473, 11218, 11026, 10834, 10642
    .dw 10450, 10258, 10067, 9939, 9747, 9619, 9427, 9299
    .dw 9172, 8980, 8852, 8724, 8596, 8468, 8340, 8277
    .dw 8149, 8021, 7893, 7829, 7701, 7637, 7509, 7446
    .dw 7318, 7254, 7126, 7062, 6998, 6870, 6806, 6742
    .dw 6679, 6615, 6487, 6423, 6359, 6295, 6231, 6167
    .dw 6103, 6040, 5976, 5912, 5848, 5784, 5784, 5720
    .dw 5656, 5592, 5528, 5464, 5465, 5401, 5337, 5273
    .dw 5273, 5209, 5145, 5081, 5081, 5017, 4953, 4953
    .dw 4890, 4826, 4826, 4762, 4762, 4698, 4634, 4634
    .dw 4570, 4570, 4506, 4506, 4442, 4443, 4379, 4379
    .dw 4315, 4315, 4251, 4251, 4187, 4187, 4123, 4123
    .dw 4059, 4059, 3995, 3995, 3996, 3932, 3932, 3868
    .dw 3868, 3868, 3804, 3804, 3740, 3740, 3740, 3676
    .dw 28764, 27421, 26205, 25118, 24094, 23135, 22239, 21471
    .dw 20704, 20000, 19360, 18721, 18145, 17633, 17121, 16610
    .dw 16162, 15714, 15331, 14947, 14563, 14243, 13859, 13540
    .dw 13284, 12964, 12708, 12389, 12133, 11941, 11685, 11429
    .dw 11237, 11046, 10854, 10598, 10470, 10278, 10087, 9895
    .dw 9767, 9575, 9447, 9319, 9127, 9000, 8872, 8744
    .dw 8616, 8488, 8360, 8232, 8105, 8041, 7913, 7785
    .dw 7721, 7593, 7529, 7401, 7338, 7210, 7146, 7082
    .dw 6954, 6890, 6826, 6762, 6634, 6571, 6507, 6443
    .dw 6379, 6315, 6251, 6187, 6123, 6059, 5996, 5932
    .dw 5868, 5804, 5740, 5676, 5676, 5612, 5548, 5484
    .dw 5420, 5357, 5357, 5293, 5229, 5165, 5165, 5101
    .dw 5037, 5037, 4973, 4909, 4909, 4846, 4846, 4782
    .dw 4718, 4718, 4654, 4654, 4590, 4526, 4526, 4462
    .dw 4462, 4398, 4399, 4335, 4335, 4271, 4271, 4207
    .dw 4207, 4143, 4143, 4079, 4079, 4079, 4015, 4015
    .dw 3951, 3952, 3888, 3888, 3888, 3824, 3824, 3824
    .dw 3760, 3760, 3696, 3696, 3696, 3632, 3632, 3632
    .dw 3568, 3568, 3569, 3505, 3505, 3505, 3441, 3441
    .dw 3441, 3377, 3377, 3377, 26225, 25074, 24050, 23154
    .dw 22259, 21427, 20724, 20020, 19316, 18741, 18165, 17589
    .dw 17077, 16630, 16182, 15734, 15350, 14903, 14583, 14199
    .dw 13879, 13560, 13240, 12984, 12664, 12408, 12153, 11897
    .dw 11705, 11449, 11257, 11002, 10810, 10618, 10426, 10234
    .dw 10106, 9915, 9723, 9595, 9467, 9275, 9147, 9019
    .dw 8891, 8763, 8635, 8507, 8379, 8251, 8123, 7995
    .dw 7931, 7803, 7739, 7611, 7483, 7419, 7355, 7227
    .dw 7163, 7035, 6971, 6907, 6843, 6715, 6651, 6587
    .dw 6523, 6459, 6395, 6331, 6267, 6203, 6139, 6075
    .dw 6011, 5947, 5883, 5819, 5755, 5691, 5627, 5563
    .dw 5563, 5499, 5435, 5371, 5307, 5307, 5243, 5179
    .dw 5179, 5115, 5051, 5051, 4987, 4923, 4923, 4859
    .dw 4795, 4795, 4731, 4731, 4667, 4603, 24576, 23593
    .dw 22686, 21845, 21065, 20339, 19661, 19027, 18432, 17873
    .dw 17348, 16852, 16384, 15941, 15522, 15124, 14746, 14386
    .dw 14043, 13717, 13405, 13107, 12822, 12549, 12288, 12037
    .dw 11796, 11565, 11343, 11129, 10923, 10724, 10533, 10348
    .dw 10169, 9997, 9830, 9669, 9513, 9362, 9216, 9074
    .dw 8937, 8803, 8674, 8548, 8426, 8307, 8192, 8080
    .dw 7971, 7864, 7761, 7660, 7562, 7466, 7373, 7282
    .dw 7193, 7106, 7022, 6939, 6858, 6780, 6703, 6627
    .dw 6554, 6482, 6411, 6342, 6275, 6209, 6144, 6081
    .dw 6019, 5958, 5898, 5840, 5783, 5726, 5671, 5617
    .dw 5564, 5512, 5461, 5411, 5362, 5314, 5266, 5220
    .dw 5174, 5129, 5085, 5041, 4999, 4957, 4915, 4875
    .dw 4835, 4795, 4757, 4719, 4681, 4644, 33061, 33646
    .dw 34231, 34816, 35401, 35986, 36571, 37157, 37742, 38327
    .dw 38912, 39497, 40082, 40667, 41253, 41838, 42423, 43008
    .dw 43593, 44178, 44763, 45349, 45934, 46519, 47104, 47689
    .dw 48274, 48859, 49445, 50030, 50615, 51200, 51785, 52370
    .dw 52955, 53541, 54126, 54711, 55296, 55881, 56466, 57051
    .dw 57637, 58222, 58807, 59392, 59977, 60562, 61147, 61733
    .dw 62318, 62903, 63488, 64073, 64658, 65243, 293, 878
    .dw 1463, 2048, 2633, 3218, 3803, 4389, 4974, 5559
    .dw 6144, 6729, 7314, 7899, 8485, 9070, 9655, 10240
    .dw 10825, 11410, 11995, 12581, 13166, 13751, 14336, 14921
    .dw 15506, 16091, 16677, 17262, 17847, 18432, 19017, 19602
    .dw 20187, 20773, 21358, 21943, 22528, 23113, 23698, 24283
    .dw 24869, 25454, 26039, 26624, 27209, 27794, 28379, 28965
    .dw 29550, 30135, 30720, 31305, 31890, 32475, 8145, 8050
    .dw 7954, 7856, 7756, 7654, 7550, 7445, 7337, 7228
    .dw 7117, 7004, 6888, 6771, 6652, 6531, 6408, 6282
    .dw 6155, 6025, 5893, 5759, 5623, 5485, 5344, 5202
    .dw 5057, 4910, 4761, 4610, 4457, 4302, 4144, 3985
    .dw 3824, 3660, 3495, 3328, 3159, 2989, 2816, 2643
    .dw 2467, 2291, 2113, 1933, 1753, 1571, 1389, 1205
    .dw 1021, 836, 651, 465, 279, 93, 65443, 65257
    .dw 65071, 64885, 64700, 64515, 64331, 64147, 63965, 63783
    .dw 63603, 63423, 63245, 63069, 62893, 62720, 62547, 62377
    .dw 62208, 62041, 61876, 61712, 61551, 61392, 61234, 61079
    .dw 60926, 60775, 60626, 60479, 60334, 60192, 60051, 59913
    .dw 59777, 59643, 59511, 59381, 59254, 59128, 59005, 58884
    .dw 58765, 58648, 58532, 58419, 58308, 58199, 58091, 57986
    .dw 57882, 57780, 57680, 57582, 57486, 57391, 256, 0
    .dw 0, 34, 256, 3, 3, 37, 256, 6
    .dw 6, 41, 256, 9, 9, 46, 256, 12
    .dw 12, 51, 256, 15, 16, 57, 256, 18
    .dw 20, 63, 256, 21, 24, 70, 256, 24
    .dw 29, 77, 512, 27, 34, 86, 512, 32
    .dw 45, 95, 512, 37, 57, 106, 512, 42
    .dw 71, 117, 512, 47, 86, 130, 512, 52
    .dw 103, 145, 1024, 57, 122, 161, 1024, 66
    .dw 163, 178, 1024, 75, 208, 198, 1024, 84
    .dw 258, 220, 1024, 93, 313, 244, 1024, 102
    .dw 374, 271, 1024, 111, 442, 300, 2048, 120
    .dw 517, 334, 2048, 137, 684, 370, 2048, 154
    .dw 869, 411, 2048, 171, 1075, 456, 2048, 188
    .dw 1303, 506, 2048, 205, 1556, 562, 2048, 222
    .dw 1837, 624, 4096, 239, 2149, 692, 4096, 272
    .dw 2841, 769, 4096, 305, 3610, 853, 4096, 338
    .dw 4463, 947, 4096, 371, 5410, 1051, 4096, 404
    .dw 6461, 1167, 4096, 437, 7628, 1295, 4096, 470
    .dw 8923, 1438, 4096, 503, 10361, 1596, 4096, 536
    .dw 11957, 1771, 4096, 569, 13728, 1966
