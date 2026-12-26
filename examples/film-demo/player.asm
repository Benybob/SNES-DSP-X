; DSP-X film player, HiROM. 160x96 in Mode 7, 12 pictures a second. The chip makes the new blocks, the SNES moves the old ones.
SP = $00                         ; moves (24 bits)
LP = $03                         ; list of new blocks
WP = $06                         ; their bits
AP = $09                         ; sound
POS = $0C                        ; where the moves are, in bytes
RN = $0E                         ; blocks left in this run
RX = $10
RY = $12
RT = $14                         ; block number * 2
VOFF = $16
VR = $18                         ; copy routine
MOV = $1A                        ; moves left?
NEWB = $1C
REFB = $1E
CPOS = $20
WY = $22
FN = $24                         ; picture number + 2
T0 = $26
T1 = $28
PEND = $2A                       ; a picture waits to be shown
PBUF = $2C
PPAL = $2E                       ; 24 bits, 0 = none
VC = $32                         ; screen refreshes
SHOWN = $34
STEP = $36
LATE = $38
ASEQ = $3A
AGO = $3C
ALEFT = $3E                      ; sound bytes waiting in the ring
TIMEA = $40
TMAX = $42
TSUM = $44
FIX = $5A
NSHOW = $4A
APAL = $4C                       ; palette of the picture being made
SHOWT = $50
WCNT = $52
CH = $54
NOCH = $56
DIFF = $5E                       ; quarter samples the picture is ahead of the sound
ASEEN = $60
RING = $C000                     ; in 7E: sound the chip has unpacked
RINGE = $D200
WS = $62                         ; where the next 36 bytes go
UN = $64
UB = $66
PADO = $68
SMO = $6A                        ; 1 = every other refresh samples the picture half a dot further on
TOUCH = $3000                    ; in 7E: when was each block last written
TIMES = $7F0000                  ; lines each picture took
B0 = $4000
B1 = $8000
DR = $806000
SR = $807000
BOTTOM = 191                     ; the picture's 160 lines less one at each end, so that smoothing never shows an edge
TOP = 33
        org $808000
reset:  sei
        clc
        xce
        rep #$38
        jml start
start:  ldx #$1FFF
        txs
        lda #$0000
        tcd
        phk
        plb
        sep #$20
        stz $4200
        stz $420B
        stz $420C
        lda #$8F
        sta $2100
        lda #$01
        sta $420D
        rep #$20
        ldx #$1DFE
        lda #$0000
st1:    sta.l $7E0000,x
        dex
        dex
        bpl st1
        ldx #$BFFE
st2:    sta.l $7E3000,x
        dex
        dex
        bpl st2
        ; ---- video
        sep #$20
        ldx #$0000
pp1:    lda.w ppu,x
        beq pp2
        sta T0
        lda #$21
        sta T0+1
        lda.w ppu+1,x
        sta (T0)
        lda.w ppu+2,x
        sta (T0)
        inx
        inx
        inx
        bra pp1
pp2:    lda #$80
        sta $2115
        rep #$20
        stz $2116                ; map: blank, pictures 0
        ldx #$4000
        lda #$00F0
pp3:    sta $2118
        dex
        bne pp3
        stz T0                   ; T0 = row
        sep #$20
        stz $2115                ; low bytes only
        rep #$20
pp4:    lda T0
        xba
        lsr a
        sta $2116                ; row * 128
        lda T0
        tax
        ldy #20
        sep #$20
pp5:    txa
        sta $2118
        rep #$20
        txa
        clc
        adc #12
        tax
        sep #$20
        dey
        bne pp5
        rep #$20
        inc T0
        lda T0
        cmp #12
        bne pp4
        sep #$20
        lda #$80
        sta $2115
        rep #$20
        jsr sound
        ; ---- is it our chip program?
        lda #$0000
        jsr put
        jsr get
        cmp #C_SIG
        bne nochip
        jsr get
        cmp #C_ID
        beq go
nochip: inc NOCH
go:     lda #$8008               ; DMA 1: the chip's port -> work RAM
        sta $4310
        lda #$6000
        sta $4312
        sep #$20
        lda #$80
        sta $4314
        stz $2183
        rep #$20
        lda #5
        sta STEP
        lda #SMOOTH
        sta SMO
        sep #$20
        lda #BOTTOM
        sta $4209
        stz $420A
        lda $4211
        lda #$21
        sta $4200
        rep #$20
        cli
        lda NOCH
        beq film
        jmp message

