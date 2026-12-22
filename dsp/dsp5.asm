; DSP-5 firmware for the NEC uPD77C25 on the Super EverDrive X6.
; 2048 instructions, 1024 data words, 256 words of RAM. The host port is
; 16-bit, low byte first.
;
; "add ram, a | mov b, k | dpinc" is one instruction: the ALU and the move see
; the registers as they were, and the pointer steps last. ".+2" is the address
; two instructions on. TRB is 0 when a command starts.
;
; RAM
;   00..09 view: sprite depth offset, columns, sine and cosine for sprites,
;          sine, cosine, half of columns, half the height << 8 (two words)
;   10..18 matrix, row-major Q8.8
;   19..1E camera x, y, z, angle, scale, pitch
;   20..3F scratch of the numbered commands $03 to $0A
;   40..47 view x, y, angle, focal length, centre column, wall height scale
;   48..7F scratch of ANGLES, WALL, SPRITE, and BILLBOARD
;   80..85 screen of POLYGON: x scale, x offset, width, y scale, y offset, height
;   90..FF the shape POLYGON is drawing; it also uses 20..3F as scratch

.prog

reset:
    call init_state

main:
    ld 0x0000, trb
    call read_word
    ld 0x00FF, tr
    and tr, a
    shr1 a                  ; a tree on the opcode bits, low bit first
    jca m_1
    shr1 a
    jca m_10
    shr1 a
    jca m_100
    shr1 a
    jca m_1000
    jza cmd_ident           ; 00
    dec a
    jza cmd_sprite          ; 10
    jmp cmd_unknown
m_1000:
    jza cmd_project         ; 08
    jmp cmd_unknown
m_100:
    shr1 a
    jnza cmd_unknown
    jca cmd_caps            ; 0C
    jmp cmd_atan            ; 04
m_10:
    shr1 a
    jca m_110
    shr1 a
    jnza m_10hi
    jca cmd_dot             ; 0A
    jmp cmd_camera          ; 02
m_110:
    shr1 a
    jnza cmd_unknown
    jca cmd_angles          ; 0E
    jmp cmd_recip           ; 06
m_1:
    shr1 a
    jca m_11
    shr1 a
    jca m_101
    shr1 a
    jnza m_1hi
    jca cmd_mode7           ; 09
    jmp cmd_matrix          ; 01
m_1hi:
    jca cmd_unknown
    dec a
    jza cmd_board           ; 11
    jmp cmd_unknown
m_10hi:
    jca cmd_unknown
    dec a
    jza cmd_screen          ; 12
    jmp cmd_unknown
m_11hi:
    jca cmd_unknown
    dec a
    jza cmd_poly            ; 13
    jmp cmd_unknown
m_101:
    shr1 a
    jnza cmd_unknown
    jca cmd_view            ; 0D
    jmp cmd_dist            ; 05
m_11:
    shr1 a
    jca m_111
    shr1 a
    jnza m_11hi
    jca cmd_reset           ; 0B
    jmp cmd_sincos          ; 03
m_111:
    shr1 a
    jnza cmd_unknown
    jca cmd_wall            ; 0F
    jmp cmd_rotate          ; 07

cmd_unknown:
    ld 0xFFFF, a
reply:
    call write_word
    jmp main

; ---- host port -----------------------------------------------------------

read_word:
    mov drq, none
    jrqm .+0
    mov dr, a | ret

write_word:
    mov a, drq
    jrqm .+0
    ret

; Read a word into RAM and step DP inside its row of 16.
read_dp:
    mov drq, none
    jrqm .+0
    mov dr, ram | dpinc | ret

; A = abs(A). 0x8000 becomes 0x7FFF. Uses TR.
abs_a:
    or a, a
    jnsa0 abs_pos
    mov a, tr
    ld 0x0000, a
    sub tr, a
    jnsa0 abs_pos
    ld 0x7FFF, a
abs_pos:
    ret

; ---- state ---------------------------------------------------------------

init_state:
    ld 0x0010, dp
    ld 0x0100, a
    ld 0x0000, b
    mov a, ram | dpinc      ; identity matrix
    .rept 3
    mov b, ram | dpinc
    .endr
    mov a, ram | dpinc
    .rept 3
    mov b, ram | dpinc
    .endr
    mov a, ram | dpinc
    .rept 4
    mov b, ram | dpinc      ; camera x, y, z, angle
    .endr
    mov a, ram | dpinc      ; scale 1.0
    mov b, ram | ret        ; pitch

cmd_reset:
    call init_state
    ld 0x000B, a
    jmp reply

cmd_ident:
    ld 0x00D5, a
    call write_word
    ld 0x0100, a
    jmp reply

cmd_caps:
    ld 0x0013, a            ; the highest opcode this program knows
    jmp reply

cmd_matrix:
    ld 0x0010, dp
    .rept 9
    call read_dp
    .endr
    ld 0x0001, a
    jmp reply

cmd_camera:
    ld 0x0019, dp
    .rept 6
    call read_dp
    .endr
    ld 0x0002, a
    jmp reply

; ---- arithmetic ----------------------------------------------------------

; K * L with one of them Q1.15, rounded, in A. TRB must be 0. Uses B.
q115:
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    shl1 b
    adc trb, a | ret

; K * L, Q8.8 each, in A as Q8.8, truncated. Uses B.
q88:
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    .rept 7
    shl1 b
    shl1 a
    .endr
    ret

; Unsigned A:B / TR, TR below 0x8000. Quotient in A, 0xFFFF if it does not fit.
; Each borrow goes from A's carry into B through shl1, so B ends up holding the
; quotient inverted.
div:
    sub tr, a
    jnca div_sat
    add tr, a
    .rept 16
    shl1 b
    shl1 a
    sub tr, a
    jnca .+2
    add tr, a
    .endr
    shl1 b
    not b
    mov b, a | ret
div_sat:
    ld 0xFFFF, a
    ret

; ---- sine / cosine -------------------------------------------------------
; Angle in A. Sine in $20, cosine in $21. Full circle is 65536.
; The sine table starts at data word 0, so an index is an address.

sincos:
    mov a, b
    ld 0x3FFF, tr
    and tr, a
    jza sc_axis
    .rept 6
    shr1 a
    .endr
    mov a, rp
    mov a, tr
    mov rom, k              ; the table going up
    ld 0x0100, a
    sub tr, a
    mov a, rp
    mov rom, l              ; and coming down
    ld 0x0020, dp
    mov b, a
    shl1 a                  ; carry = lower half, sign = odd quarter
    jsa0 sc_odd
    jca sc_q2
    mov k, ram | dpinc
    mov l, ram | ret
