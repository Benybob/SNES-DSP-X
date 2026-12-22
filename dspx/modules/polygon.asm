; Flat polygons, row by row.

.state screen 80-85
.command SCREEN cmd_screen in=6 out=1 state=screen : scale, offset, and size of the picture
.command POLYGON cmd_poly in=* out=* state=screen scratch=20-3F,90-FF needs=SCREEN : left and right end of each row of a shape

; x scale, x offset, width, y scale, y offset, height. Scales are Q2.14.
cmd_screen:
    ld 0x0080, dp
    .rept 6
    call read_dp
    .endr
    ld 0x0012, a
    jmp reply

; x, y, zoom, then the shape as bytes, two to a word: box width, box height, n,
; first left and right x, then n times y, left x, right x.
; Answers the first row, then right << 8 | left for each row down, 0x00FF for a
; row with nothing in it, and 0x00FE after the last. 0xFFFF alone: not in view.
; Each row is worked out while the host draws the one before.
;
; An edge is six words: count - H, remainder, H, whole step + 1, whole step, x.
; Left edge at 20, right edge at 30, where each is going at 26 and 36.
; 28 y, 29 next y, 2A last row, 2B lines left, 2C points left, 2D byte pointer,
; 2E left, 2F top, 38 zoom.
cmd_poly:
    ld 0x002E, dp
    call read_dp
    call read_dp
    call read_word
    xor b, b
    .rept 5
    shl1 a
    .endr
    ld 0x0038, dp
    mov a, ram
    ld 0x0090, dp
    call read_dp
    call read_dp
    ld 0x0091, dp
    ld 0x00FF, a
    and ram, a
    ld 0x002C, dp
    mov a, ram
    mov a, tr
    add tr, a
    add tr, a
    inc a
    inc a
    shr1 a
    ld 0x0092, b
po_read:
    inc b | mov b, dp
    mov drq, none
    jrqm .+0
    dec a | mov dr, ram
    jnza po_read

    ld 0x0120, a
    ld 0x002D, dp
    mov a, ram
    call po_byte
    ld 0x002E, dp
    call po_box
    jsa0 cmd_unknown
    mov ram, a
    ld 0x0082, dp
    sub ram, a
    jnsa0 cmd_unknown
    call po_byte
    ld 0x002F, dp
    call po_box
    jsa0 cmd_unknown
    mov ram, a
    ld 0x0028, dp
    mov a, ram
    ld 0x0085, dp
    sub ram, a
    jnsa0 cmd_unknown
    call po_byte            ; n again
    call po_x
    ld 0x0025, dp
    mov a, ram
    call po_x
    ld 0x0035, dp
    mov a, ram
    ld 0xFFFF, tr
    ld 0x002A, dp
    mov tr, ram
    ld 0x002F, dp
    mov ram, a
    or a, a
    jnsa0 po_first
    ld 0x0000, a
po_first:
    ld 0x0083, dp
    call po_map
    mov a, drq

po_seg:
    call po_byte
    ld 0x002F, dp
    add ram, a
    ld 0x002C, dp
    mov ram, b
    dec b
    mov b, ram
    jnzb po_s1
    dec a                   ; the last line is left out
po_s1:
    mov a, tr
    ld 0x0028, dp
    sub ram, a
    jnsa0 po_s2
    mov ram, tr
    ld 0x0000, a
po_s2:
    ld 0x0029, dp
    mov tr, ram
    ld 0x0022, dp
    mov a, ram
    ld 0x0032, dp
    mov a, ram
    ld 0x002B, dp
    mov a, ram
    call po_x
    ld 0x0026, dp
    mov a, ram
    call po_x
    ld 0x0036, dp
    mov a, ram
    ld 0x0029, dp
    ld 0x0000, a
    or ram, a
    jsa0 po_segend
    ld 0x0022, dp
    mov ram, a
    dec a
    jza po_line
    jsa0 po_line
    ld 0x0025, dp
    call po_edge
    ld 0x0035, dp
    call po_edge
po_line:
    ld 0x0028, dp
    ld 0x0000, a
    or ram, a
    jsa0 po_step            ; above the screen
    ld 0x0083, dp
    call po_map
    ld 0x002A, dp
    mov a, tr
    sub ram, a
    jza po_step             ; this row is done already
    mov tr, ram
    ld 0x0025, dp
    mov ram, a
    mov a, tr
    ld 0x0035, dp
    sub ram, a | mov ram, b
    jsa0 po_l1
    mov b, trb              ; TRB the left end, B the right one
    mov tr, b
    jmp po_l2
