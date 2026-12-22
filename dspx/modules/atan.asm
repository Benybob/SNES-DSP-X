; Angles from x and y.

.command ATAN2 cmd_atan in=2 out=1 scratch=22-23 : the angle of the arrow x, y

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

.data
atan:
    .atan 256
    .dw 0x2000
