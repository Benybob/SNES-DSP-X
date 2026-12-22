; DSPX TEST: measures a real console, cartridge and chip. LoROM, FastROM. Strings and tables come from build.py.
FR = $10
LT = $12
LPF = $14
DIRTY = $16
ATTR = $18
CHIP = $1A
TMO = $1C
T0 = $1E
HI = $20
LO = $22
DV = $24
P0 = $26
P1 = $28
P2 = $2A
I0 = $2C
I1 = $2E
BAD = $30
N0 = $32
N1 = $34
NOSAVE = $36
CI = $38
VP = $3A
NIN = $3C
NOUT = $3E
OP = $40
SUM = $42
MODE = $44
RES = $46
K32 = $48
FBAD = $4C
KCNT = $4E
KBAD = $50
TLIM = $52
SRAMK = $54
BK = $56
BKL = $7E0056
OUTB = $60
LOG = $0400
TM = $0800                       ; in low memory, so every bank sees it
BUF = $3000
RBUF = $6000
XR_BASE = $700000
XR_W = $7E0380
XR_DR = $308000
XR_SR = $30C000
FDR = $B08000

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
        lda #$8F
        sta $2100
        lda #$01
        sta $420D
        stz $420B
        stz $420C
        rep #$20
        ldx #$007E
s_z:    stz $00,x
        dex
        dex
        bpl s_z
        sep #$20
        ldx #$0033
s_ppu:  stz $2100,x
        dex
        bne s_ppu
        lda #$8F
        sta $2100
        lda #$80
        sta $2115
        lda #$04
        sta $2107
        lda #$01
        sta $210B
        lda #$01
        sta $212C
        lda #$E0
        sta $2132
        stz $2121
        ldx #$0000
s_pal:  lda pal,x
        sta $2122
        inx
        cpx #$0020
        bne s_pal
        rep #$20
        lda #$1000
        sta $2116
        ldx #$0000
s_font: lda font,x
        and #$00FF
        sta $2118
        lda font,x
        xba
        inx
        cpx #$0200
        beq s_f2
        txa
        and #$0007
        bne s_font
        ldy #$0008                       ; plane 1 and the second half stay 0
s_f1:   dey
        bmi s_font
        bra s_f1
s_f2:   ldx #$07FE
s_tm:   stz TM,x
        dex
        dex
        bpl s_tm
        sep #$20
        lda $213F
        and #$10
        rep #$20
        beq s_ntsc
        lda #312
        bra s_l
s_ntsc: lda #262
s_l:    sta LPF
        lda #$0001
        sta DIRTY
        lda $4210
        sep #$20
        lda #$81
        sta $4200
        rep #$20
        cli
        jsr waitf
        sep #$20
        lda #$0F
        sta $2100
        rep #$20
        jmp main

nmi:    rep #$30
        pha
        phx
        phy
        phb
        phd
        lda #$0000
        tcd
        phk
        plb
        sep #$20
        lda $4210
        rep #$20
        inc FR
        lda LT
        clc
        adc LPF
        sta LT
        lda DIRTY
        beq nm_x
        stz DIRTY
        lda #$0400
        sta $2116
        lda #$1801
        sta $4300
        lda #TM
        sta $4302
        lda #$0800
        sta $4305
        sep #$20
        lda #$7E
        sta $4304
        lda #$01
        sta $420B
        rep #$20
nm_x:   pld
        plb
        ply
        plx
        pla
irq:    rti

waitf:  lda FR
wf_1:   cmp FR
        beq wf_1
        rts

; A = time in scanlines, wraps after 4 seconds
tm:     phx
tm_1:   ldx LT
        sep #$20
        lda $213F
        lda $2137
        lda $213D
        xba
        lda $213D
        and #$01
        xba
        rep #$20
        cpx LT
        bne tm_1
        sec
        sbc #225
        bcs tm_2
        adc LPF
tm_2:   clc
        adc LT
        plx
        rts

