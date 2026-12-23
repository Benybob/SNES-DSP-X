; DSP-X tech demo. The SNES side: it loads pictures, passes words on and is otherwise free.
IDLE = $10
SUM = $12
SUMN = $14
CAL = $16
FREE = $18
NEWF = $1A
KIND = $1C                       ; 0 nothing, 1 the chip feeds HDMA, 2 the chip feeds the sprites
RUN = $1E                        ; frames since the show began; 0 = no words from the chip yet
OP = $20
NW = $22
BRI = $24
PAD = $26
PADN = $28
OFA = $2A
OFB = $2C
HM = $2E
HUDF = $30
SCN = $32
REC = $34
LEFT = $36
SP = $38                         ; 24-bit pointer to the words of the show
T0 = $3C
T1 = $3E
T2 = $40
T3 = $42
SEQ = $44
RSUM = $46
RCNT = $48
ERR = $4A
OKS = $4C
OLDP = $4E
VP = $50                         ; 24-bit pointer to speech
HX = $54
WS = $56
WX = $58
NF = $5A
NOAM = $5C
WBUF = $0200                     ; the words for the next frame
SHA = $0400                      ; copy of the sprite table
RES = $0700
DR = $308000
SR = $30C000
TALK = $3000                     ; in bank 7E: sound blocks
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
        jsr ppuoff
        jsr sound
        sep #$20
        lda $4210
        lda #$81
        sta $4200
        rep #$20
        cli
        ; is it our chip program?
        lda #$0000
        jsr put
        jsr get
        cmp #C_SIG
        bne nochip
        jsr get
        cmp #C_ID
        bne nochip
        bra st2
nochip: ldx #s_none              ; say so and stop
        jsr card
        jsr fadein
halt:   jsr wf
        bra halt
st2:
        ; how many laps has a free frame?
        jsr wf
        jsr wf
        stz SUM
        stz SUMN
        ldx #$0008
st3:    phx
        jsr wf
        plx
        dex
        bne st3
        lda SUM                  ; /2 /100
        lsr a
        sta $4204
        sep #$20
        lda #100
        sta $4206
        rep #$20
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        lda $4214
        sta CAL
        lda #$0004               ; music
        jsr tell

show:   stz SCN
        stz ERR
        stz OKS
sh1:    ldx SCN
        lda scenes,x
        beq results
        sta REC
        tax
        jsr card
        jsr fadein
        jsr talkprep
        jsr hold
        jsr fadeout
        jsr scene
        jsr fadein
        lda #$0003
        jsr tell
        jsr play
        jsr fadeout
        jsr stop
        ldx SCN
        lda RSUM
        sta $4204
        sep #$20
        lda RCNT
        sta $4206
        rep #$20
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        lda $4214
        sta RES,x
        inc SCN
        inc SCN
        bra sh1

results:
        ldx #s_end
        stx REC
        jsr card
        ; the numbers, as sprites
        lda #$0000
        sta T3
        ldy #$0100
rs1:    ldx T3
        lda scenes,x
        beq rs2
        lda RES,x
        sta FREE
        lda T3
        asl a
        asl a
        asl a
        xba
        clc
        adc #RESXY
        sta T2
        jsr number
        inc T3
        inc T3
        bra rs1
rs2:    lda #OKXY
        sta T2
        lda OKS
        clc
        adc #$2F10
        jsr one
        jsr showall
        jsr fadein
        jsr talkprep
        lda #$0003
        jsr tell
        lda #900
        sta LEFT
rs3:    jsr wf
        jsr pads
        lda PADN
        and #$9080
        bne rs4
        dec LEFT
        bne rs3
rs4:    jsr fadeout
        jmp show

; two digits and a percent sign at T2 (y x) into sprites from Y on
number: lda FREE
        sta $4204
        sep #$20
        lda #10
        sta $4206
        rep #$20
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        lda $4214
        beq nu1
        clc
        adc #$2F10
        jsr one
nu1:    lda $4216
        clc
        adc #$2F10
        jsr one
        lda #$2F05
