; An upright picture of any size at a map point.

.command BILLBOARD cmd_board in=6 out=* state=view scratch=48-7F needs=SET_VIEW : size and place of any upright picture

; In: x, y, width, height, base (its foot above the eye), texels across.
; Out: depth (0 = not in view, and nothing follows), first and last column in
; the view, texture position at the first, texels per column, top and foot in
; rows above the horizon.
;
; D is the depth, R the distance to the right, W half the width, all Q8.24. D,
; R - W, R + W, and W are shifted left n places, as far as the largest allows,
; and the high words are used: d, l, r, w. The shift cancels in every quotient.
;     edge = centre + focal * l / d        X = (first - centre) * d / focal
;     position = texels * (X - l) / 2w     step = texels * d / (focal * 2w)
;     rows = z * height * 2^n / d
; $48 arguments, $54 D, $56 R, $58 d l r w, $5E first, $5F last, $60 W,
; $62 R - W, $64 R + W, $66 2^(n-1), $67 2^n, $68 last - first, $69 n - 1,
; $6A position, $6B step

cmd_board:
    ld 0x0048, dp
    .rept 6
    call read_dp
    .endr
    ld 0x0048, dp
    mov ram, a
    ld 0x0040, dp
    sub ram, a
    mov a, k                ; x - vx
    ld 0x0006, dp
    mov ram, l
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x0054, dp
    mov a, ram | dpinc
    mov b, ram
    ld 0x0005, dp
    mov ram, l
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x0056, dp
    mov a, ram | dpinc
    mov b, ram
    ld 0x0041, dp
    mov ram, a
    ld 0x0049, dp
    sub ram, a
    mov a, k                ; vy - y
    ld 0x0055, dp
    mov ram, b | dpdec
    mov ram, a
    add n, b
    adc m, a
    mov a, ram | dpinc
    mov b, ram
    ld 0x0010, tr           ; closer than a 16th of a tile, or behind
    sub tr, a
    jsa0 bb_no
    ld 0x0006, dp
    mov ram, l
    ld 0x0057, dp
    mov ram, b | dpdec
    mov ram, a
    sub n, b
    sbb m, a
    mov a, ram | dpinc
    mov b, ram
    ld 0x004A, dp           ; W
    mov ram, a
    ld 0x0000, b
    shr1 a
    jnca bb_even
    ld 0x8000, b
bb_even:
    ld 0x0060, dp
    mov a, ram | dpinc
    mov b, ram
    mov a, trb
    mov b, tr
    ld 0x0057, dp
    mov ram, b | dpdec
    mov ram, a
    sub tr, b
    sbb trb, a
    ld 0x0062, dp
    mov a, ram | dpinc
    mov b, ram
    ld 0x0057, dp
    mov ram, b | dpdec
    mov ram, a
    add tr, b
    adc trb, a
    ld 0x0064, dp
    mov a, ram | dpinc
    mov b, ram
    or a, a                 ; the bits in use, all three together
    jnsa0 bb_m1
    not a
bb_m1:
    mov a, tr
    ld 0x0062, dp
    mov ram, a
    or a, a
    jnsa0 bb_m2
    not a
bb_m2:
    or tr, a
    ld 0x0054, dp
    or ram, a
    ld 0x4000, tr           ; 64 tiles is too far
    sub tr, a
    jnsa0 bb_no
    add tr, a
    ld 0x2000, tr
    ld 0x0001, b
    or b, b
    ld 0x0060, dp
bb_shift:
    sub tr, a
    jnsa0 bb_shifted
    add tr, a
    shl1 a | dpinc
    shl1 b
    jmp bb_shift
bb_shifted:
    mov dp, tr
    ld 0x0069, dp
    mov tr, ram
    ld 0x0066, dp
    mov b, ram | dpinc
    or a, a
    shl1 b
    mov b, ram
    ld 0x0054, dp
    call bb_norm
    ld 0x0058, dp
    mov a, ram
    ld 0x0062, dp
    call bb_norm
    ld 0x0059, dp
    mov a, ram
    ld 0x0064, dp
    call bb_norm
    ld 0x005A, dp
    mov a, ram
    ld 0x0060, dp
    call bb_norm
    ld 0x005B, dp
    mov a, ram

    ld 0x0059, dp
    mov ram, a
    call bb_edge
    ld 0x005E, dp
    mov a, ram
    ld 0x005A, dp
    mov ram, a
    call bb_edge
    ld 0x0001, dp
    mov ram, tr
    sub tr, a
    jnca bb_wide            ; past the last column
    add tr, a
    mov a, tr
bb_wide:
    mov tr, a
    dec a
    ld 0x005F, dp
    mov a, ram | dpdec
    sub ram, a
    jsa0 bb_no
    ld 0x0068, dp
    mov a, ram
    ld 0x0054, dp
    mov ram, drq            ; the depth can be read while the rest is worked out

    ld 0x005E, dp           ; X
    mov ram, a
    xchg a
    ld 0x0044, dp
    sub ram, a
    mov a, trb
    call abs_a
    mov a, k
    ld 0x0058, dp
    mov ram, l
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x0043, dp
    mov ram, tr
    call div
    shr1 a
    ld 0x7FFF, tr
    and tr, a
    mov a, tr
    mov trb, a
    or a, a
    mov tr, a
    jnsa0 bb_x
    ld 0x0000, a
    sub tr, a