; ---- text. Y = place in the picture (row * 64 + column * 2)
pstr:   lda $0000,x
        and #$00FF
        beq ps_x
        sec
        sbc #$0020
        ora ATTR
        sta TM,y
        iny
        iny
        inx
        bra pstr
ps_x:   lda #$0001
        sta DIRTY
        rts
; A = number, right-aligned in 5 places
pnum:   sta P0
        ldx #$0000
        stz P1
pn_1:   lda #$0000
        sta P2
pn_2:   lda P0
        cmp pow,x
        bcc pn_3
        sbc pow,x
        sta P0
        inc P2
        bra pn_2
pn_3:   lda P2
        bne pn_4
        cpx #$0008
        beq pn_4
        lda P1
        beq pn_5
pn_4:   lda #$0001
        sta P1
        lda P2
        clc
        adc #$0010
        ora ATTR
        bra pn_6
pn_5:   lda ATTR
pn_6:   sta TM,y
        iny
        iny
        inx
        inx
        cpx #$000A
        bne pn_1
        lda #$0001
        sta DIRTY
        rts
; A = HI:LO / DV
div:    lda DV
        beq dv_z
        lda #$0000
        ldx #32
dv_1:   asl LO
        rol HI
        rol a
        bcs dv_2
        cmp DV
        bcc dv_3
dv_2:   sbc DV
        inc LO
dv_3:   dex
        bne dv_1
        lda LO
dv_z:   rts
; verdict: A = 0 green OK, else red BAD, at Y
pok:    cmp #$0000
        bne pk_1
        lda #$0400
        sta ATTR
        ldx #t_ok
        jsr pstr
        stz ATTR
        rts
pk_1:   lda #$0800
        sta ATTR
        ldx #t_bad
        jsr pstr
        stz ATTR
        rts

; ---- the port, the safe way: wait before each word, one byte at a time. Carry set: no answer
wrdy:   sep #$20
        ldy #$0000
wr_1:   lda.l XR_SR
        bmi wr_2
        dey
        bne wr_1
        rep #$20
        inc TMO
        stz CHIP
        sec
        rts
wr_2:   rep #$20
        clc
        rts
wr:     pha
        jsr wrdy
        bcs wr_f
        sep #$20
        lda $01,s
        sta.l XR_DR
        lda $02,s
        sta.l XR_DR
        rep #$20
wr_f:   pla
        rts
rd:     jsr wrdy
        bcs rd_f
        sep #$20
        lda.l XR_DR
        xba
        lda.l XR_DR
        xba
        rep #$20
        clc
rd_f:   rts

; after lost words: feed and drain until IDENT answers. Carry set: no use
resync: lda #$0002
        sta N1
rs_0:   lda #6000
        sta N0
rs_1:   lda #$0000
        jsr wr
        bcs rs_x
        jsr rd
        bcs rs_x
        cmp #C_SIG
        bne rs_2
        jsr rd
        bcs rs_x
        cmp #C_ID
        bne rs_2
        clc
        rts
rs_2:   dec N0
        bne rs_1
        sep #$20                         ; perhaps half a word off
        lda.l XR_DR
        rep #$20
        dec N1
        bne rs_0
        stz CHIP
        sec
rs_x:   rts

; ================================================================ the run
main:   ldx #t_title
        ldy #$0042
        jsr pstr
        lda #C_BUILD
        jsl xr_open
        lda #$0000
        rol a
        sta NOSAVE
        bne m_1
        lda.l XR_W+2
        tax
        lda.l XR_BASE+18,x
        ldy #$0076
        jsr pnum
        ldx #t_run
        ldy #$006E
        jsr pstr
m_1:    lda #$0001
        jsl xr_stage
        jsl xr_sys
        ldx #t_con
        ldy #$00C2
        jsr pstr
        ldx #t_ntsc
        lda LPF
        cmp #262
        beq m_2
        ldx #t_pal