sc_q2:
    ld 0x0000, a
    sub k, a
    mov a, ram | dpinc
    ld 0x0000, a
    sub l, a
    mov a, ram | ret
sc_odd:
    jca sc_q3
    mov l, ram | dpinc
    ld 0x0000, a
    sub k, a
    mov a, ram | ret
sc_q3:
    ld 0x0000, a
    sub l, a
    mov a, ram | dpinc
    mov k, ram | ret
sc_axis:                    ; the four axes are exact
    ld 0x0020, dp
    ld 0x0000, tr
    mov b, a
    shl1 a
    jsa0 ax_odd
    ld 0x7FFF, a
    jnca ax_even
    ld 0x8000, a
ax_even:
    mov tr, ram | dpinc
    mov a, ram | ret
ax_odd:
    ld 0x7FFF, a
    jnca ax_o1
    ld 0x8000, a
ax_o1:
    mov a, ram | dpinc
    mov tr, ram | ret

cmd_sincos:
    call read_word
    call sincos
    ld 0x0020, dp
    mov ram, a
    call write_word
    ld 0x0021, dp
    mov ram, a
    jmp reply

; Sine of A in A, interpolated between table words. Uses B, TR, TRB, K, L.
sinf:
    mov a, trb
    ld 0x3FFF, tr
    and tr, a
    mov a, tr
    mov trb, a
    shl1 a
    mov tr, a
    jnsa0 sf_up
    ld 0x4000, a
    sub tr, a
    mov a, tr
sf_up:
    ld 0x003F, b
    and tr, b
    xchg b
    add b, b
    mov b, l                ; the low 6 bits as a fraction
    .rept 6
    shr1 a
    .endr
    inc a
    mov a, rp
    mov rom, a | rpdec
    sub rom, a | mov rom, tr
    mov a, k
    mov tr, a
    add m, a
    mov a, tr
    mov trb, a
    or a, a
    ld 0x0000, a
    jsa0 sf_neg
    mov tr, a | ret
sf_neg:
    sub tr, a | ret

; ---- atan2(y, x) with the words ordered x then y ------------------------

cmd_atan:
    ld 0x0022, dp
    call read_dp
    call read_dp
    ld 0x0023, dp
    mov ram, a
    call abs_a
    mov a, trb
    ld 0x0022, dp
    mov ram, a
    call abs_a
    mov trb, tr
    sub tr, a
    jza at_eq
    jca at_steep
    add tr, a
    mov a, tr
    mov trb, a
    call atan_ratio
    jmp at_place
at_eq:
    mov trb, a
    or a, a
    jza at_out
    ld 0x2000, a
    jmp at_place
at_steep:
    add tr, a
    call atan_ratio
    mov a, tr
    ld 0x4000, a
    sub tr, a
at_place:                   ; A = first octant pair; $22 and $23 still hold the signs
    mov a, tr
    ld 0x0022, dp
    mov ram, a
    or a, a
    jnsa0 at_xp
    ld 0x8000, a
    sub tr, a
    mov a, tr
at_xp:
    ld 0x0023, dp
    mov ram, a
    or a, a
    ld 0x0000, a
    jsa0 at_yn
    mov tr, a
    jmp at_out
at_yn:
    sub tr, a
at_out:
    jmp reply

; atan(A / tr) for 0 <= A < tr < 32768. Returns the table angle in A.
; The table takes 8 ratio bits, so this is an 8-step divide.
atan_ratio:
    ld 0x0000, b
    or b, b
    .rept 8
    shl1 a
    sub tr, a
    shl1 b
    jnca .+2
    add tr, a
    .endr
    mov b, a
    ld 0x00FF, tr
    xor tr, a
    ld atan, tr
    add tr, a
    mov a, rp
    mov rom, a | ret

; ---- distance ------------------------------------------------------------
; Squares are summed doubled, the way the multiplier leaves them. Once the sum
; needs bit 31 the root is out of range, and it stays pinned there.

cmd_dist:
    ld 0x0034, dp
    ld 0x0000, a
    mov a, ram | dpinc
    mov a, ram
    call dist_add
    call dist_add
    call dist_add
    ld 0x0034, dp
    mov ram, a
    or a, a
    ld 0x7FFF, a
    jsa0 reply
    ld 0x0000, a
    ld 0x0036, dp
    mov a, ram
    ld 0x4000, trb
is_loop:                    ; try each bit of the root, highest first
    ld 0x0036, dp
    mov ram, a
    or trb, a
    mov a, k
    mov a, l
    mov a, tr
    ld 0x0034, dp
    mov ram, a | dpinc
    mov ram, b
    sub n, b
    sbb m, a
    jca is_big
    ld 0x0036, dp
    mov tr, ram
is_big:
    mov trb, a
    shr1 a
    mov a, trb
    jnza is_loop
    ld 0x0036, dp
    mov ram, a
    jmp reply

dist_add:
    call read_word
    call abs_a
    mov a, k
    mov a, l
    ld 0x0035, dp
    mov ram, b
    add n, b
    mov b, ram | dpdec
    mov ram, a
    adc m, a
    mov a, ram
    jnsa0 da_ok
    ld 0x8000, a
    mov a, ram
da_ok:
    ret

; ---- reciprocal of a Q8.8 number -----------------------------------------

cmd_recip:
    call read_word
    ld 0x0022, dp
    mov a, ram
    call abs_a
    jza rc_zero
    mov a, tr
    ld 0x0080, a
    ld 0x0000, b
    call div
    ld 0x0000, trb
    or a, a
    jnsa0 rc_ok
    ld 0x7FFF, a
    ld 0x0002, trb
rc_ok:
    mov a, tr
    ld 0x0022, dp
    mov ram, a
    or a, a
    ld 0x0000, a
    jsa0 rc_neg
    mov tr, a
    jmp rc_out
rc_neg:
    sub tr, a
rc_out:
    call write_word
    mov trb, a
    jmp reply
rc_zero:
    ld 0x7FFF, a
    call write_word
    ld 0x0001, a
    jmp reply

; ---- rotate --------------------------------------------------------------

cmd_rotate:
    call read_word
    or a, a
    jza main
    ld 0x0029, dp
    mov a, ram
    call read_word
    call sincos