bb_x:
    ld 0x8000, tr           ; X - l runs from 0 to 65534: compare without signs
    add tr, a
    mov a, trb
    ld 0x0059, dp
    mov ram, a
    add tr, a
    mov a, tr
    mov trb, a
    sub tr, a
    jnca bb_a
    ld 0x0000, a
bb_a:
    mov a, trb
    ld 0x005B, dp
    mov ram, a
    ld 0x4000, tr
    sub tr, a
    jnca bb_big
    mov ram, a              ; small: take 2w as it is
    shl1 a
    mov a, tr
    mov trb, a
    jmp bb_pos
bb_big:
    mov ram, tr             ; large: halve both
    mov trb, a
    shr1 a
    ld 0x7FFF, b
    mov b, l
    and l, a
bb_pos:
    mov a, l
    ld 0x004D, dp
    mov ram, a
    xchg a
    ld 0x7FFF, trb
    shr1 a
    and trb, a
    mov a, k                ; texels * 128
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    call div
    ld 0x006A, dp
    mov a, ram

    ld 0x0058, dp           ; step
    mov ram, k
    ld 0x0800, l
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x0043, dp
    mov ram, tr
    call div
    mov a, l
    ld 0x004D, dp
    mov ram, a
    ld 0x0000, b
    or b, b
    shl1 a
    shl1 a
    mov a, k
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x005B, dp
    mov ram, tr
    call div
    ld 0x006B, dp
    mov a, ram

    ld 0x7FFF, tr           ; step * (last - first), so that the last one stays inside
    shr1 a
    and tr, a
    mov a, k
    ld 0x0068, dp
    mov ram, l
    mov ram, tr
    ld 0x006B, dp
    mov ram, a
    shr1 a
    ld 0x0000, a
    ld 0x0000, b
    jnca bb_low
    mov tr, b
bb_low:
    add n, b
    adc m, a
    mov b, trb
    ld 0x004D, dp
    jnza bb_tight
    mov ram, a
    xchg a
    dec a                   ; the last position there is
    sub trb, a
    jca bb_tight
    mov a, tr
    ld 0x006A, dp
    sub ram, a
    jnca bb_out
    mov tr, ram
    jmp bb_out
bb_tight:
    mov ram, b
    xchg b
    dec b
    ld 0x0000, a
    ld 0x0068, dp
    mov ram, tr
    call div
    ld 0x006B, dp
    mov a, ram | dpdec
    ld 0x0000, a
    mov a, ram
bb_out:
    ld 0x005E, dp
    jrqm .+0
    mov ram, drq | dpinc
    jrqm .+0
    mov ram, drq
    ld 0x006A, dp
    jrqm .+0
    mov ram, drq | dpinc
    jrqm .+0
    mov ram, drq
    ld 0x004B, dp
    mov ram, a | dpinc
    add ram, a
    call bb_row
    jrqm .+0
    mov a, drq
    ld 0x004C, dp
    mov ram, a
    call bb_row
    jrqm .+0
    jmp reply
bb_no:
    ld 0x0000, a
    jmp reply

; The 32-bit word at DP shifted left n places, high word in A.
bb_norm:
    mov ram, k | dpinc
    mov ram, a
    ld 0x7FFF, tr
    shr1 a
    and tr, a
    ld 0x0066, dp
    mov ram, l | dpinc
    ld 0x0000, b
    or n, b
    mov a, k
    mov ram, l
    mov b, a
    or m, a | ret

; The first column at or right of the distance A (l or r), 0 at least.
bb_edge:
    mov a, trb
    call abs_a
    mov a, k
    ld 0x0043, dp
    mov ram, l
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
    ld 0x0058, dp
    mov ram, tr
    call div
    ld 0x7FFF, tr
    shr1 a
    and tr, a
    mov a, tr
    mov trb, a
    or a, a
    ld 0x0044, dp
    mov ram, a
    jsa0 be_left
    add tr, a
    jmp be_col
be_left:
    sub tr, a
    jca be_zero
be_col:
    or a, a
    jza be_zero
    dec a
    xchg a
    ld 0x00FF, tr
    and tr, a
    inc a | ret
be_zero:
    ld 0x0000, a
    ret

; Rows above the horizon for a height A over the eye, 0x7FFF at most either way.
bb_row:
    mov a, trb
    call abs_a
    mov a, k
    ld 0x0045, dp
    mov ram, l
    ld 0x0069, dp
    mov ram, dp
    ld 0x0000, a
    or m, a
    ld 0x0000, b
    or n, b
br_loop:
    jdpl0 br_div
    shl1 b
    shl1 a | dpdec
    jsa0 br_far
    jmp br_loop
br_div:
    ld 0x0058, dp
    mov ram, tr
    call div
    or a, a
    jnsa0 br_sign
br_far:
    ld 0x7FFF, a
br_sign:
    mov a, tr
    mov trb, a
    or a, a
    mov tr, a
    jnsa0 br_ret
    ld 0x0000, a
    sub tr, a
br_ret:
    ret