m_2:    ldy #$00E4
        jsr pstr

        lda #$0002                       ; what stands at the places a chip can be
        jsl xr_stage
        sep #$20
        lda.l $30C000
        sta LOG
        lda.l $B0C000
        sta LOG+1
        lda.l $604000
        sta LOG+2
        lda.l $E04000
        sta LOG+3
        rep #$20
        lda #$4C50
        ldx #LOG
        ldy #$0004
        jsl xr_put

        lda #$0003                       ; is it our program?
        jsl xr_stage
        ldx #t_chip
        ldy #$0102
        jsr pstr
        lda #$0001
        sta CHIP
        lda #$FFFF
        sta I0
        sta I1
        lda #$0000
        jsr wr
        bcs m_no
        jsr rd
        bcs m_no
        sta I0
        jsr rd
        bcs m_no
        sta I1
        cmp #C_ID
        bne m_no
        lda I0
        cmp #C_SIG
        beq m_yes
m_no:   stz CHIP
        lda I0
        sta LOG
        lda I1
        sta LOG+2
        lda #$4449
        ldx #LOG
        ldy #$0004
        jsl xr_put
        lda #$0800
        sta ATTR
        ldx #t_nochip
        ldy #$0120
        jsr pstr
        stz ATTR
        jmp m_sram
m_yes:  lda #$0004                       ; 2048 times
        jsl xr_stage
        stz BAD
        jsr tm
        sta T0
        lda #2048
        sta N1
id_1:   lda #$0000
        jsr wr
        bcs id_3
        jsr rd
        bcs id_3
        cmp #C_SIG
        beq id_2
        inc BAD
id_2:   jsr rd
        bcs id_3
        cmp #C_ID
        beq id_4
        inc BAD
id_4:   dec N1
        bne id_1
id_3:   jsr tm
        sec
        sbc T0
        sta LOG+8
        lda I0
        sta LOG
        lda I1
        sta LOG+2
        lda BAD
        sta LOG+4
        lda TMO
        sta LOG+6
        lda #2048
        sec
        sbc N1
        sta LOG+10
        lda #$4449
        ldx #LOG
        ldy #$000C
        jsl xr_put
        lda BAD
        ora TMO
        ldy #$0120
        jsr pok

        lda #$0005                       ; the chip's own memory
        jsl xr_stage
        stz BAD
        stz CI
mt_1:   ldx CI
        lda CHIP
        beq mt_9
        lda #C_MEMTEST
        jsr wr
        ldx CI
        lda mt_tab,x
        jsr wr
        jsr rd
        ldx CI
        sta LOG,x
        cmp mt_tab+2,x
        beq mt_2
        inc BAD
mt_2:   jsr rd
        ldx CI
        sta LOG+2,x
        cmp mt_tab+4,x
        beq mt_3
        inc BAD
mt_3:   lda CI
        clc
        adc #$0006
        sta CI
        cmp #$0018
        bcc mt_1
mt_9:   lda BAD
        ora TMO
        sta LOG+24
        lda #$544D
        ldx #LOG
        ldy #$001A
        jsl xr_put
        ldx #t_mem
        ldy #$0182
        jsr pstr
        lda LOG+24
        ldy #$01A0
        jsr pok

        lda #$0006                       ; how fast it runs: 3,999,960 steps
        jsl xr_stage
        ldx #t_clk
        ldy #$0142
        jsr pstr
        lda CHIP
        beq ck_9
        lda #C_BURN
        jsr wr
        jsr waitf
        lda #40
        jsr wr
        jsr tm
        sta T0
        sep #$20
ck_1:   lda.l XR_SR
        bmi ck_2
        rep #$20
        jsr tm
        sec
        sbc T0
        cmp #50000
        sep #$20
        bcc ck_1
ck_2:   rep #$20
        jsr tm
        sec
        sbc T0
        sta LOG
        sta DV
        jsr rd
        sta LOG+2
        lda LPF
        cmp #262
        bne ck_p
        lda #C_KN_LO
        sta LO
        lda #C_KN_HI
        bra ck_3
ck_p:   lda #C_KP_LO
        sta LO
        lda #C_KP_HI
ck_3:   sta HI
        jsr div
        sta LOG+4
        ldy #$0160
        jsr pnum
        ldx #t_khz
        ldy #$016C
        jsr pstr
        lda #$4C43
        ldx #LOG
        ldy #$0006
        jsl xr_put