film:   lda #B0
        sta NEWB
        lda #B1
        sta REFB
        lda #2
        sta FN
        stz PEND
        stz LATE
        stz NSHOW
        stz TMAX
        stz TSUM
        stz TSUM+2
        stz AGO
        stz ASEQ
        stz DIFF
        stz ASEEN
        lda #RING
        sta WS
        sta AP
        lda #$7E7E
        sta AP+2
        stz ALEFT
        pea $7E7E
        plb
        plb
        ldx #$01FE
fi1:    stz.w TOUCH,x
        dex
        dex
        bpl fi1
        lda #$0003               ; sound from the start
        jsr put
        jsr get
frame:  lda FN
        cmp #NFRAMES+2
        bne fr0
        jmp ending
fr0:    dec a
        dec a
        sta T0
        asl a
        clc
        adc T0
        tax
        lda.l index,x
        sta SP
        sta APAL
        lda.l index+1,x
        sta SP+1
        sta APAL+1
        jsr clock
        sta TIMEA
        ; ---- a new scene: palette and steps
        lda FN
        dec a
        dec a
        tax
        lda.l kinds,x
        and #$00FF
        bne fr1
        stz APAL+1               ; bank 0 = no palette
        bra fr2
fr1:    lda #$0001
        jsr put
        ldy #$0200
fr3:    lda [SP],y
        jsr put
        iny
        iny
        cpy #$0280
        bne fr3
        jsr get
        lda SP
        clc
        adc #$0280
        sta SP
fr2:    ; ---- the three lists of this picture
        lda [SP]                 ; length of the moves, length of the list
        clc
        adc SP
        adc #4
        sta LP
        ldy #2
        lda [SP],y
        clc
        adc LP
        sta WP
        lda SP
        clc
        adc #4
        sta SP
        sep #$20
        lda SP+2
        sta LP+2
        sta WP+2
        rep #$20
        stz WY
        stz CPOS
        stz RN
        lda #1
        sta MOV
        jsr nextvec
        lda #$0002
        jsr put
        ; ---- sound: 36 bytes at a time
        lda [LP]
        inc LP
        and #$00FF
        sta UN
        stz UB
so_1:   lda UN
        bne so_0
        lda UB
        bpl cl0
        inc LP
        bra cl0
so_0:
        dec UN
        lda UB
        eor #$8000               ; two counts in a byte: low half first
        sta UB
        bpl so_2
        lda [LP]
        and #$000F
        bra so_3
so_2:   lda [LP]
        inc LP
        and #$00F0
        lsr a
        lsr a
        lsr a
        lsr a
so_3:   tax
so_4:   lda.l SR
        bpl so_4
        txa
        clc
        adc #$8001
        sta.l DR
        txa
        beq so_6
        ldy WY
so_5:   lda [WP],y
        sta.l DR
        iny
        iny
        dex
        bne so_5
        sty WY
so_6:   lda WS
        sta.l $802181
        clc
        adc #36
        cmp #RINGE
        bcc so_7
        lda #RING
so_7:   sta WS
        lda #36
        sta.l $804315
so_8:   lda.l SR
        bmi so_9
        lda MOV
        beq so_8
        jsr move
        bra so_8
so_9:   lda #$0002
        sta.l $80420B
        lda ALEFT
        clc
        adc #36
        sta ALEFT
        jsr snd
        bra so_1
        ; ---- new blocks: feed the chip, move old blocks while it thinks
cl0:    jsr snd
cl1:    lda [LP]
        inc LP
        and #$00FF
        cmp #$00F0
        bcs cl_far
        tax
        and #$00F0
        asl a
        asl a
        adc CPOS
        sta CPOS
        txa
        and #$000F
        tax
cl2:    lda.l SR
        bpl cl2
        txa
        sta.l DR
        beq cl4
        ldy WY
cl3:    lda [WP],y
        sta.l DR
        iny
        iny
        dex
        bne cl3
        sty WY
cl4:    lda CPOS                 ; block number * 2
        lsr a
        lsr a
        lsr a
        lsr a
        lsr a
        tax
        lda FN
        sta.w TOUCH,x
        lda CPOS
        clc
        adc NEWB
        sta.l $802181
        lda CPOS
        adc #64
        sta CPOS
        lda #64
        sta.l $804315
cl5:    lda.l SR
        bmi cl6
        lda MOV
        beq cl5
        jsr move
        bra cl5
cl6:    lda #$0002               ; chip -> new picture, straight
        sta.l $80420B
        bra cl0
cl_far: cmp #$00FF
        beq cl_end
        lda CPOS
        clc
        adc #960
        sta CPOS
        bra cl1
