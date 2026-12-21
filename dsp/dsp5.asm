; DSP-5 firmware for the NEC uPD77C25 on the Super EverDrive X6.
; 2048 instructions, 1024 data words, 256 words of RAM. The host port is
; 16-bit, low byte first. trb stays 0 so "or trb, a" refreshes flags
; without changing the accumulator.
;
; RAM
;   00 command
;   01 general / x sign / sqrt mid
;   02..03 mul inputs, sincos outputs
;   04..0F division and square scratch
;   10..18 matrix, row-major Q8.8
;   19..1E camera x, y, z, angle, scale, pitch
;   20..21 saved sin, cos
;   22..3F routine scratch

.prog

reset:
    call init_state

main:
    call read_word
    ld 0x00FF, tr
    and tr, a
    ld 0x0000, dp
    mov a, ram
    ld 0x0000, tr
    sub tr, a
    jza cmd_ident
    ld 0x0000, dp
    mov ram, a
    ld 0x0001, tr
    sub tr, a
    jza cmd_matrix
    ld 0x0000, dp
    mov ram, a
    ld 0x0002, tr
    sub tr, a
    jza cmd_camera
    ld 0x0000, dp
    mov ram, a
    ld 0x0003, tr
    sub tr, a
    jza cmd_sincos
    ld 0x0000, dp
    mov ram, a
    ld 0x0004, tr
    sub tr, a
    jza cmd_atan
    ld 0x0000, dp
    mov ram, a
    ld 0x0005, tr
    sub tr, a
    jza cmd_dist
    ld 0x0000, dp
    mov ram, a
    ld 0x0006, tr
    sub tr, a
    jza cmd_recip
    ld 0x0000, dp
    mov ram, a
    ld 0x0007, tr
    sub tr, a
    jza cmd_rotate
    ld 0x0000, dp
    mov ram, a
    ld 0x0008, tr
    sub tr, a
    jza cmd_project
    ld 0x0000, dp
    mov ram, a
    ld 0x0009, tr
    sub tr, a
    jza cmd_mode7
    ld 0x0000, dp
    mov ram, a
    ld 0x000A, tr
    sub tr, a
    jza cmd_dot
    ld 0x0000, dp
    mov ram, a
    ld 0x000B, tr
    sub tr, a
    jza cmd_reset
    ld 0xFFFF, a
    call write_word
    jmp main

; ---- host port -----------------------------------------------------------

read_word:
    mov drq, none
rw_spin:
    jrqm rw_spin
    mov dr, a
    ret

write_word:
    mov a, drq
ww_spin:
    jrqm ww_spin
    ret

; DP selects the word. Preserved.
read_dp:
    call read_word
    mov a, ram
    ret

write_dp:
    mov ram, a
    call write_word
    ret

; A = abs(A). 0x8000 becomes 0x7FFF.
abs_a:
    or trb, a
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
    ld 0x0000, trb
    ld 0x0000, b
    ld 0x0010, dp
    ld 0x0100, a
    mov a, ram
    ld 0x0011, dp
    ld 0x0000, a
    mov a, ram
    ld 0x0012, dp
    ld 0x0000, a
    mov a, ram
    ld 0x0013, dp
    ld 0x0000, a
    mov a, ram
    ld 0x0014, dp
    ld 0x0100, a
    mov a, ram
    ld 0x0015, dp
    ld 0x0000, a
    mov a, ram
    ld 0x0016, dp
    ld 0x0000, a
    mov a, ram
    ld 0x0017, dp
    ld 0x0000, a
    mov a, ram
    ld 0x0018, dp
    ld 0x0100, a
    mov a, ram
    ld 0x0019, dp
    ld 0x0000, a
    mov a, ram
    ld 0x001A, dp
    ld 0x0000, a
    mov a, ram
    ld 0x001B, dp
    ld 0x0000, a
    mov a, ram
    ld 0x001C, dp
    ld 0x0000, a
    mov a, ram
    ld 0x001D, dp
    ld 0x0100, a
    mov a, ram
    ld 0x001E, dp
    ld 0x0000, a
    mov a, ram
    ret

