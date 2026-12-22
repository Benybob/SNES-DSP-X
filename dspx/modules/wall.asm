; A flat wall, column by column.

.command WALL cmd_wall in=5 out=* state=view scratch=48-7F needs=SET_VIEW : texture position and half height of each column

; In: angle from the wall's normal to the view, distance to the wall's plane
; (negative mirrors the texture), texture position at the foot of the normal,
; first column, count. Out for each column: texture position, half height.
;
; With x = centre - column, S and C the sine and cosine of the angle and F the
; focal length, both numbers below are straight lines in x:
;     D = F*C - x*S          N = F*S + x*C
;     position = offset + distance * N / D       half height = D / (2 * distance) * height / F
; $60 D, $64 N, $70 and $74 their steps, all Q8.24. $68 = height scale / distance.

cmd_wall:                   ; each argument is asked for early and awaited late
    call read_word
    mov a, tr
    ld 0x0048, dp
    mov a, ram
    mov drq, none           ; distance
    ld 0x0042, dp
    mov ram, a
    sub tr, a
    mov a, b
    ld 0x3FFF, tr
    and tr, a
    jnza wl_any
    ld 0x0005, dp           ; a whole number of quarter turns from the view:
    mov ram, tr             ; its sine and cosine are already here
    ld 0x0006, dp
    mov ram, trb
    ld 0x0058, dp
    mov b, a
    shl1 a
    ld 0x0000, a
    jsa0 wl_odd
    jca wl_half
    mov tr, ram | dpinc
    mov trb, ram
    jmp wl_dist
wl_half:
    sub tr, a
    mov a, ram | dpinc
    ld 0x0000, a
    sub trb, a
    mov a, ram
    jmp wl_dist
wl_odd:
    jca wl_q3
    sub trb, a
    mov a, ram | dpinc
    mov tr, ram
    jmp wl_dist
wl_q3:
    mov trb, ram | dpinc
    sub tr, a
    mov a, ram
    jmp wl_dist
wl_any:
    ld 0x0048, dp
    mov ram, a
    call sinf
    ld 0x0058, dp
    mov a, ram
    ld 0x0048, dp
    mov ram, a
    ld 0x4000, tr
    add tr, a
    call sinf
    ld 0x0059, dp
    mov a, ram
wl_dist:
    jrqm .+0
    mov dr, a
    mov drq, none           ; offset
    ld 0x005A, dp
    mov a, ram              ; its sign is the texture's direction
    call abs_a
    ld 0x0049, dp
    mov a, ram
    mov a, tr
    ld 0x0046, dp
    mov ram, a | dpinc
    mov ram, b
    call div
    or a, a
    jnsa0 wl_g
    ld 0x7FFF, a            ; the wall touches the eye
wl_g:
    ld 0x0068, dp
    mov a, ram
    jrqm .+0
    ld 0x004A, dp
    mov dr, ram
    mov drq, none           ; first column
    jrqm .+0
    mov dr, a
    mov drq, none           ; count
    xchg a
    mov a, tr
    ld 0x0044, dp
    mov ram, a
    sub tr, a
    ld 0x005B, dp
    mov a, ram              ; x of the first column

    ld 0x0043, dp           ; D = F*C - x*S
    mov ram, k
    ld 0x0059, dp
    mov ram, l
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x005B, dp
    mov ram, k
    ld 0x0058, dp
    mov ram, l
    sub n, b
    sbb m, a
    ld 0x0060, dp
    mov a, ram | dpinc
    mov b, ram
    ld 0x0100, k            ; its step, + S
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x0070, dp
    mov a, ram | dpinc
    mov b, ram
    ld 0x0059, dp           ; N = x*C + F*S
    mov ram, l
    ld 0x0000, a            ; its step, - C
    ld 0x0000, b
    sub n, b
    sbb m, a
    ld 0x0074, dp
    mov a, ram | dpinc
    mov b, ram
    ld 0x005B, dp
    mov ram, k
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x0043, dp
    mov ram, k
    ld 0x0058, dp
    mov ram, l
    add n, b
    adc m, a
    ld 0x0064, dp
    mov a, ram | dpinc
    mov b, ram
    ld 0x005A, dp
    mov ram, a
    or a, a
    jnsa0 wl_front
    ld 0x0064, dp           ; mirrored: turn N round
    call neg32
    ld 0x0074, dp
    call neg32
wl_front:
    jrqm .+0
    mov dr, a
    ld 0x004C, dp
    mov a, ram
    or a, a
    jza main

wl_loop:
    ld 0x0060, dp
    mov ram, a
    or a, a
    jsa0 wl_low
    jnza wl_d
wl_low:
    ld 0x0001, a
wl_d:
    ld 0x006A, dp
    mov a, ram
    ld 0x0064, dp
    mov ram, a
    call abs_a
    mov a, k
    ld 0x0049, dp
    mov ram, l
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x006A, dp
    mov ram, tr
    call div                ; twice distance * |N| / D
    or a, a
    jnsa0 wl_q
    ld 0x7FFF, a
wl_q:
    shr1 a
    mov a, tr
    ld 0x0064, dp
    mov ram, a
    or a, a
    ld 0x004A, dp
    mov ram, a
    jsa0 wl_minus
    add tr, a
    jmp wl_u
wl_minus:
    sub tr, a
    jnsa0 wl_u
    ld 0x0000, a
wl_u:
    ld 0xFFF0, tr           ; whole tiles in the top six bits, then 64ths
    shl1 a
    shl1 a
    and tr, a
    ld 0x006B, dp
    mov a, ram
    ld 0x006A, dp           ; half height
    mov ram, k
    ld 0x0068, dp
    mov ram, l
    ld 0x0000, a
    or m, a
    mov a, trb
    ld 0xF000, tr
    and tr, a
    ld 0x7FFF, a
    jnza wl_h
    mov trb, a
    ld 0x0000, b
    or n, b
    .rept 3
    shl1 b
    shl1 a
    .endr
wl_h:
    ld 0x006C, dp
    mov a, ram
    ld 0x0061, dp           ; next column: D and N one step on
    mov ram, b | dpx 1
    add ram, b | dpx 1
    mov b, ram | dpdec
    mov ram, a | dpx 1
    adc ram, a | dpx 1
    mov a, ram
    ld 0x0065, dp
    mov ram, b | dpx 1
    add ram, b | dpx 1
    mov b, ram | dpdec
    mov ram, a | dpx 1
    adc ram, a | dpx 1
    mov a, ram
    jrqm .+0                ; the previous height
    ld 0x006B, dp
    mov ram, drq
    jrqm .+0
    ld 0x006C, dp
    mov ram, drq            ; the next column is worked out while this one is drawn
    ld 0x004C, dp
    mov ram, a
    dec a
    mov a, ram
    jnza wl_loop
    jrqm .+0
    jmp main