one:    pha
        lda T2
        sta SHA,y
        clc
        adc #$0008
        sta T2
        pla
        sta $0402,y
        iny
        iny
        iny
        iny
        rts

; ---------------------------------------------------------------- one frame passes; what is left of it is counted
wf:     stz NEWF
wf1:    inc IDLE
        lda NEWF
        beq wf1
        rts

pads:   lda $4212
        lsr a
        bcs pads
        lda $4218
        sta PAD
        eor OLDP
        and PAD
        sta PADN
        lda PAD
        sta OLDP
        rts

fadein: lda BRI
        cmp #$000F
        beq fi1
        inc BRI
        jsr wf
        jsr fstep
        bra fadein
fi1:    rts
fadeout:
        lda BRI
        beq fo1
        dec BRI
        jsr wf
        jsr fstep
        bra fadeout
fo1:    jsr wf
        sep #$20
        lda #$8F
        sta $2100
        rep #$20
        lda #$0080
        sta BRI
        jsr wf
        rts
fstep:  lda KIND                 ; the show goes on while the light changes
        beq fi1
        jmp words

; ---------------------------------------------------------------- a card: a picture in two bits
card:   stx REC
        jsr dark
        lda REC
        clc
        adc #$0014
        tax
        lda $0000,x
        tay
        jsr load
        sep #$20
        stz $2105                ; mode 0
        lda #$58
        sta $2107
        stz $210B
        lda #$11
        sta $212C
        rep #$20
        stz BRI
        jmp clear
dark:   sep #$20
        stz $420C
        lda #$8F
        sta $2100
        rep #$20
        stz KIND
        lda #$0080
        sta BRI
ppuoff: sep #$20
        ldx #$002D
po1:    stz $2105,x              ; 2105-2132 except the ports for data
        dex
        bpl po1
        lda #$80
        sta $2115
        lda #$E0
        sta $2132
        lda #$FF                 ; pictures one line up: line 0 is never shown
        ldx #$0000
po2:    sta $210E,x
        stz $210E,x
        inx
        inx
        cpx #$0008
        bne po2
        lda #$01                 ; words of the direct matrix registers settle
        stz $211B
        sta $211B
        lda #$03                 ; sprites 8 and 16, tiles at word $6000
        sta $2101
        rep #$20
        rts
; all sprites away, none but the letters
clear:  ldx #$01FC
        lda #$F0F0
cl1:    sta SHA,x
        stz $0402,x
        dex
        dex
        dex
        dex
        bpl cl1
        ldx #$000E
cl2:    lda #$AAAA               ; 0-63 are 16 x 16
        sta $0600,x
        stz $0610,x
        dex
        dex
        bpl cl2
showall:
        stz $2102
        lda #$0400
        sta $4302
        stz $4304
        lda #$0220
        sta $4305
        lda #$0400
        sta $4300
        sep #$20
        lda #$01
        sta $420B
        rep #$20
        stz HUDF
        rts

; Y: list of video address, source, bank, length ...; ends with $FFFF, then the colours: source, bank
load:   lda $0000,y
        cmp #$FFFF
        beq ld1
        sta $2116
        lda #$1801
        sta $4300
        lda $0002,y
        sta $4302
        lda $0004,y
        sta $4304
        lda $0006,y
        sta $4305
        sep #$20
        lda #$01
        sta $420B
        rep #$20
        tya
        clc
        adc #$0008
        tay
        bra load
ld1:    lda #$2200
        sta $4300
        lda $0002,y
        sta $4302
        lda $0004,y
        sta $4304
        lda #$0200
        sta $4305
        sep #$20
        stz $2121
        lda #$01
        sta $420B
        rep #$20
        rts

hold:   lda #$0050               ; time to read
        sta T3
ho1:    jsr wf
        jsr pads
        lda PADN
        and #$9080
        bne ho2
        dec T3
        bne ho1
ho2:    rts