cmd_reset:
    call init_state
    ld 0x000B, a
    call write_word
    jmp main

cmd_ident:
    ld 0x00D5, a
    call write_word
    ld 0x0100, a
    call write_word
    jmp main

cmd_matrix:
    ld 0x0010, dp
    call read_dp
    ld 0x0011, dp
    call read_dp
    ld 0x0012, dp
    call read_dp
    ld 0x0013, dp
    call read_dp
    ld 0x0014, dp
    call read_dp
    ld 0x0015, dp
    call read_dp
    ld 0x0016, dp
    call read_dp
    ld 0x0017, dp
    call read_dp
    ld 0x0018, dp
    call read_dp
    ld 0x0001, a
    call write_word
    jmp main

cmd_camera:
    ld 0x0019, dp
    call read_dp
    ld 0x001A, dp
    call read_dp
    ld 0x001B, dp
    call read_dp
    ld 0x001C, dp
    call read_dp
    ld 0x001D, dp
    call read_dp
    ld 0x001E, dp
    call read_dp
    ld 0x0002, a
    call write_word
    jmp main

; ---- multiply ------------------------------------------------------------
; $02 and $03 are the factors. Q8.8 * Q1.15, rounded, comes back in A.
; $20/$21/$22 and above are left alone. B is left alone.

mul_q115:
    ld 0x0002, dp
    mov ram, a
    mov a, k
    ld 0x0003, dp
    mov ram, a
    mov a, l
    ld 0x0000, a
    or m, a
    ld 0x000D, dp
    mov a, ram
    ld 0x0000, a
    or n, a
    or trb, a
    jnsa0 mq_no
    ld 0x000D, dp
    mov ram, a
    inc a
    ret
mq_no:
    ld 0x000D, dp
    mov ram, a
    ret

; Q8.8 * Q8.8 -> Q8.8 in A. Factors in $02 and $03.
mul_q88:
    ld 0x0002, dp
    mov ram, a
    mov a, k
    ld 0x0003, dp
    mov ram, a
    mov a, l
    ld 0x0000, a
    or m, a
    ld 0x000D, dp
    mov a, ram
    ld 0x0000, a
    or n, a
    ld 0x000E, dp
    mov a, ram
    ld 0x7FFF, tr
    and tr, a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    ld 0x000B, dp
    mov a, ram
    ld 0x000E, dp
    mov ram, a
    or trb, a
    jnsa0 mq88_lo
    ld 0x000B, dp
    mov ram, a
    ld 0x0040, tr
    or tr, a
    ld 0x000B, dp
    mov a, ram
mq88_lo:
    or trb, b
    ld 0x000D, dp
    mov ram, a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    ld 0x000B, dp
    mov ram, tr
    or tr, a
    ret

; Integer square of $01. Hi in $0C, lo in $0F. mid is 0..32767.
square_mid:
    ld 0x0001, dp
    mov ram, a
    mov a, k
    mov a, l
    ld 0x0000, a
    or m, a
    ld 0x000D, dp
    mov a, ram
    ld 0x0000, a
    or n, a
    ld 0x000E, dp
    mov a, ram
    ld 0x7FFF, tr
    and tr, a
    shr1 a
    ld 0x000F, dp
    mov a, ram
    ld 0x000E, dp
    mov ram, a
    or trb, a
    jnsa0 sq_nlo
    ld 0x000F, dp
    mov ram, a
    ld 0x4000, tr
    or tr, a
    ld 0x000F, dp
    mov a, ram
sq_nlo:
    ld 0x000D, dp
    mov ram, a
    ld 0x0001, tr
    and tr, a
    or trb, b
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    ld 0x000F, dp
    mov ram, tr
    or tr, a
    ld 0x000F, dp
    mov a, ram
    ld 0x000D, dp
    mov ram, a
    shr1 a
    ld 0x000C, dp
    mov a, ram
    ret

; ---- division ------------------------------------------------------------
; Unsigned ($07:$08) / $06. Quotient in A.
; $0A = 1 and A = 0xFFFF when the quotient does not fit in 16 bits.

