; DSP-5 demo. LoROM, 32 KB. The header is patched by build.py.
;
; A is 8-bit and X/Y are 16-bit after reset. print_line switches A to
; 16-bit for the map address and switches it back before returning.
;
; Direct page
;   00-01  word about to be written, or the word just read
;   02     1 when the RQM wait gave up
;   20     words still to send
;   21     words still to read
;   22     mismatched bytes in this command
;   30     0 pass, 1 wrong data, 2 timeout
;   40     pass count
;   41     fail count
;   42     0 all pass, 1 DSP-5 was not the loaded program, 2 a test failed
;   50-53  the two IDENT words, low byte first
;   60-61  next screen row
;   80+    bytes received by the current command
;
; The result block at $7E1000 is what the co-sim and a Mesen script read.
;   1000 magic D505, even when the chip is not DSP-5
;   1002 passes
;   1004 fails
;   1006 tests not run (11 minus passes minus fails)
;   1008 first IDENT word
;   100A second IDENT word
;   100C status, same values as $42

.org $8000

reset:
    clc
    xce
    cld
    rep #$30
    lda #$0000
    tcd
    ldx #$01FF
    txs
    sep #$20
    jmp main

irq:
    rti

main:
    stz $40
    stz $41
    stz $42
    stz $60
    stz $61
    stz $4200
    jsr ppu_init
    jsr clear_map
    jsr copy_font
    ldx #msg_title
    jsr print_line

    ldx #rec_ident
    jsr run_cmd
    jsr save_ident
    jsr format_ident
    ldx #$0120
    jsr print_line
    lda $30
    beq ident_ok
    jmp not_dsp5
ident_ok:
    inc $40

    ldx #rec_sincos
    jsr run_cmd
    jsr tally
    ldx #msg_sincos_ok
    lda $30
    beq sincos_print
    ldx #msg_sincos_no
sincos_print:
    jsr print_line
    lda $30
    cmp #$02
    bne sincos_next
    jmp aborted
sincos_next:

    ldx #rec_atan
    jsr run_cmd
    jsr tally
    ldx #msg_atan_ok
    lda $30
    beq atan_print
    ldx #msg_atan_no
atan_print:
    jsr print_line
    lda $30
    cmp #$02
    bne atan_next
    jmp aborted
atan_next:

    ldx #rec_dist
    jsr run_cmd
    jsr tally
    ldx #msg_dist_ok
    lda $30
    beq dist_print
    ldx #msg_dist_no
dist_print:
    jsr print_line
    lda $30
    cmp #$02
    bne dist_next
    jmp aborted
dist_next:

    ldx #rec_recip
    jsr run_cmd
    jsr tally
    ldx #msg_recip_ok
    lda $30
    beq recip_print
    ldx #msg_recip_no
recip_print:
    jsr print_line
    lda $30
    cmp #$02
    bne recip_next
    jmp aborted
recip_next:

    ldx #rec_rotate
    jsr run_cmd
    jsr tally
    ldx #msg_rot_ok
    lda $30
    beq rot_print
    ldx #msg_rot_no
rot_print:
    jsr print_line
    lda $30
    cmp #$02
    bne rot_next
    jmp aborted
rot_next:

    ldx #rec_project
    jsr run_cmd
    jsr tally
    ldx #msg_proj_ok
    lda $30
    beq proj_print
    ldx #msg_proj_no
proj_print:
    jsr print_line
    lda $30
    cmp #$02
    bne proj_next
    jmp aborted
proj_next:

    ldx #rec_dot
    jsr run_cmd
    jsr tally
    ldx #msg_dot_ok
    lda $30
    beq dot_print
    ldx #msg_dot_no
dot_print:
    jsr print_line
    lda $30
    cmp #$02
    bne dot_next
    jmp aborted
dot_next:

    ldx #rec_mode7
    jsr run_cmd
    jsr tally
    ldx #msg_mode_ok
    lda $30
    beq mode_print
    ldx #msg_mode_no
mode_print:
    jsr print_line
    lda $30
    cmp #$02
    bne mode_next
    jmp aborted
mode_next:

    ldx #rec_reset
    jsr run_cmd
    jsr tally
    ldx #msg_reset_ok
    lda $30
    beq reset_print
    ldx #msg_reset_no
reset_print:
    jsr print_line
    lda $30
    cmp #$02
    bne reset_next
    jmp aborted
