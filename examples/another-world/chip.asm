; How Another World talks to the chip. This is the game's own code as it runs in the ROM,
; shown for reading: it needs the rest of the drawing code, which is only in the patch.
;
; 65816, A and X/Y 16 bits wide unless a line says otherwise.
; @NAME  a direct page variable        %NAME  a variable in the same bank
; [@DATAP]  the chip's data register   [@STATP]  its status register
; SX, SY    centre of the shape        ZOOM  64 is full size     PTR  the shape in the ROM
; FC, PG    fill colour * 2, page      CHIP  0 = do not use the chip
; ROW       address of the row in the page    PBASE, PBANK  address of the page
;
; A 16-bit load at $30C000 reads the status register twice. The second byte lands in the
; top half, so bit 7 of it (RQM) is the sign and one BMI tests it.
; A 16-bit store or load at $308000 moves both bytes of a word. Two 8-bit ones, as in ciput
; and ciget, do the same more slowly.
DSPX_SIG = $00D8       ; from dspxaw.*.inc
DSPX_ID = $E3FD

; Once at the start: is the chip there with this program? Then give it the screen size.
chipinit: lda %SIGA
 cmp #$D55D
 bne ci0
 lda %SIGB
 cmp #$2AA2
 bne ci0
 rts
ci0: lda #$D55D
 sta %SIGA
 lda #$2AA2
 sta %SIGB
 stz @CHIP
 lda #$8000
 ldx #$C000
 ldy #$0030
 jsr citry
 bcs ci1
 lda @TRY
 bne ci9
 lda #$0000
 ldx #$4000
 ldy #$0060
 jsr citry
 bcc ci9
ci1: ldx #$0000
ci2: jsr cirqm
 bcc ci9
 lda.l scrtab,x
 jsr ciput
 inx
 inx
 cpx #$000E
 bcc ci2
 jsr cirqm
 bcc ci9
 jsr ciget
 cmp #$0012
 bne ci9
 inc @CHIP
ci9: rts
; SCREEN: x = 16 + x * 0.69922 of 320, y = y * 0.8 of 200
scrtab: dw $0012,11456,16,320,13108,0,200
; Try one place: A = data, X = status, Y = bank. Carry set if this program answers. TRY is set once something was sent.
citry: sta @DATAP
 stx @STATP
 sty @DATAP+2
 sty @STATP+2
 stz @TRY
 jsr cirqm
 bcc ct9
 inc @TRY
 lda #$0000
 jsr ciput
 jsr cirqm
 bcc ct9
 jsr ciget
 cmp #DSPX_SIG
 bne ct8
 jsr cirqm
 bcc ct9
 jsr ciget
 cmp #DSPX_ID
 bne ct8
 jsr cirqm
 bcc ct9
 lda #$000C
 jsr ciput
 jsr cirqm
 bcc ct9
 jsr ciget
 cmp #$0100
 bcs ct8
 cmp #$0013
 rts
ct8: clc
ct9: rts
; wait for RQM, 16384 polls at most. Carry clear = no answer
cirqm: ldy #$4000
 sep #$20
cq1: lda [@STATP]
 bmi cq2
 dey
 bne cq1
 rep #$20
 clc
 rts
cq2: rep #$20
 sec
 rts
ciput: sep #$20
 sta [@DATAP]
 xba
 sta [@DATAP]
 rep #$20
 rts
ciget: sep #$20
 lda [@DATAP]
 xba
 lda [@DATAP]
 xba
 rep #$20
 rts
; not ready at once: while sending a shape / while reading its rows
chipwait: phx
 ldx #$4000
chw1: lda [@STATP]
 bmi chw2
 dex
 bne chw1
 plx
 pla
 stz @CHIP
 jmp polyc
chw2: plx
 rts
chipwait2: ldx #$4000
chw3: lda [@STATP]
 bmi chw4
 dex
 bne chw3
 pla
 plb
 stz @CHIP
 jmp polyc
chw4: rts
; ---- polygon through the chip: send the shape as it lies in the ROM, then draw row by row
poly: lda @CHIP
 bne ph1
 jmp polyc