udiv:
    ld 0x0006, dp
    mov ram, a
    or trb, a
    jza udiv_sat
    ld 0x0007, dp
    mov ram, a
    ld 0x0006, dp
    mov ram, tr
    sub tr, a
    jnca udiv_sat
    ld 0x0000, a
    ld 0x000A, dp
    mov a, ram
    ld 0x0000, a
    ld 0x0004, dp
    mov a, ram
    ld 0x0007, dp
    mov ram, a
    ld 0x0005, dp
    mov a, ram
    ld 0x0010, a
    ld 0x0009, dp
    mov a, ram
udiv_loop:
    ld 0x0008, dp
    mov ram, a
    or trb, a
    jnsa0 udiv_b0
    ld 0x0001, a
    jmp udiv_bit
udiv_b0:
    ld 0x0000, a
udiv_bit:
    ld 0x000F, dp
    mov a, ram
    or trb, b
    ld 0x0008, dp
    mov ram, a
    shl1 a
    mov a, ram
    ld 0x0005, dp
    mov ram, a
    or trb, a
    jnsa0 udiv_t0
    ld 0x0001, a
    jmp udiv_top
udiv_t0:
    ld 0x0000, a
udiv_top:
    ld 0x000C, dp
    mov a, ram
    or trb, b
    ld 0x0005, dp
    mov ram, a
    shl1 a
    ld 0x000F, dp
    mov ram, tr
    or tr, a
    ld 0x0005, dp
    mov a, ram
    ld 0x000C, dp
    mov ram, a
    or trb, a
    jnza udiv_sub
    ld 0x0005, dp
    mov ram, a
    ld 0x0006, dp
    mov ram, tr
    sub tr, a
    jca udiv_nosub
udiv_sub:
    ld 0x0005, dp
    mov ram, a
    ld 0x0006, dp
    mov ram, tr
    sub tr, a
    ld 0x0005, dp
    mov a, ram
    or trb, b
    ld 0x0004, dp
    mov ram, a
    shl1 a
    ld 0x0001, tr
    or tr, a
    mov a, ram
    jmp udiv_next
udiv_nosub:
    or trb, b
    ld 0x0004, dp
    mov ram, a
    shl1 a
    mov a, ram
udiv_next:
    ld 0x0009, dp
    mov ram, a
    dec a
    mov a, ram
    jnza udiv_loop
    ld 0x0004, dp
    mov ram, a
    ret
udiv_sat:
    ld 0x0001, a
    ld 0x000A, dp
    mov a, ram
    ld 0xFFFF, a
    ret

; ---- sine / cosine -------------------------------------------------------
; Angle in $01. Sin in $02, cos in $03. Full circle is 65536.

sincos:
    ld 0x0001, dp
    mov ram, a
    ld 0x3FFF, tr
    and tr, a
    jza sincos_axis
    ld 0x0001, dp
    mov ram, a
    ld 0x3FFF, tr
    and tr, a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    ld 0x000F, dp
    mov a, ram
    ld 0x0001, dp
    mov ram, a
    ld 0x4000, tr
    sub tr, a
    jca sc_q0
    ld 0x0001, dp
    mov ram, a
    ld 0x8000, tr
    sub tr, a
    jca sc_q1
    ld 0x0001, dp
    mov ram, a
    ld 0xC000, tr
    sub tr, a
    jca sc_q2
    jmp sc_q3

sincos_axis:
    ld 0x0001, dp
    mov ram, a
    or trb, a
    jza ax0
    ld 0x4000, tr
    sub tr, a
    jza ax90
    ld 0x0001, dp
    mov ram, a
    ld 0x8000, tr
    sub tr, a
    jza ax180
    jmp ax270
ax0:
    ld 0x0000, a
    ld 0x0002, dp
    mov a, ram
    ld 0x7FFF, a
    ld 0x0003, dp
    mov a, ram
    ret
ax90:
    ld 0x7FFF, a
    ld 0x0002, dp
    mov a, ram
    ld 0x0000, a
    ld 0x0003, dp
    mov a, ram
    ret
ax180:
    ld 0x0000, a
    ld 0x0002, dp
    mov a, ram
    ld 0x8000, a
    ld 0x0003, dp
    mov a, ram
    ret