reset_next:

    ldx #rec_unknown
    jsr run_cmd
    jsr tally
    ldx #msg_unk_ok
    lda $30
    beq unk_print
    ldx #msg_unk_no
unk_print:
    jsr print_line
    lda $30
    cmp #$02
    bne unk_next
    jmp aborted
unk_next:

    lda $41
    beq all_ok
    jmp aborted
all_ok:
    ldx #msg_all
    jsr print_line
    stz $42
    jmp finish

not_dsp5:
    ldx #msg_not
    jsr print_line
    lda #$01
    sta $42
    jmp finish

aborted:
    ldx #msg_failed
    jsr print_line
    lda #$02
    sta $42
    jmp finish

; ---- PPU -----------------------------------------------------------------

ppu_init:
    lda #$8F
    sta $2100
    stz $2101
    stz $2102
    stz $2103
    stz $2105
    stz $2106
    stz $2107
    lda #$01
    sta $210B
    stz $210C
    stz $210D
    stz $210D
    stz $210E
    stz $210E
    stz $2121
    stz $2122
    stz $2122
    lda #$FF
    sta $2122
    lda #$7F
    sta $2122
    lda #$01
    sta $212C
    stz $212D
    stz $2130
    stz $2131
    stz $4200
    rts

clear_map:
    lda #$80
    sta $2115
    stz $2116
    stz $2117
    ldx #$0000
clear_loop:
    stz $2118
    stz $2119
    inx
    cpx #$0400
    bne clear_loop
    rts

copy_font:
    lda #$80
    sta $2115
    stz $2116
    lda #$10
    sta $2117
    ldx #$0000
font_loop:
    cpx #$0200
    beq font_done
    lda font,x
    sta $2118
    stz $2119
    inx
    bra font_loop
font_done:
    rts

; X = null-terminated string. Advances $60.
print_line:
    lda #$80
    sta $2115
    rep #$20
    lda $60
    asl
    asl
    asl
    asl
    asl
    sta $2116
    sep #$20
print_loop:
    lda $0000,x
    beq print_done
    sec
    sbc #$20
    sta $2118
    stz $2119
    inx
    bra print_loop
print_done:
    inc $60
    rts

; ---- DSP port ------------------------------------------------------------

wait_rqm:
    ldy #$4000
wait_loop:
    lda $30C000
    bmi wait_ready
    dey
    bne wait_loop
    lda #$01
    sta $02
    rts
wait_ready:
    stz $02
    rts

dsp_write:
    jsr wait_rqm
    lda $02
    bne write_done
    lda $00
    sta $308000
    lda $01
    sta $308000
write_done:
    rts

dsp_read:
    jsr wait_rqm
    lda $02
    bne read_fail
    lda $308000
    sta $00
    lda $308000
    sta $01
    rts
read_fail:
    stz $00
    stz $01
    rts

; X = record. Byte 0 is the send count, byte 1 is the read count,
; then that many little-endian words to send, then the expected words.
run_cmd:
    stz $30
    stz $22
    stz $02
    ldy #$0000
    lda $0000,x
    sta $20
    inx
    lda $0000,x
    sta $21
    inx
send_loop:
    lda $20
    beq send_done
    lda $0000,x
    sta $00
    inx
    lda $0000,x
    sta $01
    inx
    phy
    jsr dsp_write
    ply
    lda $02
    bne cmd_timeout
    dec $20
    bra send_loop
send_done:
read_loop:
    lda $21
    beq read_done
    phy
    jsr dsp_read
    ply
    lda $02
    bne cmd_timeout
    lda $0000,x
    cmp $00
    beq read_lo
    inc $22
read_lo:
    inx
    lda $0000,x
    cmp $01
    beq read_hi
    inc $22
read_hi:
    inx
    lda $00
    sta $0080,y
    iny
    lda $01
    sta $0080,y
    iny
    dec $21
    bra read_loop
read_done:
    lda $22
    beq cmd_pass
    lda #$01
    sta $30
    rts
cmd_pass:
    stz $30
    rts
cmd_timeout:
    lda #$02
    sta $30
    rts

tally:
    lda $30
    bne tally_bad
    inc $40
    rts
tally_bad:
    inc $41
    rts

save_ident:
    lda $80
    sta $50
    lda $81
    sta $51
    lda $82
    sta $52
    lda $83
    sta $53
    rts

format_ident:
    ldx #msg_idpref
    ldy #$0000