ck_9:
        lda #$0007                       ; right answers, and the time of each command
        jsl xr_stage
        stz BAD
        stz FBAD
        stz CI
vt_1:   ldx CI
        lda CHIP
        beq vt_9
        lda #16
        sta KCNT
        jsr tm
        sta T0
vt_2:   jsr vec
        dec KCNT
        bne vt_2
        jsr tm
        sec
        sbc T0
        ldx CI
        pha
        lda vt_tab,x
        sta LOG+32,x
        pla
        sta LOG+34,x
        lda BAD
        sta LOG+36,x
        txa
        clc
        adc #$0008
        sta CI
        cmp #C_VEND
        bcc vt_1
vt_9:   lda #$5456
        ldx #LOG+32
        ldy #C_VEND
        jsl xr_put
        jsr putbad
        ldx #t_ans
        ldy #$01C2
        jsr pstr
        lda BAD
        ora TMO
        ldy #$01E0
        jsr pok

        jsr ports

m_sram: lda #$000A                       ; how much save RAM there really is
        jsl xr_stage
        jsr sram
        lda CHIP
        beq m_end
        lda #$000B                       ; 20 seconds of everything
        jsl xr_stage
        jsr soak
m_end:  lda #$000C
        jsl xr_stage
        ldx TMO
        lda #$4F54
        jsl xr_word
        jsl xr_close
        bcs m_ns
        lda #$0400
        sta ATTR
        ldx #t_saved
        ldy #$0642
        jsr pstr
        ldx #t_saved2
        ldy #$0682
        bra m_w
m_ns:   lda #$0800
        sta ATTR
        ldx #t_nosave
        ldy #$0642
m_w:    jsr pstr
        stz ATTR
        ldx #t_again
        ldy #$06C2
        jsr pstr
        lda #$DEAD
        sta $1E00                        ; for the emulator tests
m_w1:   jsr waitf
        lda $4218
        and #$1000
        beq m_w1
        jml reset

putbad: lda FBAD
        beq pb_x
        lda #$4256
        ldx #LOG+16
        ldy #$000A
        jsl xr_put
pb_x:   rts

; one pass over the 64 examples of command CI
vec:    ldx CI
        lda vt_tab,x
        sta OP
        lda vt_tab+2,x
        and #$00FF
        sta NIN
        lda vt_tab+3,x
        and #$00FF
        sta NOUT
        lda vt_tab+4,x
        sta VP
        lda #64
        sta N1
vc_1:   lda CHIP
        beq vc_x
        lda OP
        jsr wr
        lda NIN
        sta N0
vc_2:   lda (VP)
        jsr wr
        inc VP
        inc VP
        dec N0
        bne vc_2
        lda NOUT
        sta N0
vc_3:   jsr rd
        cmp (VP)
        beq vc_4
        inc BAD
        ldx FBAD
        bne vc_4
        inc FBAD
        sta LOG+22                       ; the first wrong one
        lda (VP)
        sta LOG+24
        lda OP
        sta LOG+16
        lda VP
        sta LOG+18
        lda N0
        sta LOG+20
vc_4:   inc VP
        inc VP
        dec N0
        bne vc_3
        dec N1
        bne vc_1
vc_x:   rts

; ---------------------------------------------------------------- five ways to move words, both directions, 4 x 4096 words
ports:  lda #$0008
        jsl xr_stage
        ldx #$0000                       ; the words
        lda #$1D3B
        stz SUM
pt_1:   sta.l $7E3000,x
        pha
        clc
        adc SUM
        sta SUM
        pla
        asl a
        bcc pt_2
        eor #$1D87
pt_2:   clc
        adc #$3C6F
        inx
        inx
        cpx #$2000
        bcc pt_1
        ldx #t_port
        ldy #$0242
        jsr pstr
        stz MODE
pt_3:   lda MODE
        asl a
        asl a
        tax
        lda #$0003
        sta LOG+2,x
        lda #$0000
        sta LOG,x
        stz RES
        stz SRAMK
        lda CHIP
        bne pt_30
        brl pt_8