ax270:
    ld 0x8000, a
    ld 0x0002, dp
    mov a, ram
    ld 0x0000, a
    ld 0x0003, dp
    mov a, ram
    ret

; idx in $0F. tab[idx] via RP.
tab_idx:
    ld sine, a
    ld 0x000F, dp
    mov ram, tr
    add tr, a
    mov a, rp
    mov rom, a
    ret

tab_mirror:
    ld 0x0100, a
    ld 0x000F, dp
    mov ram, tr
    sub tr, a
    ld sine, tr
    add tr, a
    mov a, rp
    mov rom, a
    ret

sc_q0:
    call tab_idx
    ld 0x0002, dp
    mov a, ram
    call tab_mirror
    ld 0x0003, dp
    mov a, ram
    ret
sc_q1:
    call tab_mirror
    ld 0x0002, dp
    mov a, ram
    call tab_idx
    mov a, tr
    ld 0x0000, a
    sub tr, a
    ld 0x0003, dp
    mov a, ram
    ret
sc_q2:
    call tab_idx
    mov a, tr
    ld 0x0000, a
    sub tr, a
    ld 0x0002, dp
    mov a, ram
    call tab_mirror
    mov a, tr
    ld 0x0000, a
    sub tr, a
    ld 0x0003, dp
    mov a, ram
    ret
sc_q3:
    call tab_mirror
    mov a, tr
    ld 0x0000, a
    sub tr, a
    ld 0x0002, dp
    mov a, ram
    call tab_idx
    ld 0x0003, dp
    mov a, ram
    ret

cmd_sincos:
    ld 0x0001, dp
    call read_dp
    call sincos
    ld 0x0002, dp
    call write_dp
    ld 0x0003, dp
    call write_dp
    jmp main

; ---- atan2(y, x) with the words ordered x then y ------------------------

cmd_atan:
    ld 0x0002, dp
    call read_dp
    ld 0x0003, dp
    call read_dp
    ld 0x0002, dp
    mov ram, a
    or trb, a
    jnsa0 at_xp
    ld 0x0001, a
    jmp at_xs
at_xp:
    ld 0x0000, a
at_xs:
    ld 0x0026, dp
    mov a, ram
    ld 0x0002, dp
    mov ram, a
    call abs_a
    ld 0x000D, dp
    mov a, ram
    ld 0x0003, dp
    mov ram, a
    or trb, a
    jnsa0 at_yp
    ld 0x0001, a
    jmp at_ys
at_yp:
    ld 0x0000, a
at_ys:
    ld 0x0027, dp
    mov a, ram
    ld 0x0003, dp
    mov ram, a
    call abs_a
    ld 0x000E, dp
    mov a, ram
    or trb, a
    jnza at_ynz
    ld 0x000D, dp
    mov ram, a
    or trb, a
    jnza at_xnz
    ld 0x0000, a
    call write_word
    jmp main
at_xnz:
at_ynz:
    ld 0x000D, dp
    mov ram, a
    ld 0x000E, dp
    mov ram, tr
    sub tr, a
    jnza at_not45
    ld 0x2000, a
    jmp at_place
at_not45:
    ld 0x000E, dp
    mov ram, a
    ld 0x000D, dp
    mov ram, tr
    sub tr, a
    jca at_y_smaller
    ; ay >= ax, and not equal, so ay > ax. ratio = ax/ay, base = 90deg - atan
    ld 0x000D, dp
    mov ram, a
    ld 0x000E, dp
    mov ram, tr
    call atan_ratio
    mov a, tr
    ld 0x4000, a
    sub tr, a
    jmp at_place
at_y_smaller:
    ld 0x000E, dp
    mov ram, a
    ld 0x000D, dp
    mov ram, tr
    call atan_ratio
at_place:
    ld 0x0028, dp
    mov a, ram
    ld 0x0026, dp
    mov ram, a
    or trb, a
    jza at_xpost
    ld 0x0027, dp
    mov ram, a
    or trb, a
    jza at_xneg_ypos
    ld 0x0028, dp
    mov ram, tr
    ld 0x8000, a
    add tr, a
    jmp at_out