rot_loop:
    ld 0x0022, dp
    call read_dp
    call read_dp
    ld 0x0023, dp           ; y * sin
    mov ram, k
    ld 0x0020, dp
    mov ram, l
    call q115
    mov a, tr
    ld 0x0022, dp           ; x * cos
    mov ram, k
    ld 0x0021, dp
    mov ram, l
    call q115
    sub tr, a
    mov a, drq              ; the second result is worked out while this one is read
    ld 0x0020, dp           ; x * sin
    mov ram, l
    call q115
    mov a, tr
    ld 0x0023, dp           ; y * cos
    mov ram, k
    ld 0x0021, dp
    mov ram, l
    call q115
    add tr, a
    jrqm .+0
    call write_word
    ld 0x0029, dp
    mov ram, a
    dec a
    mov a, ram
    jnza rot_loop
    jmp main

; ---- project -------------------------------------------------------------

cmd_project:
    call read_word
    or a, a
    jza main
    ld 0x0029, dp
    mov a, ram
prj_loop:
    ld 0x0022, dp
    call read_dp
    call read_dp
    call read_dp
    ld 0x0010, dp
    mov ram, k
    ld 0x0022, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    mov a, ram
    ld 0x0011, dp
    mov ram, k
    ld 0x0023, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    add ram, a
    mov a, ram
    ld 0x0012, dp
    mov ram, k
    ld 0x0024, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    add ram, a
    mov a, ram
    ld 0x0030, dp
    mov a, ram
    ld 0x0013, dp
    mov ram, k
    ld 0x0022, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    mov a, ram
    ld 0x0014, dp
    mov ram, k
    ld 0x0023, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    add ram, a
    mov a, ram
    ld 0x0015, dp
    mov ram, k
    ld 0x0024, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    add ram, a
    mov a, ram
    ld 0x0031, dp
    mov a, ram
    ld 0x0016, dp
    mov ram, k
    ld 0x0022, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    mov a, ram
    ld 0x0017, dp
    mov ram, k
    ld 0x0023, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    add ram, a
    mov a, ram
    ld 0x0018, dp
    mov ram, k
    ld 0x0024, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    add ram, a
    mov a, ram
    ld 0x0032, dp
    mov a, ram
    or a, a                 ; divisor: rz, or 0x0040 if it is below that
    jsa0 pj_near
    ld 0x0040, tr
    sub tr, a
    jsa0 pj_near
    add tr, a
    jmp pj_z
pj_near:
    ld 0x0040, a
pj_z:
    ld 0x0032, dp
    mov a, ram
    ld 0x0030, dp
    call project_div
    mov a, drq              ; y is divided while x is read
    ld 0x0031, dp
    call project_div
    jrqm .+0
    call write_word
    ld 0x0029, dp
    mov ram, a
    dec a
    mov a, ram
    jnza prj_loop
    jmp main

; Divide the signed Q8.8 word at DP by $32. Result in A, 0x8001..0x7FFF.
project_div:
    mov ram, a
    mov a, trb              ; keeps the sign
    call abs_a
    xchg a
    mov a, tr
    ld 0xFF00, b
    and tr, b
    ld 0x00FF, a
    and tr, a
    ld 0x0032, dp
    mov ram, tr
    call div
    or a, a
    jnsa0 pd_fits
    ld 0x7FFF, a
pd_fits:
    mov a, tr
    mov trb, a
    or a, a
    ld 0x0000, a
    jsa0 pd_neg
    mov tr, a | ret
pd_neg:
    sub tr, a | ret

; ---- mode 7 band ---------------------------------------------------------

cmd_mode7:
    call read_word
    ld 0x001E, dp
    add ram, a
    ld 0x0070, tr
    sub tr, a
    ld 0x002A, dp
    mov a, ram              ; line - horizon
    call read_word
    or a, a
    jza main
    ld 0x0029, dp
    mov a, ram
    ld 0x001C, dp
    mov ram, a
    call sincos
    ld 0x001D, dp
    mov ram, a
    xchg a
    mov a, tr
    ld 0xFF00, b
    and tr, b
    ld 0x002C, dp
    mov b, ram
    ld 0x00FF, a
    and tr, a
    ld 0x002B, dp
    mov a, ram              ; scale << 8, high word
m7_loop:
    ld 0x002A, dp
    mov ram, a
    or a, a
    jsa0 m7_near
    jnza m7_rel
m7_near:
    ld 0x0001, a
m7_rel:
    mov a, tr
    ld 0x002B, dp
    mov ram, a | dpinc
    mov ram, b
    call div
    or a, a
    jnsa0 m7_fits
    ld 0x7FFF, a
m7_fits:
    mov a, k
    ld 0x0021, dp
    mov ram, l
    call q115
    ld 0x0030, dp
    mov a, ram
    ld 0x0020, dp
    mov ram, l
    call q115
    ld 0x0031, dp
    mov a, ram
    jrqm .+0                ; the previous line's D
    ld 0x0030, dp
    mov ram, a
    call write_word         ; A
    ld 0x0031, dp
    mov ram, a
    mov a, tr
    call write_word         ; B
    ld 0x0000, a
    sub tr, a
    call write_word         ; C = -B
    ld 0x0030, dp
    mov ram, drq            ; D; the next line is worked out while it is read
    ld 0x002A, dp
    mov ram, a
    inc a
    mov a, ram
    ld 0x0029, dp
    mov ram, a
    dec a
    mov a, ram
    jnza m7_loop
    jrqm .+0
    jmp main

; ---- dot product ---------------------------------------------------------

cmd_dot:
    ld 0x0000, a
    ld 0x0033, dp
    mov a, ram
    call dot_pair
    call dot_pair
    call dot_pair
    jmp reply
dot_pair:
    call read_word
    mov a, k
    call read_word
    mov a, l
    call q88
    ld 0x0033, dp
    add ram, a
    mov a, ram | ret

; ---- view: x, y, angle, focal length and centre in columns, wall height ---

cmd_view:
    ld 0x0040, dp
    .rept 6
    call read_dp
    .endr
    ld 0x0000, dp
    .rept 4
    call read_dp
    .endr
    ld 0x0001, dp
    mov ram, a
    shr1 a
    ld 0x0007, dp
    mov a, ram
    ld 0x0042, dp
    mov ram, a
    call sinf
    ld 0x0005, dp
    mov a, ram
    ld 0x0042, dp
    mov ram, a
    ld 0x4000, tr
    add tr, a
    call sinf
    ld 0x0006, dp
    mov a, ram
    ld 0x0045, dp
    mov ram, a
    shr1 a
    ld 0x0008, dp
    xchg a
    mov a, tr
    ld 0x00FF, b
    and tr, b
    mov b, ram | dpinc
    ld 0xFF00, a
    and tr, a
    mov a, ram
    ld 0x0000, trb
    ld 0x0043, dp           ; height / focal length * 2^19, for WALL
    mov ram, tr
    ld 0x0045, dp
    mov ram, a
    .rept 3
    shr1 a
    .endr
    ld 0x0000, b
    call div
    mov a, k
    ld 0x0020, l
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x0046, dp
    mov a, ram | dpinc
    mov b, ram
    ld 0x000D, a
    jmp reply

