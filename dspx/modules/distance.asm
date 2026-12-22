; Length of a 3D arrow.

.command DISTANCE cmd_dist in=3 out=1 scratch=34-36 : the length of dx, dy, dz

; Squares are summed doubled, the way the multiplier leaves them. Once the sum
; needs bit 31 the root is out of range, and it stays pinned there.

cmd_dist:
    ld 0x0034, dp
    ld 0x0000, a
    mov a, ram | dpinc
    mov a, ram
    call dist_add
    call dist_add
    call dist_add
    ld 0x0034, dp
    mov ram, a
    or a, a
    ld 0x7FFF, a
    jsa0 reply
    ld 0x0000, a
    ld 0x0036, dp
    mov a, ram
    ld 0x4000, trb
is_loop:                    ; try each bit of the root, highest first
    ld 0x0036, dp
    mov ram, a
    or trb, a
    mov a, k
    mov a, l
    mov a, tr
    ld 0x0034, dp
    mov ram, a | dpinc
    mov ram, b
    sub n, b
    sbb m, a
    jca is_big
    ld 0x0036, dp
    mov tr, ram
is_big:
    mov trb, a
    shr1 a
    mov a, trb
    jnza is_loop
    ld 0x0036, dp
    mov ram, a
    jmp reply

dist_add:
    call read_word
    call abs_a
    mov a, k
    mov a, l
    ld 0x0035, dp
    mov ram, b
    add n, b
    mov b, ram | dpdec
    mov ram, a
    adc m, a
    mov a, ram
    jnsa0 da_ok
    ld 0x8000, a
    mov a, ram
da_ok:
    ret