at_xneg_ypos:
    ld 0x0028, dp
    mov ram, tr
    ld 0x8000, a
    sub tr, a
    jmp at_out
at_xpost:
    ld 0x0027, dp
    mov ram, a
    or trb, a
    jza at_out_base
    ld 0x0028, dp
    mov ram, tr
    ld 0x0000, a
    sub tr, a
    jmp at_out
at_out_base:
    ld 0x0028, dp
    mov ram, a
at_out:
    call write_word
    jmp main

; atan(A / tr) for 0 <= A < tr < 32768. Returns the table angle in A.
; The table takes 8 ratio bits, so this is an 8-step restoring divide. Each
; borrow goes from A's carry into B through shl1, which leaves the quotient
; inverted. B stays below 256, so its own carry, which shl1 a takes in, is 0.
atan_ratio:
    ld 0x0000, b
    or trb, b
    shl1 a
    sub tr, a
    shl1 b
    jnca ar_0
    add tr, a
ar_0:
    shl1 a
    sub tr, a
    shl1 b
    jnca ar_1
    add tr, a
ar_1:
    shl1 a
    sub tr, a
    shl1 b
    jnca ar_2
    add tr, a
ar_2:
    shl1 a
    sub tr, a
    shl1 b
    jnca ar_3
    add tr, a
ar_3:
    shl1 a
    sub tr, a
    shl1 b
    jnca ar_4
    add tr, a
ar_4:
    shl1 a
    sub tr, a
    shl1 b
    jnca ar_5
    add tr, a
ar_5:
    shl1 a
    sub tr, a
    shl1 b
    jnca ar_6
    add tr, a
ar_6:
    shl1 a
    sub tr, a
    shl1 b
    jnca ar_7
    add tr, a
ar_7:
    mov b, a
    ld 0x00FF, tr
    xor tr, a
    ld atan, tr
    add tr, a
    mov a, rp
    mov rom, a
    ret

; ---- distance ------------------------------------------------------------

cmd_dist:
    ld 0x0000, a
    ld 0x0034, dp
    mov a, ram
    ld 0x0035, dp
    mov a, ram
    ld 0x0003, a
    ld 0x0029, dp
    mov a, ram
dist_loop:
    call read_word
    call abs_a
    ld 0x0001, dp
    mov a, ram
    call square_mid
    call acc_sum
    ld 0x0029, dp
    mov ram, a
    dec a
    mov a, ram
    jnza dist_loop
    ld 0x0034, dp
    mov ram, a
    ld 0x0007, dp
    mov a, ram
    ld 0x0035, dp
    mov ram, a
    ld 0x0008, dp
    mov a, ram
    call isqrt
    call write_word
    jmp main

; Add square ($0C:$0F) into sum ($34:$35).
acc_sum:
    ld 0x0035, dp
    mov ram, a
    ld 0x000F, dp
    mov ram, tr
    add tr, a
    ld 0x0035, dp
    mov a, ram
    jca acc_c
    ld 0x0000, a
    jmp acc_hi
acc_c:
    ld 0x0001, a
acc_hi:
    ld 0x000B, dp
    mov a, ram
    ld 0x0034, dp
    mov ram, a
    ld 0x000B, dp
    mov ram, tr
    add tr, a
    ld 0x000C, dp
    mov ram, tr
    add tr, a
    ld 0x0034, dp
    mov a, ram
    ret

isqrt:
    ld 0x0007, dp
    mov ram, a
    ld 0x3FFF, tr
    sub tr, a
    jca is_go
    or trb, a
    jnza is_sat
    ld 0x0008, dp
    mov ram, a
    ld 0x0001, tr
    sub tr, a
    jca is_go
    jza is_go
is_sat:
    ld 0x7FFF, a
    ret
is_go:
    ld 0x0000, a
    ld 0x0009, dp
    mov a, ram
    ld 0x0005, dp
    mov a, ram
    ld 0x7FFF, a
    ld 0x000B, dp
    mov a, ram
    ld 0x0010, a
    ld 0x0006, dp
    mov a, ram
is_loop:
    ld 0x0009, dp
    mov ram, a
    ld 0x000B, dp
    mov ram, tr
    sub tr, a
    jca is_body
    jza is_body
    jmp is_done