; ---- both ends of a line, as angles from the view ------------------------

cmd_angles:
    call rel_point
    mov drq, none           ; ask for x2; the first angle is worked out meanwhile
    call atanf
    ld 0x0042, dp
    sub ram, a
    ld 0x0054, dp
    mov a, ram
    jrqm .+0
    mov dr, a
    call rel_have
    ld 0x0054, dp
    mov ram, drq            ; the second angle is worked out while this one is read
    call atanf
    ld 0x0042, dp
    sub ram, a
    jrqm .+0
    jmp reply

; Read a map point (y grows downwards) into $50, $51 as x - vx, vy - y.
rel_point:
    call read_word
rel_have:
    ld 0x0040, dp
    sub ram, a
    ld 0x0050, dp
    mov a, ram
    call read_word
    mov a, tr
    ld 0x0041, dp
    mov ram, a
    sub tr, a
    ld 0x0051, dp
    mov a, ram | ret

; atan2 of $50, $51 in A, interpolated between table words.
atanf:
    ld 0x0051, dp
    mov ram, a
    call abs_a
    mov a, trb
    ld 0x0050, dp
    mov ram, a
    call abs_a
    mov trb, tr
    sub tr, a
    jza af_eq
    jca af_steep
    add tr, a
    mov a, tr
    mov trb, a
    call ratiof
    jmp af_place
af_eq:
    mov trb, a
    or a, a
    jza af_zero
    ld 0x2000, a
    jmp af_place
af_steep:
    add tr, a
    call ratiof
    mov a, tr
    ld 0x4000, a
    sub tr, a
af_place:
    mov a, tr
    ld 0x0050, dp
    mov ram, a
    or a, a
    jnsa0 af_xp
    ld 0x8000, a
    sub tr, a
    mov a, tr
af_xp:
    ld 0x0051, dp
    mov ram, a
    or a, a
    ld 0x0000, a
    jsa0 af_yn
    mov tr, a
af_zero:
    ret
af_yn:
    sub tr, a | ret

; atan(A / tr) for 0 <= A < tr < 32768.
ratiof:
    ld 0x0000, b
    call div
    mov a, tr
    ld 0x00FF, b
    and tr, b
    xchg b
    shr1 b
    ld 0x7FFF, trb
    and trb, b
    mov b, l                ; low ratio byte as a fraction
    xchg a
    ld 0x00FF, tr
    and tr, a
    ld atan, tr
    add tr, a
    inc a
    mov a, rp
    mov rom, a | rpdec
    sub rom, a | mov rom, tr
    mov a, k
    mov tr, a
    add m, a | ret

; ---- one flat wall, column by column --------------------------------------
; In: angle from the wall's normal to the view, distance to the wall's plane
; (negative mirrors the texture), texture position at the foot of the normal,
; first column, count. Out for each column: texture position, half height.
;
; With x = centre - column, S and C the sine and cosine of the angle and F the
; focal length, both numbers below are straight lines in x:
;     D = F*C - x*S          N = F*S + x*C
;     position = offset + distance * N / D       half height = D / (2 * distance) * height / F
; $60 D, $64 N, $70 and $74 their steps, all Q8.24. $68 = height scale / distance.

cmd_wall:                   ; each argument is asked for early and awaited late
    call read_word
    mov a, tr
    ld 0x0048, dp
    mov a, ram
    mov drq, none           ; distance
    ld 0x0042, dp
    mov ram, a
    sub tr, a
    mov a, b
    ld 0x3FFF, tr
    and tr, a
    jnza wl_any
    ld 0x0005, dp           ; a whole number of quarter turns from the view:
    mov ram, tr             ; its sine and cosine are already here
    ld 0x0006, dp
    mov ram, trb
    ld 0x0058, dp
    mov b, a
    shl1 a
    ld 0x0000, a
    jsa0 wl_odd
    jca wl_half
    mov tr, ram | dpinc
    mov trb, ram
    jmp wl_dist
wl_half:
    sub tr, a
    mov a, ram | dpinc
    ld 0x0000, a
    sub trb, a
    mov a, ram
    jmp wl_dist
wl_odd:
    jca wl_q3
    sub trb, a
    mov a, ram | dpinc
    mov tr, ram
    jmp wl_dist
wl_q3:
    mov trb, ram | dpinc
    sub tr, a
    mov a, ram
    jmp wl_dist
wl_any:
    ld 0x0048, dp
    mov ram, a
    call sinf
    ld 0x0058, dp
    mov a, ram
    ld 0x0048, dp
    mov ram, a
    ld 0x4000, tr
    add tr, a
    call sinf
    ld 0x0059, dp
    mov a, ram
wl_dist:
    jrqm .+0
    mov dr, a
    mov drq, none           ; offset
    ld 0x005A, dp
    mov a, ram              ; its sign is the texture's direction
    call abs_a
    ld 0x0049, dp
    mov a, ram
    mov a, tr
    ld 0x0046, dp
    mov ram, a | dpinc
    mov ram, b
    call div
    or a, a
    jnsa0 wl_g
    ld 0x7FFF, a            ; the wall touches the eye
wl_g:
    ld 0x0068, dp
    mov a, ram
    jrqm .+0
    ld 0x004A, dp
    mov dr, ram
    mov drq, none           ; first column
    jrqm .+0
    mov dr, a
    mov drq, none           ; count
    xchg a
    mov a, tr
    ld 0x0044, dp
    mov ram, a
    sub tr, a
    ld 0x005B, dp
    mov a, ram              ; x of the first column

    ld 0x0043, dp           ; D = F*C - x*S
    mov ram, k
    ld 0x0059, dp
    mov ram, l
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x005B, dp
    mov ram, k
    ld 0x0058, dp
    mov ram, l
    sub n, b
    sbb m, a
    ld 0x0060, dp
    mov a, ram | dpinc
    mov b, ram
    ld 0x0100, k            ; its step, + S
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x0070, dp
    mov a, ram | dpinc
    mov b, ram
    ld 0x0059, dp           ; N = x*C + F*S
    mov ram, l
    ld 0x0000, a            ; its step, - C
    ld 0x0000, b
    sub n, b
    sbb m, a
    ld 0x0074, dp
    mov a, ram | dpinc
    mov b, ram
    ld 0x005B, dp
    mov ram, k
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x0043, dp
    mov ram, k
    ld 0x0058, dp
    mov ram, l
    add n, b
    adc m, a
    ld 0x0064, dp
    mov a, ram | dpinc
    mov b, ram
    ld 0x005A, dp
    mov ram, a
    or a, a
    jnsa0 wl_front
    ld 0x0064, dp           ; mirrored: turn N round
    call neg32
    ld 0x0074, dp
    call neg32