pt_30:  lda #$0004
        sta KCNT
pt_4:   ldx MODE
        cpx #$0005
        bcs pt_5
        lda #C_SINK
        bra pt_6
pt_5:   lda #C_SOURCE
pt_6:   jsr wr
        lda #4096
        jsr wr
        jsr wrdy
        lda MODE
        asl a
        tax
        sei
        jsr tm
        sta T0
        phb
        pea $7E7E
        plb
        plb
        jsr (pt_jmp,x)
        plb
        jsr tm
        sec
        sbc T0
        clc
        adc SRAMK
        sta SRAMK
        lda MODE
        cmp #$0005
        bcs pt_7
        jsr rd
        cmp SUM
        beq pt_70
        bra pt_71
pt_7:   ldx #$0000                       ; 4096, 4095 ... 1
        lda #4096
pt_72:  cmp.l $7E6000,x
        bne pt_71
        inx
        inx
        dec a
        bne pt_72
        bra pt_70
pt_71:  lda #$0001
        sta RES
        jsr resync
        bcc pt_73
        lda #$0002
        sta RES
pt_73:  bra pt_74
pt_70:  dec KCNT
        bne pt_4
pt_74:  lda MODE
        asl a
        asl a
        tax
        lda SRAMK
        sta LOG,x
        lda RES
        sta LOG+2,x
pt_8:   jsr showp
        inc MODE
        lda MODE
        cmp #$000A
        bcs pt_9
        brl pt_3
pt_9:   lda #$4D50
        ldx #LOG
        ldy #40
        jsl xr_put
        rts
pt_jmp: dw pw1,pw2,pw3,pw4,pw5,pr1,pr2,pr3,pr4,pr5

; row 10 + mode: name, KB per second of writing and of reading, colour says whether it worked
showp:  lda MODE
        cmp #$0005
        bcc sh_1
        sbc #$0005
sh_1:   xba
        lsr a
        lsr a                            ; * 64
        clc
        adc #$0282
        tay
        lda MODE
        cmp #$0005
        bcs sh_2
        asl a
        tax
        lda pt_name,x
        tax
        phy
        jsr pstr
        ply
        tya
        clc
        adc #$001E
        bra sh_3
sh_2:   tya
        clc
        adc #$002C
sh_3:   tay
        lda #$0800
        ldx RES
        bne sh_4
        lda #$0400
sh_4:   sta ATTR
        lda CHIP
        ora RES
        beq sh_5
        lda RES
        bne sh_5
        lda SRAMK
        sta DV
        lda #C_KB_LO
        sta LO
        lda #C_KB_HI
        sta HI
        phy
        jsr div
        ply
        jsr pnum
        stz ATTR
        rts
sh_5:   lda #$0800                       ; red only if a way fails that must work
        sta ATTR
        ldx #t_fail
        lda MODE
        cmp #$0002
        bcc sh_6
        cmp #$0005
        bcc sh_7
        cmp #$0007
        bcc sh_6
sh_7:   lda CHIP
        beq sh_6
        lda #$0C00
        sta ATTR
        ldx #t_no
sh_6:
        iny
        iny
        jsr pstr
        stz ATTR
        rts

pw1:    ldx #$0000                       ; wait, one byte at a time
p1_1:   sep #$20
p1_2:   lda.l XR_SR
        bpl p1_2t
        lda BUF,x
        sta.l XR_DR
        lda BUF+1,x
        sta.l XR_DR
        rep #$20
        inx
        inx
        cpx #$2000
        bcc p1_1
        rts
.m8
p1_2t:  ldy #$2000
p1_3:   lda.l XR_SR
        bmi p1_2
        dey
        bne p1_3
        rep #$20
        rts
pw2:    ldx #$0000                       ; wait, whole words
p2_0:   ldy #$2000
p2_1:   lda.l XR_SR
        and #$0080
        bne p2_2
        dey
        bne p2_1
        rts