is_body:
    ld 0x0009, dp
    mov ram, a
    shr1 a
    ld 0x000C, dp
    mov a, ram
    ld 0x000B, dp
    mov ram, a
    shr1 a
    ld 0x000C, dp
    mov ram, tr
    add tr, a
    ld 0x0001, dp
    mov a, ram
    ld 0x0009, dp
    mov ram, a
    ld 0x0001, tr
    and tr, a
    mov a, tr
    ld 0x000B, dp
    mov ram, a
    and tr, a
    ld 0x0001, dp
    mov ram, tr
    add tr, a
    ld 0x0001, dp
    mov a, ram
    call square_mid
    ld 0x000C, dp
    mov ram, a
    ld 0x0007, dp
    mov ram, tr
    sub tr, a
    jca is_fit
    jnza is_big
    ld 0x000F, dp
    mov ram, a
    ld 0x0008, dp
    mov ram, tr
    sub tr, a
    jca is_fit
    jza is_fit
is_big:
    ld 0x0001, dp
    mov ram, a
    or trb, a
    jza is_done
    dec a
    ld 0x000B, dp
    mov a, ram
    jmp is_next
is_fit:
    ld 0x0001, dp
    mov ram, a
    ld 0x0005, dp
    mov a, ram
    inc a
    ld 0x0009, dp
    mov a, ram
is_next:
    ld 0x0006, dp
    mov ram, a
    dec a
    mov a, ram
    jnza is_loop
is_done:
    ld 0x0005, dp
    mov ram, a
    ret

; ---- reciprocal of a Q8.8 number -----------------------------------------

cmd_recip:
    ld 0x0001, dp
    call read_dp
    mov ram, a
    or trb, a
    jnza rc_nz
    ld 0x7FFF, a
    call write_word
    ld 0x0001, a
    call write_word
    jmp main
rc_nz:
    ld 0x0001, dp
    mov ram, a
    or trb, a
    jnsa0 rc_pos
    ld 0x0001, a
    jmp rc_sg
rc_pos:
    ld 0x0000, a
rc_sg:
    ld 0x0026, dp
    mov a, ram
    ld 0x0001, dp
    mov ram, a
    call abs_a
    ld 0x0006, dp
    mov a, ram
    ld 0x0080, a
    ld 0x0007, dp
    mov a, ram
    ld 0x0000, a
    ld 0x0008, dp
    mov a, ram
    call udiv
    ld 0x0004, dp
    mov a, ram
    ld 0x000A, dp
    mov ram, a
    or trb, a
    jnza rc_sat
    ld 0x0004, dp
    mov ram, a
    ld 0x8000, tr
    sub tr, a
    jca rc_ok
rc_sat:
    ld 0x7FFF, a
    ld 0x0004, dp
    mov a, ram
    ld 0x0002, a
    jmp rc_flag
rc_ok:
    ld 0x0000, a
rc_flag:
    ld 0x0027, dp
    mov a, ram
    ld 0x0026, dp
    mov ram, a
    or trb, a
    jza rc_out
    ld 0x0004, dp
    mov ram, tr
    ld 0x0000, a
    sub tr, a
    ld 0x0004, dp
    mov a, ram
rc_out:
    ld 0x0004, dp
    mov ram, a
    call write_word
    ld 0x0027, dp
    call write_dp
    jmp main

; ---- rotate --------------------------------------------------------------

cmd_rotate:
    call read_word
    or trb, a
    jza main
    ld 0x0029, dp
    mov a, ram
    ld 0x0001, dp
    call read_dp
    call sincos
    ld 0x0002, dp
    mov ram, a
    ld 0x0020, dp
    mov a, ram
    ld 0x0003, dp
    mov ram, a
    ld 0x0021, dp
    mov a, ram
    ld 0x0029, dp
    mov ram, a
    mov a, b