wl_front:
    jrqm .+0
    mov dr, a
    ld 0x004C, dp
    mov a, ram
    or a, a
    jza main

wl_loop:
    ld 0x0060, dp
    mov ram, a
    or a, a
    jsa0 wl_low
    jnza wl_d
wl_low:
    ld 0x0001, a
wl_d:
    ld 0x006A, dp
    mov a, ram
    ld 0x0064, dp
    mov ram, a
    call abs_a
    mov a, k
    ld 0x0049, dp
    mov ram, l
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x006A, dp
    mov ram, tr
    call div                ; twice distance * |N| / D
    or a, a
    jnsa0 wl_q
    ld 0x7FFF, a
wl_q:
    shr1 a
    mov a, tr
    ld 0x0064, dp
    mov ram, a
    or a, a
    ld 0x004A, dp
    mov ram, a
    jsa0 wl_minus
    add tr, a
    jmp wl_u
wl_minus:
    sub tr, a
    jnsa0 wl_u
    ld 0x0000, a
wl_u:
    ld 0xFFF0, tr           ; whole tiles in the top six bits, then 64ths
    shl1 a
    shl1 a
    and tr, a
    ld 0x006B, dp
    mov a, ram
    ld 0x006A, dp           ; half height
    mov ram, k
    ld 0x0068, dp
    mov ram, l
    ld 0x0000, a
    or m, a
    mov a, trb
    ld 0xF000, tr
    and tr, a
    ld 0x7FFF, a
    jnza wl_h
    mov trb, a
    ld 0x0000, b
    or n, b
    .rept 3
    shl1 b
    shl1 a
    .endr
wl_h:
    ld 0x006C, dp
    mov a, ram
    ld 0x0061, dp           ; next column: D and N one step on
    mov ram, b | dpx 1
    add ram, b | dpx 1
    mov b, ram | dpdec
    mov ram, a | dpx 1
    adc ram, a | dpx 1
    mov a, ram
    ld 0x0065, dp
    mov ram, b | dpx 1
    add ram, b | dpx 1
    mov b, ram | dpdec
    mov ram, a | dpx 1
    adc ram, a | dpx 1
    mov a, ram
    jrqm .+0                ; the previous height
    ld 0x006B, dp
    mov ram, drq
    jrqm .+0
    ld 0x006C, dp
    mov ram, drq            ; the next column is worked out while this one is drawn
    ld 0x004C, dp
    mov ram, a
    dec a
    mov a, ram
    jnza wl_loop
    jrqm .+0
    jmp main

; ---- an upright sprite at a map point --------------------------------------
; In: x, y, width in texels. Out: half height (0 = not in view, and nothing
; follows), first column, last column, texels per column in Q8.8.
; Every product and quotient drops its fraction, towards zero.

; K * L, one of them Q1.15, towards zero, in A. TRB must be 0. Uses B.
q115z:
    ld 0x0000, a
    or m, a
    jsa0 qz_neg
    ret
qz_neg:
    ld 0xFFFF, b
    add n, b
    adc trb, a | ret

cmd_sprite:
    call read_word
    mov drq, none           ; y, while x is worked on
    ld 0x0040, dp
    sub ram, a
    mov a, k                ; x - vx
    ld 0x0002, dp
    mov ram, l
    call q115z
    ld 0x0051, dp
    mov a, ram
    ld 0x0003, dp
    mov ram, l
    call q115z
    ld 0x0050, dp
    mov a, ram
    jrqm .+0
    mov dr, tr
    mov drq, none           ; width
    ld 0x0041, dp
    mov ram, a
    sub tr, a
    mov a, k                ; vy - y
    ld 0x0002, dp
    mov ram, l
    call q115z
    ld 0x0050, dp
    add ram, a
    mov a, ram              ; depth
    ld 0x0003, dp
    mov ram, l
    call q115z
    mov a, tr
    ld 0x0051, dp
    mov ram, a
    sub tr, a
    mov a, ram              ; to the right
    jrqm .+0
    ld 0x0052, dp
    mov dr, ram
    ld 0x0050, dp
    mov ram, a
    or a, a
    jsa0 sp_no
    ld 0x1FFF, tr           ; 32 tiles is far enough
    sub tr, a
    jsa0 sp_z
    mov tr, ram
sp_z:
    mov ram, a
    mov a, tr
    shr1 a
    add tr, a
    mov a, trb
    ld 0x0051, dp
    mov ram, a
    call abs_a
    ld 0x0053, dp
    mov a, ram
    sub trb, a
    jnca sp_no              ; more than 1.5 times as far sideways as ahead
    ld 0x0050, dp
    mov ram, a
    call sp_size
    mov a, k                ; half height at its place, times distance sideways
    ld 0x0053, dp
    mov ram, l
    ld 0x0000, a
    or m, a                 ; columns off centre
    ld 0x0000, b
    or n, b
    mov a, trb
    ld 0x0051, dp
    mov ram, a
    or a, a
    mov trb, a
    jnsa0 sp_px
    ld 0x0000, trb
    ld 0xFF00, tr
    and tr, b
    not a
    jnzb sp_px
    inc a
sp_px:
    ld 0x0007, dp
    add ram, a
    ld 0x0053, dp
    mov a, ram              ; centre column
    ld 0x0000, dp
    mov ram, tr
    ld 0x0050, dp
    mov ram, a
    sub tr, a
    call sp_size
    ld 0x0000, trb
    ld 0x0054, dp
    mov a, ram
    mov a, l
    ld 0x0052, dp
    mov ram, k
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    shl1 b
    shl1 a
    shl1 b
    shl1 a
    jza sp_no
    mov a, tr               ; columns wide
    shr1 a
    mov a, trb
    ld 0x0053, dp
    mov ram, a
    sub trb, a
    ld 0x0055, dp
    mov a, ram | dpinc
    add tr, a
    dec a
    mov a, ram
    jsa0 sp_no
    ld 0x0055, dp
    mov ram, a
    or a, a
    jsa0 sp_in
    ld 0x0001, dp
    sub ram, a
    jnsa0 sp_no