p2_2:   lda BUF,x
        sta.l XR_DR
        inx
        inx
        cpx #$2000
        bcc p2_0
        rts
pw3:    ldx #$0000                       ; whole words, no waiting
q3_1:
        lda BUF+0,x
        sta.l XR_DR
        lda BUF+2,x
        sta.l XR_DR
        lda BUF+4,x
        sta.l XR_DR
        lda BUF+6,x
        sta.l XR_DR
        lda BUF+8,x
        sta.l XR_DR
        lda BUF+10,x
        sta.l XR_DR
        lda BUF+12,x
        sta.l XR_DR
        lda BUF+14,x
        sta.l XR_DR
        txa
        clc
        adc #$0010
        tax
        cpx #$2000
        bcc q3_1
        rts
pw4:    ldx #$0000                       ; the same through the fast banks
q4_1:
        lda BUF+0,x
        sta.l FDR
        lda BUF+2,x
        sta.l FDR
        lda BUF+4,x
        sta.l FDR
        lda BUF+6,x
        sta.l FDR
        lda BUF+8,x
        sta.l FDR
        lda BUF+10,x
        sta.l FDR
        lda BUF+12,x
        sta.l FDR
        lda BUF+14,x
        sta.l FDR
        txa
        clc
        adc #$0010
        tax
        cpx #$2000
        bcc q4_1
        rts
dmaset: phk
        plb
        sep #$20
        stz $2181
        sta $2182
        stz $2183
        lda #$80
        sta $4311
        lda #$30
        sta $4314
        rep #$20
        lda #XR_DR
        sta $4312
        lda #$2000
        sta $4315
        rts
pw5:    lda #$0030                       ; by DMA, work RAM through $2180
        jsr dmaset
        sep #$20
        lda #$88
        sta $4310
        lda #$02
        sta $420B
        rep #$20
        rts
pr5:    lda #$0060
        jsr dmaset
        sep #$20
        lda #$08
        sta $4310
        lda #$02
        sta $420B
        rep #$20
        rts
pr1:    ldx #$0000
r1_1:   sep #$20
r1_2:   lda.l XR_SR
        bpl r1_2t
        lda.l XR_DR
        sta RBUF,x
        lda.l XR_DR
        sta RBUF+1,x
        rep #$20
        inx
        inx
        cpx #$2000
        bcc r1_1
        rts
.m8
r1_2t:  ldy #$2000
r1_3:   lda.l XR_SR
        bmi r1_2
        dey
        bne r1_3
        rep #$20
        rts
pr2:    ldx #$0000
r2_0:   ldy #$2000
r2_1:   lda.l XR_SR
        and #$0080
        bne r2_2
        dey
        bne r2_1
        rts
r2_2:   lda.l XR_DR
        sta RBUF,x
        inx
        inx
        cpx #$2000
        bcc r2_0
        rts
pr3:    ldx #$0000
r3_1:
        lda.l XR_DR
        sta RBUF+0,x
        lda.l XR_DR
        sta RBUF+2,x
        lda.l XR_DR
        sta RBUF+4,x
        lda.l XR_DR
        sta RBUF+6,x
        lda.l XR_DR
        sta RBUF+8,x
        lda.l XR_DR
        sta RBUF+10,x
        lda.l XR_DR
        sta RBUF+12,x
        lda.l XR_DR
        sta RBUF+14,x
        txa
        clc
        adc #$0010
        tax
        cpx #$2000
        bcc r3_1
        rts
pr4:    ldx #$0000
r4_1:
        lda.l FDR
        sta RBUF+0,x
        lda.l FDR
        sta RBUF+2,x
        lda.l FDR
        sta RBUF+4,x
        lda.l FDR
        sta RBUF+6,x
        lda.l FDR
        sta RBUF+8,x
        lda.l FDR
        sta RBUF+10,x
        lda.l FDR
        sta RBUF+12,x
        lda.l FDR
        sta RBUF+14,x
        txa
        clc
        adc #$0010
        tax
        cpx #$2000
        bcc r4_1
        rts

