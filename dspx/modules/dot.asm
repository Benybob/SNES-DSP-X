; Dot product.

.command DOT cmd_dot in=6 out=1 scratch=33 : a.x*b.x + a.y*b.y + a.z*b.z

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
