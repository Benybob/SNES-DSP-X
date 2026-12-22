; Turn 2D points.

.command ROTATE cmd_rotate in=* out=* scratch=20-23,29 : turn up to 16 x, y pairs by one angle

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
