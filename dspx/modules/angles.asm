; Both ends of a line, as angles from the view.

.command ANGLES cmd_angles in=4 out=2 state=view scratch=50-5F needs=SET_VIEW : two map points, their angles from the view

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