; ---------------------------------------------------------------- the voice: the chip decodes, the sound chip gets the blocks
talkprep:
        lda #$0001               ; forget everything
        jsr put
        jsr get
        ldx REC
        lda $0016,x
        sta VP
        lda $0018,x
        sta VP+2
        lda $001A,x
        sta T3
        ldx #$0000
tp1:    lda #$0008
        phx
        jsr put
        ldy #$0000
tp2:    lda [VP],y
        jsr put
        iny
        iny
        cpy #$0014
        bne tp2
        lda VP
        clc
        adc #$0014
        sta VP
        plx
        lda #10
        sta T2
tp3:    phx
        jsr get
        plx
        sta.l $7E3000,x
        inx
        ldy #$0004
tp4:    phx
        jsr get
        plx
        sta.l $7E3000,x
        inx
        inx
        dey
        bne tp4
        dec T2
        bne tp3
        dec T3
        bne tp1
        stx T1
        txa                      ; the last block says so
        sec
        sbc #$0009
        tax
        sep #$20
        lda.l $7E3000,x
        ora #$01
        sta.l $7E3000,x
        rep #$20
        lda #$4000
        sta $2142
        lda #$0001
        jsr tell
        ldx #$0000
tp5:    lda.l $7E3000,x
        sta $2142
        lda #$0002
        jsr tell
        inx
        inx
        cpx T1
        bcc tp5
        rts

; command A to the sound player
tell:   sep #$20
        sta $2141
        inc SEQ
        lda SEQ
        sta $2140
te1:    cmp $2140
        bne te1
        rep #$20
        rts
; the player and its music, through the sound chip's own loader
sound:  lda #$BBAA
so1:    cmp $2140
        bne so1
        lda #$0200
        sta $2142
        sep #$20
        lda #$01
        sta $2141
        lda #$CC
        sta $2140
so2:    cmp $2140
        bne so2
        ldx #$0000
so3:    lda.l SNDSRC,x
        sta $2141
        txa
        sta $2140
so4:    cmp $2140
        bne so4
        inx
        cpx #SNDLEN
        bne so3
        rep #$20
        lda #$0500
        sta $2142
        sep #$20
        stz $2141
        txa
        inc a
        inc a
        sta $2140
so5:    cmp $2140
        bne so5
        lda #$C3
so6:    cmp $2140
        bne so6
        sta SEQ
        rep #$20
        rts

; ---------------------------------------------------------------- a show
scene:  jsr dark
        ldx REC
        lda $0012,x
        tay
        jsr load
        ldx REC
        lda $0002,x
        sta OP
        lda $0004,x
        sta NW
        lda $0006,x
        sta LEFT
        lda $0008,x
        sta HM
        lda $0026,x
        sta NOAM
        lda $000A,x
        sta T0
        lda $000C,x
        sta SP
        lda $000E,x
        sta SP+2
        stz OFA
        stz OFB
        stz RUN
        stz RSUM
        stz RCNT
        stz NF
        jsr clear
        ; name of the show, and the meter
        ldx REC
        lda $0010,x
        tax
        ldy #$0100
        lda #$D008
        sta T2
sc1:    lda $0000,x
        and #$00FF
        beq sc2
        sec
        sbc #$0020
        ora #$2F00
        jsr one
        inx
        bra sc1
sc2:    ldx #cpufree
        ldy #$01A0
        lda #$D098
        sta T2
sc3:    lda $0000,x
        and #$00FF
        beq sc4
        sec
        sbc #$0020
        ora #$2F00
        jsr one
        inx
        bra sc3
sc4:    sty HX
        lda #$0064
        sta FREE
        lda #$0001
        jsr put
        jsr get
        jsr go                   ; set up the screen
        ldx REC
        lda $0000,x
        pha
        jsr words
        jsr showall
        pla
        stz BRI
        sta KIND
        stz SUM
        stz SUMN
        rts
go:     lda T0
        dec a
        pha
        rts

