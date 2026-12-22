; Multiply, divide, and absolute value. Call these from your own commands.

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

; Negate the 32-bit word at DP, high half first.
neg32:
    mov ram, k | dpinc
    ld 0x0000, a
    ld 0x0000, b
    sub ram, b
    mov b, ram | dpdec
    sbb ram, a
    mov a, ram | ret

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