po_l1:
    mov tr, trb
po_l2:
    mov b, a
    or a, a
    jsa0 po_empty
    ld 0x0082, dp
    sub ram, a
    jsa0 po_l3
    mov ram, b
    dec b
po_l3:
    mov trb, a
    sub ram, a
    jnsa0 po_empty
    mov trb, a
    or a, a
    jnsa0 po_l4
    ld 0x0000, a
po_l4:
    ld 0x0080, dp
    call po_map
    mov a, trb
    mov b, a
    call po_map
    xchg a
    or trb, a
po_out:
    jrqm .+0
    mov a, drq
po_step:
    ld 0x0028, dp
    mov ram, a
    inc a
    mov a, ram
    ld 0x0085, dp
    sub ram, a
    jza po_done
    ld 0x002B, dp
    mov ram, a
    dec a
    mov a, ram
    jza po_segend
    jsa0 po_segend
    ld 0x0020, dp
    call po_next
    ld 0x0030, dp
    call po_next
    jmp po_line
po_empty:
    ld 0x00FF, a
    jmp po_out

po_segend:
    ld 0x0026, dp
    mov ram, tr | dpdec
    mov tr, ram
    ld 0x0036, dp
    mov ram, tr | dpdec
    mov tr, ram
    ld 0x0029, dp
    mov ram, tr | dpdec
    mov tr, ram
    ld 0x002C, dp
    ld 0x0000, a
    or ram, a
    jnza po_seg
po_done:
    ld 0x00FE, a
    jrqm .+0
    jmp reply

; The next byte of the shape times the zoom, in A.
po_byte:
    ld 0x002D, dp
    mov ram, a
    mov a, tr
    inc a
    mov a, ram
    mov tr, a
    shr1 a
    mov a, dp
    mov ram, a
    jnca po_b1
    xchg a
po_b1:
    ld 0x00FF, tr
    and tr, a
    xor b, b
    .rept 4
    shl1 a
    .endr
    mov a, k
    ld 0x0038, dp
    mov ram, l
    ld 0x03FF, tr
    mov tr, a
    and m, a | ret

; The box edge for a size A and the centre at DP. The flags are for the far edge.
po_box:
    mov a, tr
    shr1 a
    mov a, b
    mov ram, a
    sub b, a
    mov a, ram
    add tr, a | ret

; The same as an x on the source screen.
po_x:
    call po_byte
    ld 0x002E, dp
    add ram, a | ret

; A times the Q2.14 scale at DP plus the offset after it, both ways on the screen.
po_map:
    or b, b
    shl1 a
    mov a, k
    mov ram, l | dpinc
    ld 0x0000, a
    or m, a
    add ram, a | dpdec | ret

; Step the edge at DP by one line: x = start + floor(line * dx / H).
po_next:
    mov ram, a | dpinc
    add ram, a | dpinc
    jnca po_n1
    sub ram, a | dpinc
    mov ram, b | dpinc
    mov none, none | dpinc
    jmp po_n2
po_n1:
    mov none, none | dpinc
    mov none, none | dpinc
    mov ram, b | dpinc
po_n2:
    add ram, b
    mov b, ram | dpclr
    mov a, ram | ret

; Set up the edge whose x is at DP, H lines long.
po_edge:
    mov ram, b | dpinc
    mov ram, a | dpclr
    sub b, a | dpinc
    ld 0x0001, b
    jnsa0 pe_1
    not a
    inc a
    ld 0xFFFF, b
pe_1:
    mov b, trb | dpinc
    mov a, tr
    sub ram, a
    jca pe_small
    mov tr, b
    mov tr, l
    mov ram, tr
    ld 0x0000, a
    call div
    mov a, k
    mov l, tr
    mov ram, l
    ld 0x0000, a
    or n, a
    shr1 a
    mov a, b
    mov tr, a
    sub b, a
    jmp pe_2
pe_small:
    ld 0x0000, k
    mov tr, a
pe_2:
    mov a, tr | dpdec
    mov tr, ram | dpinc
    mov ram, b | dpinc
    mov trb, a
    or a, a
    mov k, a
    jnsa0 pe_3
    not a
    inc a
pe_3:
    mov a, tr
    add trb, a
    mov a, ram | dpinc
    mov tr, ram | dpclr
    not b
    inc b
    mov b, ram | ret