cl_end: lda.l SR
        bpl cl_end
        lda #$8000
        sta.l DR
        jsr get
        ; ---- the other moves
mo1:    jsr snd
        lda MOV
        beq mo2
        jsr move
        bra mo1
mo2:    ; ---- blocks the last picture changed and this one did not
        lda FN
        dec a
        sta T0
        ldx #478
ol1:    lda.w TOUCH,x
        cmp T0
        beq ol3
ol2:    dex
        dex
        bpl ol1
        bra ol4
ol3:    phx
        txa
        asl a
        asl a
        asl a
        asl a
        asl a
        tax
        clc
        adc NEWB
        tay
        txa
        clc
        adc REFB
        tax
        jsr v0
        jsr snd
        plx
        bra ol2
ol4:    ; ---- done: how long did it take, and is the last one on the screen?
        jsr clock
        sec
        sbc TIMEA
        sta T0
        cmp TMAX
        bcc ti1
        sta TMAX
ti1:    clc
        adc TSUM
        sta TSUM
        bcc ti2
        inc TSUM+2
ti2:    lda FN
        dec a
        dec a
        asl a
        tax
        lda T0
        sta.l TIMES,x
wa1:    jsr snd
        lda PEND
        bne wa1
        lda NEWB
        sta PBUF
        lda APAL
        sta PPAL
        lda APAL+1
        sta PPAL+1
        inc PEND
        ldx NEWB
        lda REFB
        sta NEWB
        stx REFB
        inc FN
        jmp frame

        ; ---- lines since the start (wraps)
clock:  lda VC
        sta T1
        sep #$20
        lda.l $802137
        lda.l $80213F
        lda.l $80213D
        xba
        lda.l $80213D
        and #$01
        xba
        rep #$20
        sta CH
        lda VC
        cmp T1
        bne clock
        lda CH                   ; VC steps at line 194: earlier lines belong to the refresh before
        cmp #194
        bcs ck1
        clc
        adc #262
ck1:    sta CH
        lda VC                   ; * 262
        asl a
        clc
        adc VC
        asl a
        sta T1
        lda VC
        xba
        and #$FF00
        clc
        adc T1
        clc
        adc CH
        rts

        ; ---- next vector: where from, and which copy routine
nextvec: lda [SP]
        inc SP
        and #$00FF
        beq nv0
        asl a
        asl a
        tax
        lda.l vectors,x
        clc
        adc REFB
        sta VOFF
        lda.l vectors+2,x
        sta VR
        stz POS
        rts
nv0:    stz MOV
        rts
        ; ---- one 8x8 block, or the next list entry
move:   lda RN
        bne mv3
mv1:    lda [SP]
        inc SP
        and #$00FF
        beq nextvec
        tax
        and #$000F
        beq mv2
        sta RN
        txa
        and #$00F0
        asl a
        asl a
        adc POS
        sta POS
        adc VOFF
        sta RX
        lda POS
        clc
        adc NEWB
        sta RY
        lda POS
        lsr a
        lsr a
        lsr a
        lsr a
        lsr a
        sta RT
        lda RN                   ; the next gap counts from the end of this run
        xba
        lsr a
        lsr a
        clc
        adc POS
        sta POS
        bra mv3
mv2:    txa
        xba
        lsr a
        lsr a
        clc
        adc POS                  ; n * 16 blocks: n0 * 64
        sta POS
        bra mv1
mv3:    ldx RT
        lda FN
        sta.w TOUCH,x
        inx
        inx
        stx RT
        ldx RX
        ldy RY
        jsr mvgo
        lda RX
        clc
        adc #64
        sta RX
        lda RY
        clc
        adc #64
        sta RY
        dec RN
        rts
mvgo:   jmp (VR)

        ; ---- three bytes of sound, if the player took the last three
snd:    lda ALEFT
        beq sn8
        sep #$20
        lda.l $802140
        cmp ASEQ
        bne sn9
        rep #$20
        lda [AP]
        sep #$20
        sta.l $802141
        xba
        sta.l $802142
        phy
        ldy #2
        lda [AP],y
        ply
        sta.l $802143
        lda ASEQ
        inc a
        and #$7F
        bne sn1
        inc a
sn1:    ora AGO
        sta ASEQ
        sta.l $802140
        rep #$20
        lda AP
        clc
        adc #3
        cmp #RINGE
        bcc sn2
        lda #RING
sn2:    sta AP
        lda ALEFT
        sec
        sbc #3
        sta ALEFT