rot_loop:
    ld 0x0022, dp
    call read_dp
    ld 0x0023, dp
    call read_dp
    ld 0x0022, dp
    mov ram, a
    ld 0x0002, dp
    mov a, ram
    ld 0x0021, dp
    mov ram, a
    ld 0x0003, dp
    mov a, ram
    call mul_q115
    ld 0x0030, dp
    mov a, ram
    ld 0x0023, dp
    mov ram, a
    ld 0x0002, dp
    mov a, ram
    ld 0x0020, dp
    mov ram, a
    ld 0x0003, dp
    mov a, ram
    call mul_q115
    mov a, tr
    ld 0x0030, dp
    mov ram, a
    sub tr, a
    call write_word
    ld 0x0022, dp
    mov ram, a
    ld 0x0002, dp
    mov a, ram
    ld 0x0020, dp
    mov ram, a
    ld 0x0003, dp
    mov a, ram
    call mul_q115
    ld 0x0030, dp
    mov a, ram
    ld 0x0023, dp
    mov ram, a
    ld 0x0002, dp
    mov a, ram
    ld 0x0021, dp
    mov ram, a
    ld 0x0003, dp
    mov a, ram
    call mul_q115
    ld 0x0030, dp
    mov ram, tr
    add tr, a
    call write_word
    dec b
    jnzb rot_loop
    jmp main

; ---- project -------------------------------------------------------------

cmd_project:
    call read_word
    or trb, a
    jza main
    mov a, b
prj_loop:
    ld 0x0022, dp
    call read_dp
    ld 0x0023, dp
    call read_dp
    ld 0x0024, dp
    call read_dp
    ld 0x0010, a
    ld 0x0025, dp
    mov a, ram
    call row3
    ld 0x0030, dp
    mov a, ram
    ld 0x0013, a
    ld 0x0025, dp
    mov a, ram
    call row3
    ld 0x0031, dp
    mov a, ram
    ld 0x0016, a
    ld 0x0025, dp
    mov a, ram
    call row3
    ld 0x0032, dp
    mov a, ram
    call project_one
    ld 0x0030, dp
    mov ram, a
    call project_div
    call write_word
    ld 0x0031, dp
    mov ram, a
    call project_div
    call write_word
    dec b
    jnzb prj_loop
    jmp main

; $25 = matrix element. x,y,z in $22..$24. Sum in A.
row3:
    ld 0x0025, dp
    mov ram, a
    mov a, dp
    mov ram, a
    ld 0x0002, dp
    mov a, ram
    ld 0x0022, dp
    mov ram, a
    ld 0x0003, dp
    mov a, ram
    call mul_q88
    ld 0x0033, dp
    mov a, ram
    ld 0x0025, dp
    mov ram, a
    inc a
    mov a, dp
    mov ram, a
    ld 0x0002, dp
    mov a, ram
    ld 0x0023, dp
    mov ram, a
    ld 0x0003, dp
    mov a, ram
    call mul_q88
    ld 0x0033, dp
    mov ram, tr
    add tr, a
    ld 0x0033, dp
    mov a, ram
    ld 0x0025, dp
    mov ram, a
    ld 0x0002, tr
    add tr, a
    mov a, dp
    mov ram, a
    ld 0x0002, dp
    mov a, ram
    ld 0x0024, dp
    mov ram, a
    ld 0x0003, dp
    mov a, ram
    call mul_q88
    ld 0x0033, dp
    mov ram, tr
    add tr, a
    ret

project_one:
    ret

; Divide signed A (Q8.8) by rz in $32. Result in A, limited to
; 0x8001..0x7FFF. rz below 0x0040, negative included, divides by 0x0040.
project_div:
    ld 0x0036, dp
    mov a, ram
    or trb, a
    jnsa0 pd_pos
    ld 0x0001, a
    jmp pd_sv
pd_pos:
    ld 0x0000, a
pd_sv:
    ld 0x0026, dp
    mov a, ram
    ld 0x0036, dp
    mov ram, a
    call abs_a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    ld 0x0007, dp
    mov a, ram
    ld 0x0036, dp
    mov ram, a
    call abs_a
    ld 0x00FF, tr
    and tr, a
    or trb, b
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    ld 0x0008, dp
    mov a, ram
    ld 0x0032, dp
    mov ram, a
    or trb, a
    jsa0 pd_znear
    ld 0x0040, tr
    sub tr, a
    jnca pd_zok