sp_in:
    ld 0x0054, dp
    mov ram, drq
    ld 0x0052, dp
    mov ram, a
    xchg a
    mov a, b
    ld 0x0000, a
    call div
    ld 0x0055, dp
    jrqm .+0
    mov ram, drq | dpinc
    jrqm .+0
    mov ram, drq
    jrqm .+0
    call write_word
    jmp main
sp_no:
    ld 0x0000, a
    jmp reply

; Half height at distance A, 0x7FFF at most.
sp_size:
    or a, a
    jsa0 ss_near
    mov a, tr
    ld 0x0008, dp
    mov ram, a | dpinc
    mov ram, b
    call div
    or a, a
    jnsa0 ss_ret
ss_near:
    ld 0x7FFF, a
ss_ret:
    ret

; ---- an upright picture of any size at a map point --------------------------
; In: x, y, width, height, base (its foot above the eye), texels across.
; Out: depth (0 = not in view, and nothing follows), first and last column in
; the view, texture position at the first, texels per column, top and foot in
; rows above the horizon.
;
; D is the depth, R the distance to the right, W half the width, all Q8.24. D,
; R - W, R + W, and W are shifted left n places, as far as the largest allows,
; and the high words are used: d, l, r, w. The shift cancels in every quotient.
;     edge = centre + focal * l / d        X = (first - centre) * d / focal
;     position = texels * (X - l) / 2w     step = texels * d / (focal * 2w)
;     rows = z * height * 2^n / d
; $48 arguments, $54 D, $56 R, $58 d l r w, $5E first, $5F last, $60 W,
; $62 R - W, $64 R + W, $66 2^(n-1), $67 2^n, $68 last - first, $69 n - 1,
; $6A position, $6B step

cmd_board:
    ld 0x0048, dp
    .rept 6
    call read_dp
    .endr
    ld 0x0048, dp
    mov ram, a
    ld 0x0040, dp
    sub ram, a
    mov a, k                ; x - vx
    ld 0x0006, dp
    mov ram, l
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x0054, dp
    mov a, ram | dpinc
    mov b, ram
    ld 0x0005, dp
    mov ram, l
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x0056, dp
    mov a, ram | dpinc
    mov b, ram
    ld 0x0041, dp
    mov ram, a
    ld 0x0049, dp
    sub ram, a
    mov a, k                ; vy - y
    ld 0x0055, dp
    mov ram, b | dpdec
    mov ram, a
    add n, b
    adc m, a
    mov a, ram | dpinc
    mov b, ram
    ld 0x0010, tr           ; closer than a 16th of a tile, or behind
    sub tr, a
    jsa0 bb_no
    ld 0x0006, dp
    mov ram, l
    ld 0x0057, dp
    mov ram, b | dpdec
    mov ram, a
    sub n, b
    sbb m, a
    mov a, ram | dpinc
    mov b, ram
    ld 0x004A, dp           ; W
    mov ram, a
    ld 0x0000, b
    shr1 a
    jnca bb_even
    ld 0x8000, b
bb_even:
    ld 0x0060, dp
    mov a, ram | dpinc
    mov b, ram
    mov a, trb
    mov b, tr
    ld 0x0057, dp
    mov ram, b | dpdec
    mov ram, a
    sub tr, b
    sbb trb, a
    ld 0x0062, dp
    mov a, ram | dpinc
    mov b, ram
    ld 0x0057, dp
    mov ram, b | dpdec
    mov ram, a
    add tr, b
    adc trb, a
    ld 0x0064, dp
    mov a, ram | dpinc
    mov b, ram
    or a, a                 ; the bits in use, all three together
    jnsa0 bb_m1
    not a
bb_m1:
    mov a, tr
    ld 0x0062, dp
    mov ram, a
    or a, a
    jnsa0 bb_m2
    not a
bb_m2:
    or tr, a
    ld 0x0054, dp
    or ram, a
    ld 0x4000, tr           ; 64 tiles is too far
    sub tr, a
    jnsa0 bb_no
    add tr, a
    ld 0x2000, tr
    ld 0x0001, b
    or b, b
    ld 0x0060, dp
bb_shift:
    sub tr, a
    jnsa0 bb_shifted
    add tr, a
    shl1 a | dpinc
    shl1 b
    jmp bb_shift
bb_shifted:
    mov dp, tr
    ld 0x0069, dp
    mov tr, ram
    ld 0x0066, dp
    mov b, ram | dpinc
    or a, a
    shl1 b
    mov b, ram
    ld 0x0054, dp
    call bb_norm
    ld 0x0058, dp
    mov a, ram
    ld 0x0062, dp
    call bb_norm
    ld 0x0059, dp
    mov a, ram
    ld 0x0064, dp
    call bb_norm
    ld 0x005A, dp
    mov a, ram
    ld 0x0060, dp
    call bb_norm
    ld 0x005B, dp
    mov a, ram

    ld 0x0059, dp
    mov ram, a
    call bb_edge
    ld 0x005E, dp
    mov a, ram
    ld 0x005A, dp
    mov ram, a
    call bb_edge
    ld 0x0001, dp
    mov ram, tr
    sub tr, a
    jnca bb_wide            ; past the last column
    add tr, a
    mov a, tr
bb_wide:
    mov tr, a
    dec a
    ld 0x005F, dp
    mov a, ram | dpdec
    sub ram, a
    jsa0 bb_no
    ld 0x0068, dp
    mov a, ram
    ld 0x0054, dp
    mov ram, drq            ; the depth can be read while the rest is worked out

    ld 0x005E, dp           ; X
    mov ram, a
    xchg a
    ld 0x0044, dp
    sub ram, a
    mov a, trb
    call abs_a
    mov a, k
    ld 0x0058, dp
    mov ram, l
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x0043, dp
    mov ram, tr
    call div
    shr1 a
    ld 0x7FFF, tr
    and tr, a
    mov a, tr
    mov trb, a
    or a, a
    mov tr, a
    jnsa0 bb_x
    ld 0x0000, a
    sub tr, a
bb_x:
    ld 0x8000, tr           ; X - l runs from 0 to 65534: compare without signs
    add tr, a
    mov a, trb
    ld 0x0059, dp
    mov ram, a
    add tr, a
    mov a, tr
    mov trb, a
    sub tr, a
    jnca bb_a
    ld 0x0000, a
bb_a:
    mov a, trb
    ld 0x005B, dp
    mov ram, a
    ld 0x4000, tr
    sub tr, a
    jnca bb_big
    mov ram, a              ; small: take 2w as it is
    shl1 a
    mov a, tr
    mov trb, a
    jmp bb_pos