; the words for the next frame, with what the player adds
words:  ldy #$0000
wo1:    lda [SP],y
        sta WBUF,y
        iny
        iny
        cpy NW
        bne wo1
        tya
        clc
        adc SP
        sta SP
        ldx REC
        lda $001C,x
        tay
        lda WBUF,y
        clc
        adc OFA
        sta WBUF,y
        lda $001E,x
        tay
        lda WBUF,y
        clc
        adc OFB
        sta WBUF,y
        rts

play:   jsr wf
        jsr words
        jsr pads
        ldx REC
        lda PAD
        bit #$0100
        beq pl1
        lda OFA
        clc
        adc $0020,x
        sta OFA
pl1:    lda PAD
        bit #$0200
        beq pl2
        lda OFA
        sec
        sbc $0020,x
        sta OFA
pl2:    lda PAD
        bit #$0400
        beq pl3
        lda OFB
        clc
        adc $0022,x
        sta OFB
pl3:    lda PAD
        bit #$0800
        beq pl4
        lda OFB
        sec
        sbc $0022,x
        sta OFB
pl4:    lda SUMN
        cmp #$0008
        bcc pl5
        lda SUM
        stz SUM
        stz SUMN
        lsr a
        clc
        adc #$0040
        sta $4204
        sep #$20
        lda CAL
        sta $4206
        rep #$20
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        lda $4214
        cmp #$0064
        bcc pl6
        lda #$0063
pl6:    sta FREE
        clc
        adc RSUM
        sta RSUM
        inc RCNT
        ldy HX
        lda #$D0E0
        sta T2
        jsr number
        lda #$0001
        sta HUDF
pl5:    lda PADN
        and #$9080
        bne pl7
        dec LEFT
        bne pl8
pl7:    rts
pl8:    jmp play

; stop feeding, then ask the chip who it is: it must still know
stop:   lda KIND
        stz KIND                 ; no new words; the frame on its way is still fetched
        pha
        jsr wf
        sep #$20
        stz $420C
        rep #$20
        pla
        lsr a
        bcs sp3
        lda NOAM                 ; sprites nobody will show
        asl a
        asl a
        asl a
        asl a
        tay
sp2:    jsr get
        dey
        bne sp2
sp3:
        lda #$0000
        jsr put
        jsr get
        cmp #C_SIG
        bne sp1
        jsr get
        cmp #C_ID
        bne sp1
        inc OKS
        rts
sp1:    inc ERR
        rts

; ---- screens
p_box:  sep #$20
        stz $2105                ; mode 0: three empty planes of colour, letters behind
        lda #$5C
        sta $2107
        sta $2108
        sta $2109
        lda #$58
        sta $210A
        stz $210B
        lda #$10
        sta $210C
        lda #$FB
        sta $2123
        lda #$0E
        sta $2124
        lda #$07
        sta $212E
        lda #$1F
        sta $212C
        ldx #$2604
        lda #$44
        jsr ch1
        ldx #$2103
        jsr ch2
        jsr ch3
        jsr ch4
        rep #$20
        rts
p_sea:  sep #$20
        lda #$01
        sta $2105
        lda #$58
        sta $2107
        lda #$11
        sta $212C
        lda #$A0
        sta $2125
        lda #$10
        sta $2130
        lda #$21
        sta $2131
        lda #$2A
        sta $2132
        lda #$49
        sta $2132
        lda #$84
        sta $2132
        ldx #$2604
        jsr ch1
        ldx #$0D02
        jsr ch2
        rep #$20
        rts
p_hill: sep #$20
        lda #$07
        sta $2105
        stz $211A
        lda #$21
        sta $2131
        lda #$10
        sta $212C
        ldx #$1B03
        jsr ch1
        ldx #$1D03
        jsr ch2
        ldx #$3202
        jsr ch3
        ldx #$0E02
        jsr ch4
        stz $4350                ; no ground in the upper 48 lines
        lda #$2C
        sta $4351
        ldx #tmtab
        stx $4352
        lda #$80
        sta $4354
        ; the glider
        rep #$20
        ldx #$000C
gl1:    lda glid,x
        sta SHA,x
        lda glid+2,x
        sta $0402,x
        dex
        dex
        dex
        dex
        bpl gl1
        ldx #$0016