ph1: lda @ZOOM
 cmp #$0400
 bcs phc
 ldy #$0003
 lda [@PTR],y
 and #$00FF
 cmp #$0019
 bcc ph2
phc: jmp polyc
ph2: sta @T
 asl a
 adc @T
 adc #$0006
 lsr a
 asl a
 tax
 lda @FC
 cmp #$0022
 bne ph3
 lda @PG
 bne ph3
 rts
ph3:
 lda [@STATP]
 bmi pw0
 jsr chipwait
pw0: lda #$0013
 sta [@DATAP]
 lda [@STATP]
 bmi pw1
 jsr chipwait
pw1: lda @SX
 sta [@DATAP]
 lda [@STATP]
 bmi pw2
 jsr chipwait
pw2: lda @SY
 sta [@DATAP]
 lda [@STATP]
 bmi pw3
 jsr chipwait
pw3: lda @ZOOM
 sta [@DATAP]
 ldy #$0001
 jmp (stab-6,x)
stab: dw st3,st4,st5,st6,st7,st8,st9,st10,st11,st12,st13,st14,st15,st16,st17,st18,st19,st20,st21,st22,st23,st24,st25,st26,st27,st28,st29,st30,st31,st32,st33,st34,st35,st36,st37,st38,st39,st40
; st40 down to st5 are the same eight lines again, one block for each word of the shape
st4: lda [@STATP]
 bmi pws4
 jsr chipwait
pws4: lda [@PTR],y
 sta [@DATAP]
 iny
 iny
st3: lda [@STATP]
 bmi pws3
 jsr chipwait
pws3: lda [@PTR],y
 sta [@DATAP]
 iny
 iny
st2: lda [@STATP]
 bmi pws2
 jsr chipwait
pws2: lda [@PTR],y
 sta [@DATAP]
 iny
 iny
st1: lda [@STATP]
 bmi pws1
 jsr chipwait
pws1: lda [@PTR],y
 sta [@DATAP]
 iny
 iny
 lda [@STATP]
 bmi ph5
 jsr chipwait
ph5: lda [@DATAP]
 bpl ph6
 rts
ph6: sta @FR
 xba
 lsr a
 clc
 adc @PBASE
 sta @ROW
 lda @PBASE+1
 sta $2182
 ldx @FC
 cpx #$0022
 bne ph7
 ldy @PG
 lda %INV,y
 ora %BASE
 sta @NOCP
ph7: lda.l rtabh,x
 sta @T2
 phb
 pei @PBANK
 plb
 plb
 jmp (htab,x)
; ---- one row. There is one such loop for each colour (bank = the page, direct page = the engine's); c stands for the colour
hxc: lda [@STATP]     ; next row ready?
 bmi hrc
 jsr chipwait2
hrc: lda [@DATAP]    ; right << 8 | left
 cmp #$0100
 bcs draw
 lsr a               ; $00FF: nothing on this row. $00FE: that was all
 bcs skip
 jmp chipdone
draw:                ; ... fill from left to right ...
skip: lda @ROW
 clc
 adc #$0080
 sta @ROW
 jmp hxc
; ---- the end of a shape: note which rows of the page were touched
chipdone: plb
 lda @FC
 cmp #$0022
 bne pd_1
 lda @NOCP
 beq pd_9
pd_1: lda @ROW
 sec
 sbc @PBASE
 asl a
 xba
 and #$00FF
 sec
 sbc @FR
 beq pd_9
 sta @CNT
 asl a
 asl a
 adc @CNT
 adc @CNT
 adc #$0013
 adc %EST
 sta %EST
 lda @FR
 lsr a
 lsr a
 lsr a
 tax
 lda @FR
 clc
 adc @CNT
 dec a
 lsr a
 lsr a
 lsr a
 stx @T
 sec
 sbc @T
 pha
 txa
 clc
 adc @BB
 tax
 ply
 sep #$20
 lda #$01
pd_2: sta %DBP,x
 inx
 dey
 bpl pd_2
 rep #$20
pd_9: rts