bb_big:
    mov ram, tr             ; large: halve both
    mov trb, a
    shr1 a
    ld 0x7FFF, b
    mov b, l
    and l, a
bb_pos:
    mov a, l
    ld 0x004D, dp
    mov ram, a
    xchg a
    ld 0x7FFF, trb
    shr1 a
    and trb, a
    mov a, k                ; texels * 128
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    call div
    ld 0x006A, dp
    mov a, ram

    ld 0x0058, dp           ; step
    mov ram, k
    ld 0x0800, l
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x0043, dp
    mov ram, tr
    call div
    mov a, l
    ld 0x004D, dp
    mov ram, a
    ld 0x0000, b
    or b, b
    shl1 a
    shl1 a
    mov a, k
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x005B, dp
    mov ram, tr
    call div
    ld 0x006B, dp
    mov a, ram

    ld 0x7FFF, tr           ; step * (last - first), so that the last one stays inside
    shr1 a
    and tr, a
    mov a, k
    ld 0x0068, dp
    mov ram, l
    mov ram, tr
    ld 0x006B, dp
    mov ram, a
    shr1 a
    ld 0x0000, a
    ld 0x0000, b
    jnca bb_low
    mov tr, b
bb_low:
    add n, b
    adc m, a
    mov b, trb
    ld 0x004D, dp
    jnza bb_tight
    mov ram, a
    xchg a
    dec a                   ; the last position there is
    sub trb, a
    jca bb_tight
    mov a, tr
    ld 0x006A, dp
    sub ram, a
    jnca bb_out
    mov tr, ram
    jmp bb_out
bb_tight:
    mov ram, b
    xchg b
    dec b
    ld 0x0000, a
    ld 0x0068, dp
    mov ram, tr
    call div
    ld 0x006B, dp
    mov a, ram | dpdec
    ld 0x0000, a
    mov a, ram
bb_out:
    ld 0x005E, dp
    jrqm .+0
    mov ram, drq | dpinc
    jrqm .+0
    mov ram, drq
    ld 0x006A, dp
    jrqm .+0
    mov ram, drq | dpinc
    jrqm .+0
    mov ram, drq
    ld 0x004B, dp
    mov ram, a | dpinc
    add ram, a
    call bb_row
    jrqm .+0
    mov a, drq
    ld 0x004C, dp
    mov ram, a
    call bb_row
    jrqm .+0
    jmp reply
bb_no:
    ld 0x0000, a
    jmp reply

; The 32-bit word at DP shifted left n places, high word in A.
bb_norm:
    mov ram, k | dpinc
    mov ram, a
    ld 0x7FFF, tr
    shr1 a
    and tr, a
    ld 0x0066, dp
    mov ram, l | dpinc
    ld 0x0000, b
    or n, b
    mov a, k
    mov ram, l
    mov b, a
    or m, a | ret

; The first column at or right of the distance A (l or r), 0 at least.
bb_edge:
    mov a, trb
    call abs_a
    mov a, k
    ld 0x0043, dp
    mov ram, l
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x0058, dp
    mov ram, tr
    call div
    ld 0x7FFF, tr
    shr1 a
    and tr, a
    mov a, tr
    mov trb, a
    or a, a
    ld 0x0044, dp
    mov ram, a
    jsa0 be_left
    add tr, a
    jmp be_col
be_left:
    sub tr, a
    jca be_zero
be_col:
    or a, a
    jza be_zero
    dec a
    xchg a
    ld 0x00FF, tr
    and tr, a
    inc a | ret
be_zero:
    ld 0x0000, a
    ret

; Rows above the horizon for a height A over the eye, 0x7FFF at most either way.
bb_row:
    mov a, trb
    call abs_a
    mov a, k
    ld 0x0045, dp
    mov ram, l
    ld 0x0069, dp
    mov ram, dp
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
br_loop:
    jdpl0 br_div
    shl1 b
    shl1 a | dpdec
    jsa0 br_far
    jmp br_loop
br_div:
    ld 0x0058, dp
    mov ram, tr
    call div
    or a, a
    jnsa0 br_sign
br_far:
    ld 0x7FFF, a
br_sign:
    mov a, tr
    mov trb, a
    or a, a
    mov tr, a
    jnsa0 br_ret
    ld 0x0000, a
    sub tr, a
br_ret:
    ret

; Negate the 32-bit word at DP, high half first.
neg32:
    mov ram, k | dpinc
    ld 0x0000, a
    ld 0x0000, b
    sub ram, b
    mov b, ram | dpdec
    sbb ram, a
    mov a, ram | ret

; ---- polygons ------------------------------------------------------------

; x scale, x offset, width, y scale, y offset, height. Scales are Q2.14.
cmd_screen:
    ld 0x0080, dp
    .rept 6
    call read_dp
    .endr
    ld 0x0012, a
    jmp reply

; x, y, zoom, then the shape as bytes, two to a word: box width, box height, n,
; first left and right x, then n times y, left x, right x.
; Answers the first row, then right << 8 | left for each row down, 0x00FF for a
; row with nothing in it, and 0x00FE after the last. 0xFFFF alone: not in view.
; Each row is worked out while the host draws the one before.
;
; An edge is six words: count - H, remainder, H, whole step + 1, whole step, x.
; Left edge at 20, right edge at 30, where each is going at 26 and 36.
; 28 y, 29 next y, 2A last row, 2B lines left, 2C points left, 2D byte pointer,
; 2E left, 2F top, 38 zoom.
cmd_poly:
    ld 0x002E, dp
    call read_dp
    call read_dp
    call read_word
    xor b, b
    .rept 5
    shl1 a
    .endr
    ld 0x0038, dp
    mov a, ram
    ld 0x0090, dp
    call read_dp
    call read_dp
    ld 0x0091, dp
    ld 0x00FF, a
    and ram, a
    ld 0x002C, dp
    mov a, ram
    mov a, tr
    add tr, a
    add tr, a
    inc a
    inc a
    shr1 a
    ld 0x0092, b
po_read:
    inc b | mov b, dp
    mov drq, none
    jrqm .+0
    dec a | mov dr, ram
    jnza po_read

    ld 0x0120, a
    ld 0x002D, dp
    mov a, ram
    call po_byte
    ld 0x002E, dp
    call po_box
    jsa0 cmd_unknown
    mov ram, a
    ld 0x0082, dp
    sub ram, a
    jnsa0 cmd_unknown
    call po_byte
    ld 0x002F, dp
    call po_box
    jsa0 cmd_unknown
    mov ram, a
    ld 0x0028, dp
    mov a, ram
    ld 0x0085, dp
    sub ram, a
    jnsa0 cmd_unknown
    call po_byte            ; n again
    call po_x
    ld 0x0025, dp
    mov a, ram
    call po_x
    ld 0x0035, dp
    mov a, ram
    ld 0xFFFF, tr
    ld 0x002A, dp
    mov tr, ram
    ld 0x002F, dp
    mov ram, a
    or a, a
    jnsa0 po_first
    ld 0x0000, a