; ---------------------------------------------------------------- save RAM: 128 KB asked for, banks $70-$73. The first 8 KB hold the log
sram:   ldx #t_sram
        ldy #$0402
        jsr pstr
        lda NOSAVE
        beq sr_0
        ldy #$0420
        jsr pok
        rts
sr_0:   ldx #$1FFE                       ; the log goes to a safe place first
sr_1:   lda.l XR_BASE,x
        sta.l $7E8000,x
        dex
        dex
        bpl sr_1
; 16 half banks, $70:0000 to $77:8000. Mark each, the first one last; those that keep their own mark are real, the others are copies
        lda #$000F
        sta BK
sr_2:   jsr sblock
        lda.l BKL
        ora #$A500
        sta $7FF0,x
        phk
        plb
        dec BK
        bpl sr_2
        stz BK
        stz N1
sr_3:   jsr sblock
        lda.l BKL
        ora #$A500
        eor $7FF0,x
        phk
        plb
        cmp #$0001                       ; carry clear when equal
        lda #$0000
        rol a
        eor #$0001
        ldx BK
        beq sr_5
sr_4:   asl a
        dex
        bne sr_4
sr_5:   ora N1
        sta N1
        inc BK
        lda BK
        cmp #$0010
        bcc sr_3
        lda N1
        sta LOG
        stz SRAMK
        stz MODE                         ; first fill all of them, then compare
sr_6:   stz BK
sr_7:   lda BK
        asl a
        tax
        lda bits,x
        and N1
        beq sr_12
        jsr sblock
        lda.l BKL
        xba
        ora #$0013
        sta P0
        ldy #$4000
        lda MODE
        bne sr_9
sr_8:   txa
        eor P0
        sta $0000,x
        inx
        inx
        dey
        bne sr_8
        bra sr_11
sr_9:   txa
        eor P0
        cmp $0000,x
        bne sr_11
        inx
        inx
        dey
        tya
        and #$01FF
        bne sr_9
        inc SRAMK
        cpy #$0000
        bne sr_9
sr_11:  phk
        plb
sr_12:  inc BK
        lda BK
        cmp #$0010
        bcc sr_7
        inc MODE
        lda MODE
        cmp #$0002
        bcc sr_6
        ldx #$1FFE
sr_13:  lda.l $7E8000,x
        sta.l XR_BASE,x
        dex
        dex
        bpl sr_13
        lda SRAMK
        sta LOG+2
        lda #$5253
        ldx #LOG
        ldy #$0004
        jsl xr_put
        lda SRAMK
        ldy #$0420
        jsr pnum
        ldx #t_kb
        ldy #$042C
        jmp pstr
; DB and X = the start of half bank BK
sblock: lda BK
        lsr a
        ora #$0070
        sep #$20
        pha
        plb
        rep #$20
        ldx #$0000
        bcc sb_x
        ldx #$8000
sb_x:   rts
bits:   dw 1,2,4,8,16,32,64,128,256,512,1024,2048,4096,8192,16384,32768

; ---------------------------------------------------------------- all commands for 20 seconds
soak:   ldx #t_soak
        ldy #$0442
        jsr pstr
        stz KCNT
        stz BAD
        stz FBAD
        lda LPF
        cmp #262
        beq sk_n
        lda #1000
        bra sk_0
sk_n:   lda #1200
sk_0:   clc
        adc FR
        sta TLIM
sk_1:   stz CI
sk_2:   jsr vec
        lda CI
        clc
        adc #$0008
        sta CI
        cmp #C_VEND
        bcc sk_2
        inc KCNT
        lda KCNT
        ldy #$0460
        jsr pnum
        lda CHIP
        beq sk_3
        lda FR
        sec
        sbc TLIM
        bmi sk_1
sk_3:   lda KCNT
        sta LOG
        lda BAD
        sta LOG+2
        lda TMO
        sta LOG+4
        lda #$4B53
        ldx #LOG
        ldy #$0006
        jsl xr_put
        jsr putbad
        lda BAD
        ora TMO
        ldy #$046C
        jmp pok