sn8:    rts
sn9:    sep #$20                 ; the play bit may be new
        pha
        lda ASEQ
        ora AGO
        cmp ASEQ
        beq sn7
        sta ASEQ
        sta.l $802140
sn7:    pla
        rep #$20
        rts

put:    pha
pu1:    lda.l SR
        bpl pu1
        pla
        sta.l DR
        rts
get:    phy
        ldy #$4000
ge1:    lda.l SR
        bmi ge2
        dey
        bne ge1
ge2:    ply
        lda.l DR
        rts

        ; ---- twice a refresh: line 194 = dark, send a picture; line 31 = light
irq:    rep #$30
        pha
        phx
        phb
        phk
        plb
        lda $4210
        lda SHOWT
        bne iq_on
        inc SHOWT
        inc VC
        sep #$20
iq_w1:  bit $4212                ; off in the gap after the last line of the picture
        bvc iq_w1
        lda #$80
        sta $2100
        rep #$20
        lda $2141                ; chunks of sound played since the last look
        and #$00FF
        tax
        sec
        sbc ASEEN
        stx ASEEN
        and #$00FF
        xba
        asl a
        asl a
        eor #$FFFF
        sec
        adc DIFF
        sta DIFF
        lda NSHOW
        beq iq1
        lda VC
        sec
        sbc SHOWN
        cmp #4
        bcc iq8                  ; not yet
        beq iq_4
        cmp #6
        bcs iq1
        lda DIFF                 ; 5 refreshes is right, unless the picture is ahead
        bmi iq1
        cmp #1500
        bcs iq8
        bra iq1
iq_4:   lda DIFF                 ; 4 when it is behind
        bpl iq8
        cmp #$FD00
        bcs iq8
iq1:    lda PEND
        bne iq2
        lda NSHOW
        beq iq8
        inc LATE
        bra iq8
iq2:    lda PBUF
        sta $4302
        lda #$1900
        sta $4300
        lda #15360
        sta $4305
        stz $2116
        sep #$20
        lda #$7E
        sta $4304
        lda #$01
        sta $420B
        lda PPAL+2
        beq iq3
        sta $4304
        stz $2121
        ldx PPAL
        stx $4302
        ldx #$2200
        stx $4300
        ldx #$0200
        stx $4305
        lda #$01
        sta $420B
iq3:    lda #$80
        sta AGO
        rep #$20
        lda DIFF
        clc
        adc #3675                ; a picture lasts 918.75 samples
        sta DIFF
        lda VC
        sta SHOWN
        inc NSHOW
        stz PEND
iq8:    lda $4218                ; any button: smoothing on or off
        and #$F0F0
        cmp PADO
        beq sm1
        sta PADO
        cmp #$0000
        beq sm1
        lda SMO
        eor #$0001
        sta SMO
sm1:    lda VC
        and SMO
        asl a                    ; 0 or 2
        tax
        sep #$20
        txa
        sta $210D                ; left edge: 0 or 2
        stz $210D
        lda.w smy,x              ; -33 or -31
        sta $210E
        lda #$FF
        sta $210E
        lda.w smc,x              ; centre: 0 or -2. Together: 0.5 dots right, 0.4 down
        sta $211F
        lda.w smc+1,x
        sta $211F
        lda.w smc,x
        sta $2120
        lda.w smc+1,x
        sta $2120
        lda #TOP
        bra iq9
iq_on:  stz SHOWT
        sep #$20
iq_w2:  bit $4212                ; on in the gap before the first
        bvc iq_w2
        lda #$0F
        sta $2100
        lda #BOTTOM
iq9:    sta $4209
        stz $420A
        lda $4211
        rep #$30
        plb
        plx
        pla
        rti

        ; ---- the end: numbers, then the film again
ending: jsr snd
        lda PEND
        bne ending
        lda LATE
        sta FIX
        lda NSHOW
        sta FIX+2
        ldx #16
en1:    jsr waitv
        dex
        bne en1
        sep #$20
        stz AGO
        lda #$00
        sta.l $802140
        rep #$20
        jsr cls
        ldx #t_res
        jsr print
        lda FIX+2
        ldy #B0+10944
        jsr number
        lda FIX
        ldy #B0+11072
        jsr number
        jsr average
        ldy #B0+11200
        jsr number
        lda TMAX
        jsr tenths
        ldy #B0+11328
        jsr number
        jsr showit
        ldx #600
en2:    jsr waitv
        dex
        bne en2
        phk
        plb
        jmp film