pd_znear:
    ld 0x0040, a
    jmp pd_zst
pd_zok:
    ld 0x0032, dp
    mov ram, a
pd_zst:
    ld 0x0006, dp
    mov a, ram
    call udiv
    ; udiv is unsigned and returns 0xFFFF on overflow. Clamp before the sign.
    or trb, a
    jnsa0 pd_fits
    ld 0x7FFF, a
pd_fits:
    ld 0x0004, dp
    mov a, ram
    ld 0x0026, dp
    mov ram, a
    or trb, a
    jza pd_out
    ld 0x0004, dp
    mov ram, tr
    ld 0x0000, a
    sub tr, a
    ret
pd_out:
    ld 0x0004, dp
    mov ram, a
    ret

; ---- mode 7 band ---------------------------------------------------------

cmd_mode7:
    ld 0x002A, dp
    call read_dp
    call read_word
    or trb, a
    jza main
    mov a, b
    ld 0x001C, dp
    mov ram, a
    ld 0x0001, dp
    mov a, ram
    call sincos
    ld 0x0002, dp
    mov ram, a
    ld 0x0020, dp
    mov a, ram
    ld 0x0003, dp
    mov ram, a
    ld 0x0021, dp
    mov a, ram
    ld 0x0070, a
    ld 0x001E, dp
    mov ram, tr
    sub tr, a
    ld 0x002B, dp
    mov a, ram
m7_loop:
    ld 0x002A, dp
    mov ram, a
    ld 0x002B, dp
    mov ram, tr
    sub tr, a
    jsa0 m7_clamp
    jza m7_clamp
    jmp m7_rel
m7_clamp:
    ld 0x0001, a
m7_rel:
    ld 0x0006, dp
    mov a, ram
    ld 0x001D, dp
    mov ram, a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    shr1 a
    ld 0x0007, dp
    mov a, ram
    ld 0x001D, dp
    mov ram, a
    ld 0x00FF, tr
    and tr, a
    or trb, b
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    shl1 a
    ld 0x0008, dp
    mov a, ram
    call udiv
    ld 0x000A, dp
    mov ram, a
    or trb, a
    jza m7_sc
    ld 0x7FFF, a
    jmp m7_got
m7_sc:
    ld 0x0004, dp
    mov ram, a
    ld 0x8000, tr
    sub tr, a
    jca m7_keep
    ld 0x7FFF, a
    jmp m7_got
m7_keep:
    ld 0x0004, dp
    mov ram, a
m7_got:
    ld 0x0002, dp
    mov a, ram
    ld 0x0021, dp
    mov ram, a
    ld 0x0003, dp
    mov a, ram
    call mul_q115
    ld 0x0030, dp
    mov a, ram
    ld 0x0002, dp
    mov ram, a
    ld 0x0002, dp
    mov a, ram
    ld 0x0020, dp
    mov ram, a
    ld 0x0003, dp
    mov a, ram
    call mul_q115
    ld 0x0031, dp
    mov a, ram
    ld 0x0030, dp
    call write_dp
    ld 0x0031, dp
    call write_dp
    ld 0x0031, dp
    mov ram, tr
    ld 0x0000, a
    sub tr, a
    call write_word
    ld 0x0030, dp
    call write_dp
    ld 0x002A, dp
    mov ram, a
    inc a
    mov a, ram
    dec b
    jnzb m7_loop
    jmp main

; ---- dot product ---------------------------------------------------------

cmd_dot:
    ld 0x0000, a
    ld 0x0033, dp
    mov a, ram
    ld 0x0003, a
    ld 0x0029, dp
    mov a, ram
dot_loop:
    call read_word
    ld 0x0002, dp
    mov a, ram
    call read_word
    ld 0x0003, dp
    mov a, ram
    call mul_q88
    ld 0x0033, dp
    mov ram, tr
    add tr, a
    mov a, ram
    ld 0x0029, dp
    mov ram, a
    dec a
    mov a, ram
    jnza dot_loop
    ld 0x0033, dp
    call write_dp
    jmp main

.data
sine:
    .sine 257
atan:
    .atan 256
