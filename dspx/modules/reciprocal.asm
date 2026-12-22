; 1 / x.

.command RECIPROCAL cmd_recip in=1 out=2 scratch=22 : 1 / x, then flags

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
