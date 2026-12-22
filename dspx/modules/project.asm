; 3D points to the screen.

.command PROJECT cmd_project in=* out=* state=pose scratch=22-24,29-33 : up to 16 x, y, z triples to screen x, y

cmd_project:
    call read_word
    or a, a
    jza main
    ld 0x0029, dp
    mov a, ram
prj_loop:
    ld 0x0022, dp
    call read_dp
    call read_dp
    call read_dp
    ld 0x0010, dp
    mov ram, k
    ld 0x0022, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    mov a, ram
    ld 0x0011, dp
    mov ram, k
    ld 0x0023, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    add ram, a
    mov a, ram
    ld 0x0012, dp
    mov ram, k
    ld 0x0024, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    add ram, a
    mov a, ram
    ld 0x0030, dp
    mov a, ram
    ld 0x0013, dp
    mov ram, k
    ld 0x0022, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    mov a, ram
    ld 0x0014, dp
    mov ram, k
    ld 0x0023, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    add ram, a
    mov a, ram
    ld 0x0015, dp
    mov ram, k
    ld 0x0024, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    add ram, a
    mov a, ram
    ld 0x0031, dp
    mov a, ram
    ld 0x0016, dp
    mov ram, k
    ld 0x0022, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    mov a, ram
    ld 0x0017, dp
    mov ram, k
    ld 0x0023, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    add ram, a
    mov a, ram
    ld 0x0018, dp
    mov ram, k
    ld 0x0024, dp
    mov ram, l
    call q88
    ld 0x0033, dp
    add ram, a
    mov a, ram
    ld 0x0032, dp
    mov a, ram
    or a, a                 ; divisor: rz, or 0x0040 if it is below that
    jsa0 pj_near
    ld 0x0040, tr
    sub tr, a
    jsa0 pj_near
    add tr, a
    jmp pj_z
pj_near:
    ld 0x0040, a
pj_z:
    ld 0x0032, dp
    mov a, ram
    ld 0x0030, dp
    call project_div
    mov a, drq              ; y is divided while x is read
    ld 0x0031, dp
    call project_div
    jrqm .+0
    call write_word
    ld 0x0029, dp
    mov ram, a
    dec a
    mov a, ram
    jnza prj_loop
    jmp main

; Divide the signed Q8.8 word at DP by $32. Result in A, 0x8001..0x7FFF.
project_div:
    mov ram, a
    mov a, trb              ; keeps the sign
    call abs_a
    xchg a
    mov a, tr
    ld 0xFF00, b
    and tr, b
    ld 0x00FF, a
    and tr, a
    ld 0x0032, dp
    mov ram, tr
    call div
    or a, a
    jnsa0 pd_fits
    ld 0x7FFF, a
pd_fits:
    mov a, tr
    mov trb, a
    or a, a
    ld 0x0000, a
    jsa0 pd_neg
    mov tr, a | ret
pd_neg:
    sub tr, a | ret