message: pea $7E7E
        plb
        plb
        jsr cls
        ldx #t_none
        jsr print
        jsr showit
me1:    bra me1
        ; milliseconds from lines: * 0.0636 = * 4166 / 65536
tenths: sta T0                   ; A lines -> ms
        lda #0
        ldx T0
        beq te2
        stz T1
        stz CH
te1:    lda T1
        clc
        adc #4166
        sta T1
        bcc te3
        inc CH
te3:    dex
        bne te1
te2:    lda CH
        rts
average: ldx #0                  ; TSUM / NFRAMES
av1:    lda TSUM
        sec
        sbc #NFRAMES
        sta TSUM
        lda TSUM+2
        sbc #0
        sta TSUM+2
        bcc av2
        inx
        bra av1
av2:    txa
        bra tenths
waitv:  lda VC
wv1:    cmp VC
        beq wv1
        rts
showit: lda #B0
        sta PBUF
        lda #textpal
        sta PPAL
        sep #$20
        lda #^textpal
        sta PPAL+2
        rep #$20
        lda VC
        sta SHOWN
        inc PEND
sh1:    lda PEND
        bne sh1
        rts
cls:    ldx #$3BFE
cs1:    stz.w B0,x
        dex
        dex
        bpl cs1
        rts
        ; X = text: column, row, characters, 0 ... 255
print:  phk
        plb
        lda.w $0000,x
        and #$00FF
        cmp #$00FF
        beq pr9
        sta T1                   ; block = column * 12 + row
        lda.w $0001,x
        and #$00FF
        sta CH
        inx
        inx
        lda T1
        asl a
        clc
        adc T1
        asl a
        asl a
        adc CH
        xba
        lsr a
        lsr a
        clc
        adc #B0
        tay
pr1:    lda.w $0000,x
        inx
        and #$00FF
        beq print
        jsr glyph
        tya
        clc
        adc #704                 ; glyph moved on by 64: the next column is 768 away
        tay
        bra pr1
pr9:    pea $7E7E
        plb
        plb
        rts
glyph:  phx                      ; A = character, Y = where
        sec
        sbc #32
        xba
        lsr a
        lsr a
        tax
        lda #32
        sta WCNT
        phb
        pea $7E7E
        plb
        plb
gl1:    lda.l font,x
        sta.w $0000,y
        inx
        inx
        iny
        iny
        dec WCNT
        bne gl1
        plb
        plx
        rts
number: sta T0                   ; up to 4 digits, first one at Y
        stz T1
        ldx #0
nu1:    lda.l tens,x
        beq nu9
        sta WY
        lda #47
        sta CH
nu2:    inc CH
        lda T0
        sec
        sbc WY
        bcc nu3
        sta T0
        bra nu2
nu3:    lda CH
        cmp #48
        bne nu4
        lda T1
        bne nu4
        cpx #6
        beq nu4
        bra nu5
nu4:    inc T1
        lda CH
        jsr glyph
        tya
        clc
        adc #704
        tay
nu5:    inx
        inx
        bra nu1
nu9:    rts
tens:   dw 1000,100,10,1,0
sound:  lda #$BBAA
so1:    cmp $2140
        bne so1
        lda #$0300
        sta $2142
        sep #$20
        lda #$01
        sta $2141
        lda #$CC
        sta $2140
so2:    cmp $2140
        bne so2
        ldx #$0000
so3:    lda.l spc,x
        sta $2141
        txa
        sta $2140
so4:    cmp $2140
        bne so4
        inx
        cpx #SPCLEN
        bne so3
        rep #$20
        lda #$0300
        sta $2142
        sep #$20
        stz $2141
        txa
        inc a
        inc a
        sta $2140
so5:    cmp $2140
        bne so5
        lda #$00                 ; our program answers 0
        sta $2140
so6:    cmp $2140
        bne so6
        rep #$20
        rts
smy:    dw $00DF,$00E1
smc:    dw $0000,$FFFE
ppu:    db $01,$00,$00,$05,$07,$07,$1A,$80,$80,$1B,$A0,$00,$1C,$00,$00,$1D,$00,$00,$1E,$9A,$00,$1F,$00,$00,$20,$00,$00
        db $0D,$00,$00,$0E,$DF,$FF,$2C,$01,$01,$2D,$00,$00,$2E,$00,$00,$2F,$00,$00,$30,$40,$40,$31,$00,$00,$32,$E0,$E0,$33,$00,$00
        db $23,$00,$00,$24,$00,$00,$25,$20,$20,$26,$01,$01,$27,$FE,$FE,$06,$00,$00,$00
