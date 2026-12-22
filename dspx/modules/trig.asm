; Sine, cosine, and the sine table. The table has to start at data word 0.

.command SINCOS cmd_sincos in=1 out=2 scratch=20-21 : sine and cosine of an angle

cmd_sincos:
    call read_word
    call sincos
    ld 0x0020, dp
    mov ram, a
    call write_word
    ld 0x0021, dp
    mov ram, a
    jmp reply

; Angle in A. Sine in $20, cosine in $21. Full circle is 65536.
; The sine table starts at data word 0, so an index is an address.

sincos:
    .needs sine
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

; Sine of A in A, interpolated between table words. Uses B, TR, TRB, K, L.
sinf:
    .needs sine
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

.data 0
sine:
    .sine 257