ident_copy:
    lda $0000,x
    beq ident_hex
    sta $0120,y
    inx
    iny
    bra ident_copy
ident_hex:
    lda $81
    jsr hex_byte
    lda $80
    jsr hex_byte
    lda #$20
    sta $0120,y
    iny
    lda $83
    jsr hex_byte
    lda $82
    jsr hex_byte
    lda #$00
    sta $0120,y
    rts

hex_byte:
    pha
    lsr
    lsr
    lsr
    lsr
    jsr hex_nibble
    pla
    and #$0F
hex_nibble:
    cmp #$0A
    bcc hex_digit
    clc
    adc #$07
hex_digit:
    clc
    adc #$30
    sta $0120,y
    iny
    rts

finish:
    lda #$05
    sta $1000
    lda #$D5
    sta $1001
    lda $40
    sta $1002
    stz $1003
    lda $41
    sta $1004
    stz $1005
    lda #$0B
    sec
    sbc $40
    sec
    sbc $41
    sta $1006
    stz $1007
    lda $50
    sta $1008
    lda $51
    sta $1009
    lda $52
    sta $100A
    lda $53
    sta $100B
    lda $42
    sta $100C
    stz $100D
    lda #$0F
    sta $2100
forever:
    bra forever

; ---- pictures of the commands --------------------------------------------
; Eleven commands. skips = 11 - passes - fails.

rec_ident:
    .db 1, 2
    .dw $0000, $00D5, $0100
rec_sincos:
    .db 2, 2
    .dw $0003, $4000, $7FFF, $0000
rec_atan:
    .db 3, 1
    .dw $0004, $0100, $0100, $2000
rec_dist:
    .db 4, 1
    .dw $0005, $0003, $0004, $0000, $0005
rec_recip:
    .db 2, 2
    .dw $0006, $0200, $4000, $0000
rec_rotate:
    .db 5, 2
    .dw $0007, $0001, $4000, $0100, $0000, $0000, $0100
rec_project:
    .db 5, 2
    .dw $0008, $0001, $0100, $0200, $0400, $0040, $0080
rec_dot:
    .db 7, 1
    .dw $000A, $0100, $0200, $0000, $0000, $0000, $0000, $0200
rec_mode7:
    .db 3, 4
    .dw $0009, 120, $0001, $2000, $0000, $0000, $2000
rec_reset:
    .db 1, 1
    .dw $000B, $000B
rec_unknown:
    .db 1, 1
    .dw $00EE, $FFFF

msg_title:
    .asciz "DSP5 DEMO"
msg_idpref:
    .asciz "IDENT "
msg_sincos_ok:
    .asciz "SINCOS PASS"
msg_sincos_no:
    .asciz "SINCOS FAIL"
msg_atan_ok:
    .asciz "ATAN2 PASS"
msg_atan_no:
    .asciz "ATAN2 FAIL"
msg_dist_ok:
    .asciz "DISTANCE PASS"
msg_dist_no:
    .asciz "DISTANCE FAIL"
msg_recip_ok:
    .asciz "RECIP PASS"
msg_recip_no:
    .asciz "RECIP FAIL"
msg_rot_ok:
    .asciz "ROTATE PASS"
msg_rot_no:
    .asciz "ROTATE FAIL"
msg_proj_ok:
    .asciz "PROJECT PASS"
msg_proj_no:
    .asciz "PROJECT FAIL"
msg_dot_ok:
    .asciz "DOT PASS"
msg_dot_no:
    .asciz "DOT FAIL"
msg_mode_ok:
    .asciz "MODE7 PASS"
msg_mode_no:
    .asciz "MODE7 FAIL"
msg_reset_ok:
    .asciz "RESET PASS"
msg_reset_no:
    .asciz "RESET FAIL"
msg_unk_ok:
    .asciz "UNKNOWN PASS"
msg_unk_no:
    .asciz "UNKNOWN FAIL"
msg_all:
    .asciz "ALL PASS"
msg_failed:
    .asciz "FAILED"
msg_not:
    .asciz "NOT DSP5"

font:
    .incbin "font.bin"

.org $FFE0
    .dw irq
    .dw irq
    .dw irq
    .dw irq
    .dw irq
    .dw irq
    .dw irq
    .dw irq
    .dw irq
    .dw irq
    .dw irq
    .dw irq
    .dw irq
    .dw irq
    .dw reset
    .dw irq