gl2:    lda haze,x
        sta $1F00,x
        dex
        dex
        bpl gl2
        rts
p_pic:  sep #$20
        lda #$01
        sta $2105
        lda #$58
        sta $2107
        lda #$11
        sta $212C
        rep #$20
        rts
p_flag: jsr p_pic
        lda #$0005
        jsr put
        lda #FLAGX
        jsr put
        lda #FLAGY
        jsr put
        jmp get
; X = register, mode: HDMA channels whose words come from the chip
ch1:    ldy #$0000
        bra chx
ch2:    ldy #$0010
        bra chx
ch3:    ldy #$0020
        bra chx
ch4:    ldy #$0030
chx:    rep #$20
        txa
        ora #$0040
        sta $4310,y
        ldx REC
        lda $0024,x
        sta $4312,y
        sep #$20
        lda #$80
        sta $4314,y
        lda #$30
        sta $4317,y
        rep #$20
        lda $4310,y
        and #$FFBF
        tax
        sep #$20
        rts

; ---------------------------------------------------------------- 60 times a second
nmi:    rep #$38
        pha
        phx
        phy
        phb
        phk
        plb
        lda $4210
        lda IDLE
        clc
        adc SUM
        sta SUM
        stz IDLE
        inc SUMN
        inc NF
        lda KIND
        beq n_end
        lsr a
        bcs n_go
        lda RUN                  ; sprites: 8 at a time, straight out of the chip
        beq n_go
        stz $2102
        ldy #$0008
        lda #$0408               ; port to $2104, the source stands still
        sta $4300
        lda #$8000
        sta $4302
        sep #$20
        lda #$30
        sta $4304
        ldx NOAM
n_oam:  lda.l SR
        bpl n_oam
        ldy #$0020
        sty $4305
        lda #$01
        sta $420B
        dex
        bne n_oam
        rep #$20
n_go:   lda OP
        jsr put
        ldy #$0000
n_w:    lda WBUF,y
        jsr put
        iny
        iny
        cpy NW
        bne n_w
        sep #$20
        lda HM
        sta $420C
        rep #$20
        inc RUN
        lda OP
        cmp #$0003
        bne n_hud
        ; Mode 7: the middle of the turn
        lda WBUF
        lsr a
        lsr a
        lsr a
        lsr a
        tay
        sep #$20
        sta $211F
        xba
        sta $211F
        rep #$20
        tya
        sec
        sbc #$0080
        sep #$20
        sta $210D
        xba
        sta $210D
        rep #$20
        lda $0202
        lsr a
        lsr a
        lsr a
        lsr a
        inc a                    ; the picture begins on line 1
        sep #$20
        sta $2120
        xba
        sta $2120
        rep #$20
n_hud:  lda HUDF
        beq n_end
        lda #$0080
        sta $2102
        lda #$0500
        sta $4302
        stz $4304
        lda #$0100
        sta $4305
        lda #$0400
        sta $4300
        sep #$20
        lda #$01
        sta $420B
        rep #$20
        stz HUDF
n_end:  sep #$20
        lda BRI
        sta $2100
        rep #$20
        inc NEWF
        plb
        ply
        plx
        pla
irq:    rti

put:    pha
        ldx #$2000
p1:     lda.l SR
        bit #$0080
        bne p2
        dex
        bne p1
p2:     pla
        sta.l DR
        rts
get:    ldx #$2000
g1:     lda.l SR
        bit #$0080
        bne g2
        dex
        bne g1
g2:     lda.l DR
        rts

; HDMA tables, indirect: lines with bit 7 = a new value every line, then an address
ht_all: db $F0
        dw $8000
        db $F0
        dw $8000
        db 0
ht_hil: db $08
        dw $1F00
        db $08
        dw $1F04
        db $08
        dw $1F08
        db $E4
        dw $8000
        db $E4
        dw $8000
        db 0
tmtab:  db 48
        db $10
        db 1
        db $11
        db 0
