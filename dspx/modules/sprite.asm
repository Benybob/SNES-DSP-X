; An upright sprite at a map point, sized as the wall columns are.

.command SPRITE cmd_sprite in=3 out=* state=view scratch=48-7F needs=SET_VIEW : size and place of a square sprite

; In: x, y, width in texels. Out: half height (0 = not in view, and nothing
; follows), first column, last column, texels per column in Q8.8.
; Every product and quotient drops its fraction, towards zero.

cmd_sprite:
    call read_word
    mov drq, none           ; y, while x is worked on
    ld 0x0040, dp
    sub ram, a
    mov a, k                ; x - vx
    ld 0x0002, dp
    mov ram, l
    call q115z
    ld 0x0051, dp
    mov a, ram
    ld 0x0003, dp
    mov ram, l
    call q115z
    ld 0x0050, dp
    mov a, ram
    jrqm .+0
    mov dr, tr
    mov drq, none           ; width
    ld 0x0041, dp
    mov ram, a
    sub tr, a
    mov a, k                ; vy - y
    ld 0x0002, dp
    mov ram, l
    call q115z
    ld 0x0050, dp
    add ram, a
    mov a, ram              ; depth
    ld 0x0003, dp
    mov ram, l
    call q115z
    mov a, tr
    ld 0x0051, dp
    mov ram, a
    sub tr, a
    mov a, ram              ; to the right
    jrqm .+0
    ld 0x0052, dp
    mov dr, ram
    ld 0x0050, dp
    mov ram, a
    or a, a
    jsa0 sp_no
    ld 0x1FFF, tr           ; 32 tiles is far enough
    sub tr, a
    jsa0 sp_z
    mov tr, ram
sp_z:
    mov ram, a
    mov a, tr
    shr1 a
    add tr, a
    mov a, trb
    ld 0x0051, dp
    mov ram, a
    call abs_a
    ld 0x0053, dp
    mov a, ram
    sub trb, a
    jnca sp_no              ; more than 1.5 times as far sideways as ahead
    ld 0x0050, dp
    mov ram, a
    call sp_size
    mov a, k                ; half height at its place, times distance sideways
    ld 0x0053, dp
    mov ram, l
    ld 0x0000, a
    or m, a                 ; columns off centre
    ld 0x0000, b
    or n, b
    mov a, trb
    ld 0x0051, dp
    mov ram, a
    or a, a
    mov trb, a
    jnsa0 sp_px
    ld 0x0000, trb
    ld 0xFF00, tr
    and tr, b
    not a
    jnzb sp_px
    inc a
sp_px:
    ld 0x0007, dp
    add ram, a
    ld 0x0053, dp
    mov a, ram              ; centre column
    ld 0x0000, dp
    mov ram, tr
    ld 0x0050, dp
    mov ram, a
    sub tr, a
    call sp_size
    ld 0x0000, trb
    ld 0x0054, dp
    mov a, ram
    mov a, l
    ld 0x0052, dp
    mov ram, k
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    shl1 b
    shl1 a
    shl1 b
    shl1 a
    jza sp_no
    mov a, tr               ; columns wide
    shr1 a
    mov a, trb
    ld 0x0053, dp
    mov ram, a
    sub trb, a
    ld 0x0055, dp
    mov a, ram | dpinc
    add tr, a
    dec a
    mov a, ram
    jsa0 sp_no
    ld 0x0055, dp
    mov ram, a
    or a, a
    jsa0 sp_in
    ld 0x0001, dp
    sub ram, a
    jnsa0 sp_no
sp_in:
    ld 0x0054, dp
    mov ram, drq
    ld 0x0052, dp
    mov ram, a
    xchg a
    mov a, b
    ld 0x0000, a
    call div
    ld 0x0055, dp
    jrqm .+0
    mov ram, drq | dpinc
    jrqm .+0
    mov ram, drq
    jrqm .+0
    call write_word
    jmp main
sp_no:
    ld 0x0000, a
    jmp reply

; Half height at distance A, 0x7FFF at most.
sp_size:
    or a, a
    jsa0 ss_near
    mov a, tr
    ld 0x0008, dp
    mov ram, a | dpinc
    mov ram, b
    call div
    or a, a
    jnsa0 ss_ret
ss_near:
    ld 0x7FFF, a
ss_ret:
    ret