po_first:
    ld 0x0083, dp
    call po_map
    mov a, drq

po_seg:
    call po_byte
    ld 0x002F, dp
    add ram, a
    ld 0x002C, dp
    mov ram, b
    dec b
    mov b, ram
    jnzb po_s1
    dec a                   ; the last line is left out
po_s1:
    mov a, tr
    ld 0x0028, dp
    sub ram, a
    jnsa0 po_s2
    mov ram, tr
    ld 0x0000, a
po_s2:
    ld 0x0029, dp
    mov tr, ram
    ld 0x0022, dp
    mov a, ram
    ld 0x0032, dp
    mov a, ram
    ld 0x002B, dp
    mov a, ram
    call po_x
    ld 0x0026, dp
    mov a, ram
    call po_x
    ld 0x0036, dp
    mov a, ram
    ld 0x0029, dp
    ld 0x0000, a
    or ram, a
    jsa0 po_segend
    ld 0x0022, dp
    mov ram, a
    dec a
    jza po_line
    jsa0 po_line
    ld 0x0025, dp
    call po_edge
    ld 0x0035, dp
    call po_edge
po_line:
    ld 0x0028, dp
    ld 0x0000, a
    or ram, a
    jsa0 po_step            ; above the screen
    ld 0x0083, dp
    call po_map
    ld 0x002A, dp
    mov a, tr
    sub ram, a
    jza po_step             ; this row is done already
    mov tr, ram
    ld 0x0025, dp
    mov ram, a
    mov a, tr
    ld 0x0035, dp
    sub ram, a | mov ram, b
    jsa0 po_l1
    mov b, trb              ; TRB the left end, B the right one
    mov tr, b
    jmp po_l2
po_l1:
    mov tr, trb
po_l2:
    mov b, a
    or a, a
    jsa0 po_empty
    ld 0x0082, dp
    sub ram, a
    jsa0 po_l3
    mov ram, b
    dec b
po_l3:
    mov trb, a
    sub ram, a
    jnsa0 po_empty
    mov trb, a
    or a, a
    jnsa0 po_l4
    ld 0x0000, a
po_l4:
    ld 0x0080, dp
    call po_map
    mov a, trb
    mov b, a
    call po_map
    xchg a
    or trb, a
po_out:
    jrqm .+0
    mov a, drq
po_step:
    ld 0x0028, dp
    mov ram, a
    inc a
    mov a, ram
    ld 0x0085, dp
    sub ram, a
    jza po_done
    ld 0x002B, dp
    mov ram, a
    dec a
    mov a, ram
    jza po_segend
    jsa0 po_segend
    ld 0x0020, dp
    call po_next
    ld 0x0030, dp
    call po_next
    jmp po_line
po_empty:
    ld 0x00FF, a
    jmp po_out

po_segend:
    ld 0x0026, dp
    mov ram, tr | dpdec
    mov tr, ram
    ld 0x0036, dp
    mov ram, tr | dpdec
    mov tr, ram
    ld 0x0029, dp
    mov ram, tr | dpdec
    mov tr, ram
    ld 0x002C, dp
    ld 0x0000, a
    or ram, a
    jnza po_seg
po_done:
    ld 0x00FE, a
    jrqm .+0
    jmp reply

; The next byte of the shape times the zoom, in A.
po_byte:
    ld 0x002D, dp
    mov ram, a
    mov a, tr
    inc a
    mov a, ram
    mov tr, a
    shr1 a
    mov a, dp
    mov ram, a
    jnca po_b1
    xchg a
po_b1:
    ld 0x00FF, tr
    and tr, a
    xor b, b
    .rept 4
    shl1 a
    .endr
    mov a, k
    ld 0x0038, dp
    mov ram, l
    ld 0x03FF, tr
    mov tr, a
    and m, a | ret

; The box edge for a size A and the centre at DP. The flags are for the far edge.
po_box:
    mov a, tr
    shr1 a
    mov a, b
    mov ram, a
    sub b, a
    mov a, ram
    add tr, a | ret

; The same as an x on the source screen.
po_x:
    call po_byte
    ld 0x002E, dp
    add ram, a | ret

; A times the Q2.14 scale at DP plus the offset after it, both ways on the screen.
po_map:
    or b, b
    shl1 a
    mov a, k
    mov ram, l | dpinc
    ld 0x0000, a
    or m, a
    add ram, a | dpdec | ret

; Step the edge at DP by one line: x = start + floor(line * dx / H).
po_next:
    mov ram, a | dpinc
    add ram, a | dpinc
    jnca po_n1
    sub ram, a | dpinc
    mov ram, b | dpinc
    mov none, none | dpinc
    jmp po_n2
po_n1:
    mov none, none | dpinc
    mov none, none | dpinc
    mov ram, b | dpinc
po_n2:
    add ram, b
    mov b, ram | dpclr
    mov a, ram | ret

; Set up the edge whose x is at DP, H lines long.
po_edge:
    mov ram, b | dpinc
    mov ram, a | dpclr
    sub b, a | dpinc
    ld 0x0001, b
    jnsa0 pe_1
    not a
    inc a
    ld 0xFFFF, b
pe_1:
    mov b, trb | dpinc
    mov a, tr
    sub ram, a
    jca pe_small
    mov tr, b
    mov tr, l
    mov ram, tr
    ld 0x0000, a
    call div
    mov a, k
    mov l, tr
    mov ram, l
    ld 0x0000, a
    or n, a
    shr1 a
    mov a, b
    mov tr, a
    sub b, a
    jmp pe_2
pe_small:
    ld 0x0000, k
    mov tr, a
pe_2:
    mov a, tr | dpdec
    mov tr, ram | dpinc
    mov ram, b | dpinc
    mov trb, a
    or a, a
    mov k, a
    jnsa0 pe_3
    not a
    inc a
pe_3:
    mov a, tr
    add trb, a
    mov a, ram | dpinc
    mov tr, ram | dpclr
    not b
    inc b
    mov b, ram | ret

.data
sine:
    .sine 257
atan:
    .atan 256
    .dw 0x2000
