; Where the eye is on a map, for ANGLES, WALL, SPRITE and BILLBOARD.

.state view 00-09,40-47
.command SET_VIEW cmd_view in=10 out=1 state=view : the eye, its angle, and the screen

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
