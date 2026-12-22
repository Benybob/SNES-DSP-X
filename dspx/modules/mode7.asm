; Mode 7 perspective, line by line.

.command MODE7 cmd_mode7 in=2 out=* state=pose scratch=20-21,29-31 : A, B, C, D for up to 16 lines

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
