; record.asm: writes benchmark results into the save RAM, the same way in every DSP-X game.
; Assembles with snes/patchasm.py. All routines: jsl, 16-bit A X Y in and out, any DB and D.
; Define before including, all as 24-bit values:
;   XR_BASE  save RAM: $306000 in a HiROM game, $700000 in a LoROM game. 8 KB. Header: type $05, RAM size $03.
;   XR_W     16 bytes of free work RAM as $7Exxxx
;   XR_DR, XR_SR   the chip's data and status address
;   XR_NAME  label of 8 characters, for example  XR_NAME: db $57,$4F,$4C,$46,$20,$20,$20,$20
; The save holds the last four runs, 2 KB each. One run:
;   +0 "DSPXREC1"  +8 name  +16 build  +18 run number  +20 stage  +22 bytes used  +24 $600D when finished  +26 sum of the bytes
;   +32 entries: tag (2 letters), length in bytes, data
; Call xr_stage before every step. If the console hangs, the save still says where.
;
; +0 write position  +2 this run  +4 +6 +8 +10 work  +12 no save RAM  +14 one word

; A = build number. Carry set: there is no save RAM (everything else still works, and stores nothing)
xr_open:
        sta.l XR_W+10
        lda #$0000
        sta.l XR_W+4                     ; highest run number
        sta.l XR_W+12
        lda #$1800
        sta.l XR_W+6                     ; its place
        ldx #$0000
xr_o1:  lda.l XR_BASE,x
        cmp #$5344
        bne xr_o2
        lda.l XR_BASE+2,x
        cmp #$5850
        bne xr_o2
        lda.l XR_BASE+4,x
        cmp #$4552
        bne xr_o2
        lda.l XR_BASE+6,x
        cmp #$3143
        bne xr_o2
        lda.l XR_BASE+18,x
        cmp.l XR_W+4
        bcc xr_o2
        sta.l XR_W+4
        txa
        sta.l XR_W+6
xr_o2:  txa
        clc
        adc #$0800
        tax
        cmp #$2000
        bcc xr_o1
        lda.l XR_W+6
        clc
        adc #$0800
        and #$1800
        sta.l XR_W+2
        tax
        clc
        adc #$0020
        sta.l XR_W
        lda #$5AA5                       ; is anything there?
        sta.l XR_BASE+28,x
        eor #$FFFF
        sta.l XR_BASE+30,x
        lda.l XR_BASE+28,x
        cmp #$5AA5
        bne xr_o3
        lda.l XR_BASE+30,x
        cmp #$A55A
        beq xr_o4
xr_o3:  lda #$0001
        sta.l XR_W+12
        sec
        rtl
xr_o4:  lda #$0000
        sta.l XR_BASE+20,x
        sta.l XR_BASE+22,x
        sta.l XR_BASE+24,x
        sta.l XR_BASE+26,x
        lda.l XR_W+10
        sta.l XR_BASE+16,x
        lda.l XR_W+4
        inc a
        sta.l XR_BASE+18,x
        lda.l XR_NAME
        sta.l XR_BASE+8,x
        lda.l XR_NAME+2
        sta.l XR_BASE+10,x
        lda.l XR_NAME+4
        sta.l XR_BASE+12,x
        lda.l XR_NAME+6
        sta.l XR_BASE+14,x
        lda #$5344
        sta.l XR_BASE,x
        lda #$5850
        sta.l XR_BASE+2,x
        lda #$4552
        sta.l XR_BASE+4,x
        lda #$3143
        sta.l XR_BASE+6,x
        clc
        rtl

; A = the step that starts now
xr_stage:
        pha
        lda.l XR_W+12
        bne xr_s1
        lda.l XR_W+2
        tax
        lda $01,s
        sta.l XR_BASE+20,x
xr_s1:  pla
        rtl

; A = tag, X = value: an entry of one word
xr_word:
        pha
        txa
        sta.l XR_W+14
        lda #XR_W+14
        tax
        ldy #$0002
        pla
; A = tag, X = address in bank $7E, Y = bytes (even). Entries that do not fit are left out
xr_put:
        sta.l XR_W+4
        txa
        sta.l XR_W+6
        tya
        sta.l XR_W+8
        lda.l XR_W+12
        bne xr_p3
        lda.l XR_W
        sec
        sbc.l XR_W+2
        clc
        adc.l XR_W+8
        cmp #$07FC
        bcs xr_p3
        lda.l XR_W
        tax
        lda.l XR_W+4
        sta.l XR_BASE,x
        lda.l XR_W+8
        sta.l XR_BASE+2,x
        inx
        inx
        inx
        inx
xr_p1:  lda.l XR_W+8
        beq xr_p2
        dec a
        dec a
        sta.l XR_W+8
        phx
        lda.l XR_W+6
        tax
        inc a
        inc a
        sta.l XR_W+6
        lda.l $7E0000,x
        plx
        sta.l XR_BASE,x
        inx
        inx
        bra xr_p1
xr_p2:  txa
        sta.l XR_W
        sec
        sbc.l XR_W+2
        sec
        sbc #$0020
        pha
        lda.l XR_W+2
        tax
        pla
        sta.l XR_BASE+22,x
xr_p3:  rtl

; The console and the header this game was started with: tag SY
xr_sys: php
        sep #$20
        lda.l $004210
        sta.l XR_W+4
        lda.l $00213E
        sta.l XR_W+5
        lda.l $00213F
        sta.l XR_W+6
        rep #$20
        lda.l $00FFD5
        sta.l XR_W+8
        lda.l $00FFD7
        sta.l XR_W+10
        lda.l XR_W+12
        beq xr_y1
        plp
        rtl
xr_y1:  lda.l XR_W
        tax
        lda #$5953
        sta.l XR_BASE,x
        lda #$0008
        sta.l XR_BASE+2,x
        lda.l XR_W+4
        sta.l XR_BASE+4,x
        lda.l XR_W+6
        and #$00FF
        sta.l XR_BASE+6,x
        lda.l XR_W+8
        sta.l XR_BASE+8,x
        lda.l XR_W+10
        sta.l XR_BASE+10,x
        txa
        clc
        adc #$000C
        plp
        tax
        jmp xr_p2

; Finish: sum, "finished" mark, and read it all back. Carry set: not saved
xr_close:
        lda.l XR_W+12
        bne xr_c3
        jsr xr_sum
        pha
        lda.l XR_W+2
        tax
        pla
        sta.l XR_BASE+26,x
        lda #$600D
        sta.l XR_BASE+24,x
        jsr xr_sum
        pha
        lda.l XR_W+2
        tax
        pla
        cmp.l XR_BASE+26,x
        bne xr_c3
        lda.l XR_BASE+24,x
        cmp #$600D
        bne xr_c3
        clc
        rtl
xr_c3:  sec
        rtl
xr_sum: lda.l XR_W+2
        tax
        lda.l XR_BASE+22,x
        tay
        lda #$0000
        sta.l XR_W+4
        cpy #$0000
        beq xr_m2
xr_m1:  lda.l XR_BASE+32,x
        and #$00FF
        clc
        adc.l XR_W+4
        sta.l XR_W+4
        inx
        dey
        bne xr_m1
xr_m2:  lda.l XR_W+4
        rts
