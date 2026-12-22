"""65816 source of the Doom DSP-X engine. source(sym) returns the text for snes/patchasm.py."""
import bake as bk
import engine_cpu, engine_things, engine_sound
from bake import W, H

import os
SAFE = os.environ.get("DOOM_FAST") != "1"            # True: wait for the chip before every single word (for a chip slower than expected)
VIEW_TOP, VIEW_LINES = 24, H * 2
L_BLANK, L_ON, L_STAT = 206, VIEW_TOP - 1, VIEW_TOP + VIEW_LINES + 1

EQU = """
; ---- direct page
T0 = $00
T1 = $02
T2 = $04
T3 = $06
T4 = $08
T5 = $0A
T6 = $0C
T7 = $0E
PP = $10
DIRM = $14
EYE16 = $16
VXQ = $18
VYQ = $1A
CS = $1C
SN = $1E
VANG = $20
FBCUR = $22
PRB = $26
KINDV = $28
WY = $2A
WSP = $2C
MA = $30
MB = $32
MR = $34
MS = $38
HZERO = $40
HFC = $42
HFF = $44
HBC = $46
HBF = $48
FC = $4A
FF = $4C
BC = $4E
BF = $50
RCS = $52
RFS = $54
BX1 = $56
BX2 = $58
BY1 = $5A
BY2 = $5C
TFL = $5E
TCE = $60
NX = $62
NY = $64
LNX = $66
BLN = $68
C0 = $6A
C1 = $6C
; ---- low RAM
SECT = $0200
PX = $0900
PXF = $0902
PY = $0904
PYF = $0906
PFLOOR = $0908
EYEZ = $090A
PANG = $090C
MOMX = $090E
MOMY = $0910
PSS = $0912
PSEC = $0914
JOY = $0916
JOYR = $0AC0                ; joypad of the last 16 screen frames
JOYOLD = $0918
JOYNEW = $091A
TURNT = $091C
CHIP = $091E
STATE = $0920
READY = $0922
UPSRC = $0924
VBL = $0926
PICS = $0928
LASTV = $092A
BEAT = $092C
FBNEXT = $092E
NSRC = $0930
NBASE = $0932
NBU = $0934
NBL = $0935
JV = $0936
OPCS = $093A
TICKS = $093C
WAITS = $093E
DVEL = $0940
HOLES = $0942
NOCLIP = $0944
BOB = $0946
BOBT = $0948
THIN = $0960
WSTK = $0A00
"""


def msgs():
    """One routine per combination of pieces: 1 ceiling, 2 upper or whole wall, 4 lower wall, 8 floor, 64 all in one run.
    The chip may still be working on the next piece, so each one is polled for and started at once."""
    o, tab = [], {}
    for f in list(range(1, 16)) + [64 | k for k in range(8, 12)]:
        up, low, so = f & 3, f & 12, f & 64
        if up and low and not so: continue
        lab = tab[f] = f"m_{f}"
        o.append(f"{lab}:\n  @safe\n  lda $6000\n  sta $2181")
        ps = [(1, 0x10, 2), (2, 0x20, 4), (4, 0x40, 16), (8, 0x60, 64)]
        for i, (bit, ch, fire) in enumerate(p for p in ps if f & p[0]):
            o.append("  @poll")
            o.append(f"  lda $6000\n  sta.b ${ch + 2:02X}\n  @safe\n  lda $6000\n  sta.b ${ch + 5:02X}\n  ldy #${fire:02X}\n  sty $420B")
        o.append("  jmp mloop")
    tab[0] = "m_end"; tab[16] = "m_nearu"; tab[32] = "m_nearl"; tab[48] = "m_closed"
    t = ["mtab:"] + [f"  dw {tab.get(f, 'm_bad')}" for f in range(128)]
    return "\n".join(o + t) + "\n"


def upload():
    o = []
    for c in range(W):
        o.append(f"  ldx #${(c >> 3) << 10 | (c & 7) << 7:04X}\n  stx $2116\n  sta.b $75\n  sty $420B")
    return "\n".join(o)


def matsend(ofs, bank, var):
    at = lambda k: f"lda.l SEGA+{ofs + k},x\n  sta $6000\n  @safe"
    return f"""  {at(0)}
  lda.l SEGA+{ofs + 20},x
  tay
  lda $0000,y
  clc
  adc.l SEGA+{ofs + 2},x
  sec
  sbc.b EYE16
  sta $6000
  @safe
  {at(4)}
  {at(6)}
  {at(8)}
  {at(10)}
  {at(12)}
  {at(14)}
  {at(16)}
  lda.l SEGA+{ofs + 18},x
  sep #$20
  sta ${bank:04X}
  sta {var}
  rep #$20
"""


CODE = """
org $808000
; ================================================================ start
v_rti: rti
v_reset: sei
  clc
  xce
  jml.l start
start: rep #$38
  ldx #$1FFF
  txs
  lda #$0000
  tcd
  sep #$20
  lda #$80
  pha
  plb
  sta $2100
  stz $4200
  lda #$01
  sta $420D
  stz $420C
  stz $420B
; clear work RAM
  rep #$20
  ldx #$1FFD
clr: stz $0000,x
  dex
  dex
  bpl clr
  stz $2181
  ldx #zero
  stx $4302
  ldx #$8008
  stx $4300
  sep #$20
  stz $2183
  lda #$80
  sta $4304
  ldx #$0000
  stx $4305
  lda #$01
  sta $420B
  sta $2183
  stz $4305
  sta $420B
  stz $2183
; magnified-wall code to bank $7F
  lda #$01
  sta $2183
  ldx #$0000
  stx $2181
  ldx #NEARROMW
  stx $4302
  lda #^NEARROM
  sta $4304
  ldx #$8000
  stx $4300
  ldx #NEARLEN
  stx $4305
  lda #$01
  sta $420B
  stz $2183
; video
  ldx #$0033
vr: stz $2101,x
  dex
  bpl vr
  stz $210D
  stz $210D
  stz $210E
  stz $210E
  lda #$80
  sta $2115
  ldx #$0000
  stx $2116
  ldx #$1809
  stx $4300
  ldx #zero
  stx $4302
  lda #$80
  sta $4304
  ldx #$0000
  stx $4305
  lda #$01
  sta $420B
  rep #$20
  jsr init_sound
  sep #$20
  jsr init_video
  jsr init_chip
  jsr init_level
; channels for the picture
  ldx #$0060
chs: lda #$00
  sta $4300,x
  lda #$80
  sta $4301,x
  rep #$20
  txa
  sec
  sbc #$0010
  tax
  sep #$20
  bne chs
  lda #^RAMPS
  sta $4364
  lda #$7E
  sta $4374
  ldx #$1900
  stx $4370
  lda #$5C
  sta JV
  lda #$7F
  sta JV+3
  rep #$20
  lda #$4000
  sta FBNEXT
  sep #$20
  lda #<L_BLANK
  sta $4209
  stz $420A
  lda $4211
  lda #$21
  sta $4200
  cli
  rep #$20
  jmp main
zero: dw $0000

; ================================================================ interrupt: three points down the screen
v_irq: jml.l irq
irq: rep #$38
  pha
  phx
  phy
  phb
  phd
  lda #$4300
  tcd
  sep #$20
  lda #$80
  pha
  plb
  lda $4211
  ldx STATE
  jmp (irqt,x)
irqt: dw irq_blank,irq_on,irq_stat
irq_out: .m8
  rep #$20
  pld
  plb
  ply
  plx
  pla
  rti

irq_blank: .m8
  lda #$80
  sta $2100
  lda #<L_ON
  sta $4209
  rep #$20
  inc VBL
  inc BEAT
  lda #$0002
  sta STATE
  lda READY
  beq iq_noup
  lda UPSRC
  sta.b $72
  stz.b $75
  lda PICS
  inc a
  sta PICS
  stz READY
  sep #$20
  lda #$8C
  sta $2115
  ldy #$0080
  lda #<H
{UPLOAD}
iq_noup: sep #$20
  jsr irq_vram
  jmp irq_out

irq_on: .m8
  lda #$07
  sta $2105
  lda #$11
  sta $212C
  lda #$0F
  sta $2100
  lda #<L_STAT
  sta $4209
  ldx #$0004
  stx STATE
  rep #$20
  lda BEAT                 ; a picture that never ends: the chip stopped
  cmp #$0078
  bcs iq_dead
  sep #$20
iq_joy: lda $4212
  lsr
  bcs iq_joy
  lda VBL                  ; keep it by frame: a slow picture still gets every tap at its own time
  and #$0F
  asl
  rep #$20
  and #$00FF
  tax
  lda $4218
  sta JOYR,x
  sep #$20
  jmp irq_out
iq_dead: .m16
  stz BEAT
  lda CHIP
  beq iq_nd2
  stz CHIP
  ldx #$1FFF
  txs
  lda #$0000
  tcd
  cli
  jmp main
iq_nd2: sep #$20
  jmp irq_out

irq_stat: .m8
  jsr status_mode
  jsr snd_irq
  lda #<L_BLANK
  sta $4209
  ldx #$0000
  stx STATE
  jmp irq_out

{VIDEO}

; ================================================================ chip
init_chip: rep #$20
  .m16
  stz CHIP
  ldy #$0000
ic_w: bit $7000
  bmi ic_1
  iny
  bne ic_w
  bra ic_no
ic_1: stz $6000
  jsr ic_word
  cmp #DSPX_SIG
  bne ic_no
  jsr ic_word
  cmp #DSPX_ID
  bne ic_no
  lda #$0001
  sta CHIP
ic_no: sep #$20
  rts
ic_word: .m16
  ldy #$0000
ic_v: bit $7000
  bmi ic_2
  iny
  bne ic_v
  lda #$0000
  rts
ic_2: lda $6000
  rts

; ================================================================ main loop
main: .m16
.x16
  stz BEAT
  lda VBL
  sec
  sbc LASTV
  lsr
  beq mn_draw              ; a tick is two screen frames
  cmp #$0007
  bcc mn_t
  lda VBL
  sta LASTV
  lda #$0006
  bra mn_u
mn_t: pha
  asl
  clc
  adc LASTV
  sta LASTV
  pla
mn_u: sta TICKS
mn_tk: jsr tick
  dec TICKS
  bne mn_tk
mn_draw: jsr draw
  jsr draw_things
  jsr draw_gun
  jsr hud
mn_w: inc WAITS
  lda READY
  bne mn_w
  lda FBNEXT
  sta UPSRC
  eor #$6000
  sta FBNEXT
  inc READY
  bra main

; ================================================================ one picture
draw: .m16
  lda FBNEXT
  sta.b FBCUR
  stz HOLES
  lda PXF                  ; eye position in quarter units
  sta.b T0
  lda PX
  asl.b T0
  rol
  asl.b T0
  rol
  sta.b VXQ
  lda PYF
  sta.b T0
  lda PY
  asl.b T0
  rol
  asl.b T0
  rol
  sta.b VYQ
  lda EYEZ
  asl
  asl
  asl
  asl
  sta.b EYE16
  lda PANG
  sta.b VANG
  jsr sincos
  lda.b CS
  jsr to8
  sta.b CS8
  lda.b SN
  jsr to8
  sta.b SN8
  stz VSN
  stz CLP
  stz TARGET
  lda.b VANG               ; which sixteenth of a turn
  xba
  lsr
  lsr
  lsr
  and #$001E
  tax
  lda.l bits,x
  sta.b DIRM
  jsr find_ss
  sta PSS
  lda CHIP
  bne dr_chip
  jmp draw_cpu
dr_chip:
  @poll
  lda #$0001
  sta $6000
  @poll
  lda.b VXQ
  sta $6000
  @safe
  lda.b VYQ
  sta $6000
  @safe
  lda.b CS
  sta $6000
  @safe
  lda.b SN
  sta $6000
  @safe
  lda.b VANG
  sta $6000
  @safe
  lda.b FBCUR
  sta $6000
  @safe
  lda #SKYW
  sta $6000
  @safe
  lda #W
  sta $6000
  jsr set_prog
  ldy #$0000
  bra wnext

set_prog: .m16
  lda PSS                  ; subsector * 2 -> * 3
  lsr
  clc
  adc PSS
  tax
  lda.l PROGPTR,x
  sta.b PP
  lda.l PROGPTR+1,x
  sta.b PP+1
  stz.b WSP
  rts

; ---- the list of walls
wsub: and #$3FFF           ; a subsector: things in it are drawn later, clipped with what is open now
  tax
  lda SSH,x
  beq wsub2
  sty.b WY
  jsr things_in
  ldy.b WY
wsub2: iny
  iny
  bra wnext2
wspec: cmp #$C000
  bcc wsub
  cmp #$FFFF
  beq wret
  jsr wnode
  bra wnext
wret: ldx.b WSP
  beq wdone
  dex
  dex
  stx.b WSP
  ldy WSTK,x
  bra wnext
wback: ldy.b WY
  bra wnext
wnext2: iny
  iny
wnext: lda [PP],y
  bmi wspec
  tax
  iny
  iny
  lda [PP],y
  iny
  iny
  and.b DIRM
  beq wnext
  sty.b WY
  @poll
  lda #$0002
  sta $6000
  @safe
  lda.l SEGR,x
  sta $6000
  @safe
  lda.l SEGR+2,x
  sta $6000
  @safe
  lda.l SEGR+4,x
  sta $6000
  @safe
  lda.l SEGR+6,x
  sta $6000
  @safe
  lda.l SEGR+8,x
  sta $6000
  @safe
  lda.l SEGR+10,x
  sta $6000
  @safe
  lda.l SEGR+12,x
  sta $6000
  lda.l SEGR+14,x
  sta.b PRB
  @poll
  lda $6000
  beq wback
  jsr heights
  @poll
  lda.b KINDV
  sta $6000
  @safe
  lda.b FC
  sta $6000
  @safe
  lda.b FF
  sta $6000
  @safe
  lda.b RCS
  sta $6000
  @safe
  lda.b RFS
  sta $6000
  lda.b KINDV
  lsr
  bcc ws_solid
  @poll
  lda.b BC
  sta $6000
  @safe
  lda.b BF
  sta $6000
ws_solid: ldx.b PRB
  sep #$20
  .m8
  lda #^RAMPS
  xba
  lda.b KINDV
  bit #$02
  beq ws_ns
  lda #^SKY
  bra ws_cb
ws_ns: xba
ws_cb: sta $4314
  rep #$20
  .m16
  lda.b KINDV
  bit #$0004
  beq ws_nou
  @poll
{MATU}
ws_nou: lda.b KINDV
  bit #$0008
  beq ws_nol
  @poll
{MATL}
ws_nol: lda #$4300
  tcd
  sep #$10
  .x8
  bra mloop
wdone: jmp holes

; ---- the chip names pieces, DMA copies them
mloop: @poll
  lda $6000
  tax
  jmp (mtab,x)
m_bad: bra m_bad
m_end: rep #$10
  .x16
  lda #$0000
  tcd
  jmp wback
  .x8
m_closed: rep #$10
  .x16
  lda #$0000
  tcd
  rts
  .x8
m_nearu: rep #$10
  .x16
  lda NBU
  bra nr_go
  .x8
m_nearl: rep #$10
  .x16
  lda NBL
nr_go: sta OPCS
  @safe
  lda $6000
  sta $2181
  @poll
  lda $6000
  sta NSRC
  @safe
  lda $6000
  asl
  tax
  lda.l neark-2,x
  sta NBASE
  @safe
  lda $6000
  sta JV+1
  asl
  asl
  clc
  adc JV+1
  adc NBASE
  sta JV+1
  @safe
  lda $6000
  pha
  asl
  asl
  clc
  adc 1,s
  adc NBASE
  plx
  tax
  sep #$20
  .m8
  lda.l $7F0000,x
  pha
  lda #$6B
  sta.l $7F0000,x
  phx
  ldy NSRC
  lda OPCS
  pha
  plb
  pea $2100
  pld
  jsl.l JV
  pea $4300
  pld
  lda #$80
  pha
  plb
  plx
  pla
  sta.l $7F0000,x
  rep #$20
  .m16
  sep #$10
  .x8
  jmp mloop
  .x16
{NEARK}
  .m16
  .x8
{MSGS}
  .x16

; ---- heights of the wall in PRB, relative to the eye, and its floor and ceiling colours
heights: .m16
  ldx.b PRB
  lda.l SEGA,x
  tay
  lda SECT,y
  sta.b HFF
  sec
  sbc.b EYE16
  sta.b FF
  lda SECT+2,y
  sta.b HFC
  sec
  sbc.b EYE16
  sta.b FC
  lda SECT+4,y
  sta.b RCS
  lda SECT+6,y
  sta.b RFS
  lda.l SEGA+4,x
  sta.b KINDV
  lsr
  bcc hg_ramp
  lda.l SEGA+2,x
  tay
  lda SECT,y
  sta.b HBF
  sec
  sbc.b EYE16
  sta.b BF
  lda SECT+2,y
  sta.b HBC
  sec
  sbc.b EYE16
  sta.b BC
  lda.l SEGA+6,x
  beq hg_ramp
  lsr
  bcc hg_nsky
  ldy.b BC
  sty.b FC
hg_nsky: lsr
  bcc hg_up
  tay
  lda.b FC
  sec
  sbc.b BC
  bmi hg_u2
  lda.b BC
  sta.b FC
hg_u2: tya
hg_up: lsr
  bcc hg_ramp
  lda.b FF
  sec
  sbc.b BF
  bpl hg_ramp
  lda.b BF
  sta.b FF
hg_ramp: lda.b FC
  bpl hg_1
  eor #$FFFF
  inc a
hg_1: cmp #$2000
  bcc hg_2
  lda #$1FF0
hg_2: lsr
  lsr
  lsr
  and #$FFFE
  tax
  lda.l HTAB,x
  clc
  adc.b RCS
  sta.b RCS
  lda.b FF
  bpl hg_3
  eor #$FFFF
  inc a
hg_3: cmp #$2000
  bcc hg_4
  lda #$1FF0
hg_4: lsr
  lsr
  lsr
  and #$FFFE
  tax
  lda.l HTAB,x
  clc
  adc.b RFS
  sta.b RFS
  rts

; ---- a dividing line that cuts the player's area: which side first?
wnode: .m16
  asl
  asl
  asl
  and #$FFF0               ; $C000 + n * 2 -> n * 16 (the top bits fall off)
  tax
  iny
  iny
  sty.b WY
  jsr side
  ldy.b WY
  asl                      ; the sign, whatever Y did to the flags
  bcs wn_back
; right side first: A, then B, then on
  ldx.b WSP
  lda [PP],y
  sta WSTK+2,x             ; B is next off the stack
  iny
  iny
  lda [PP],y
  sta WSTK,x
  iny
  iny
  bra wn_out
wn_back: ldx.b WSP
  lda [PP],y
  sta.b T0
  iny
  iny
  lda [PP],y
  sta WSTK,x
  iny
  iny
  tya
  sta WSTK+2,x
  ldy.b T0
wn_out: inx
  inx
  inx
  inx
  stx.b WSP
  rts

; ---- columns nothing closed: rare slivers between stored views
holes: .m16
  @poll
  lda #$0003
  sta $6000
  @poll
  stz $6000
  @poll
  lda #W
  sta $6000
  lda.b FBCUR
  sta.b T1
  ldx #W
hl_l: @poll
  lda $6000
  beq hl_n
  inc HOLES
  sta.b T0
  xba
  and #$00FF
  clc
  adc.b T1
  sta $2181
  lda.b T0
  and #$00FF
  sta.b T2
  lda.b T0
  xba
  and #$00FF
  eor #$FFFF
  sec
  adc.b T2
  tay
  sep #$20
hl_p: stz $2180
  dey
  bne hl_p
  rep #$20
hl_n: lda.b T1
  clc
  adc #H
  sta.b T1
  dex
  bne hl_l
  rts

; ================================================================ arithmetic
; sine and cosine of the angle in A -> SN, CS
sincos: .m16
  lsr
  lsr
  lsr
  lsr
  and #$0FFE
  tax
  lda.l SINE,x
  sta.b SN
  lda.l COSINE,x
  sta.b CS
  rts

; MA * MB, no signs, 32 bits in MR
umul: .m16
  sep #$20
  .m8
  lda.b MA
  sta $4202
  lda.b MB
  sta $4203
  lda.b MB+1
  nop
  nop
  ldx $4216
  stx.b MR
  sta $4203
  lda.b MA+1
  nop
  nop
  ldx $4216
  stx.b MR+2
  sta $4202
  lda.b MB
  sta $4203
  rep #$20
  .m16
  lda.b MR+1
  and #$00FF
  clc
  adc.b MR+2
  sta.b MS                 ; middle sum, carry kept
  lda #$0000
  rol
  sta.b MS+2
  lda $4216
  clc
  adc.b MS
  sta.b MS
  bcc um_1
  inc.b MS+2
um_1: sep #$20
  .m8
  lda.b MB+1
  sta $4203
  lda.b MS
  sta.b MR+1
  rep #$20
  .m16
  lda.b MS+1
  clc
  adc $4216
  sta.b MR+2
  rts

; A * Y, Y a fraction where 32767 is 1: result in A, signed
smulh: .m16
  sty.b MB
  sta.b MA
  eor.b MB
  pha
  lda.b MA
  bpl sm_1
  eor #$FFFF
  inc a
  sta.b MA
sm_1: lda.b MB
  bpl sm_2
  eor #$FFFF
  inc a
  sta.b MB
sm_2: jsr umul
  asl.b MR
  rol.b MR+2
  plx
  bmi sm_n
  lda.b MR+2
  rts
sm_n: lda #$0000
  sec
  sbc.b MR
  lda #$0000
  sbc.b MR+2
  rts

; which side of dividing line X is the eye on? result >= 0: right
side: .m16
  lda.l NODES+4,x
  beq sd_vert
  lda.l NODES+6,x
  beq sd_hor
  lda.b VXQ
  sec
  sbc.l NODES,x
  phx
  pha
  lda.l NODES+6,x
  tay
  pla
  jsr smulh
  sta.b T4
  plx
  lda.b VYQ
  sec
  sbc.l NODES+2,x
  pha
  lda.l NODES+4,x
  tay
  pla
  jsr smulh
  eor #$FFFF
  sec
  adc.b T4
  rts
sd_vert: lda.b VXQ
  sec
  sbc.l NODES,x
  sta.b T4
  lda.l NODES+6,x
  bmi sd_neg
  lda.b T4
  rts
sd_hor: lda.b VYQ
  sec
  sbc.l NODES+2,x
  sta.b T4
  lda.l NODES+4,x
  bpl sd_neg
  lda.b T4
  rts
sd_neg: lda #$0000
  sec
  sbc.b T4
  rts

; subsector * 2 that holds VXQ, VYQ
find_ss: .m16
  ldx #ROOT
fs_l: phx
  jsr side
  plx
  cmp #$0000
  bmi fs_b
  lda.l NODES+8,x
  bra fs_t
fs_b: lda.l NODES+10,x
fs_t: tax
  bpl fs_l
  and #$7FFF
  rts
bits: dw $0001,$0002,$0004,$0008,$0010,$0020,$0040,$0080,$0100,$0200,$0400,$0800,$1000,$2000,$4000,$8000

{GAME}
{THINGS}
{SOUND}
{CPU}
endcode: db 0
"""

VIDEO = """
; ---- picture set-up
init_video: .m8
  lda #$80
  sta $2115
; tile map: 14 x 9 tiles of the picture, the rest an empty tile
  ldx #$0000
  stx $2116
  stz $2115
  ldy #$4000
  lda #$FF
iv_f: sta $2118
  dey
  bne iv_f
  ldx #$0000
iv_r: rep #$20
  .m16
  txa
  xba
  lsr                      ; row * 128
  sta $2116
  sep #$20
  .m8
  txa
  ldy #<WT
iv_c: sta $2118
  clc
  adc #$10
  dey
  bne iv_c
  inx
  cpx #<HT
  bne iv_r
; palette
  stz $2121
  ldx #$2200
  stx $4300
  ldx #PALW
  stx $4302
  lda #^PALETTE
  sta $4304
  ldx #$0200
  stx $4305
  lda #$01
  sta $420B
  lda #$80                 ; outside the map: nothing
  sta $211A
  stz $211B
  stz $211C
  stz $211D
  stz $211E
  lda #$80
  sta $211B
  stz $211B
  sta $211E
  stz $211E
  stz $211F
  stz $211F
  stz $2120
  stz $2120
  lda #<HOFS
  sta $210D
  lda #>HOFS
  sta $210D
  lda #<VOFS
  sta $210E
  lda #>VOFS
  sta $210E
  jmp init_hud
""" + engine_things.VID + """
"""

GAME = """
; ================================================================ level
init_level: rep #$20
  .m16
  ldx #SECBYTES-2
il_s: lda.l SECROM,x
  sta SECT,x
  dex
  dex
  bpl il_s
  lda #STARTX
  sta PX
  lda #STARTY
  sta PY
  lda #STARTA
  sta PANG
  jsr locate
  lda SECT,y
  jsr sar4
  sta PFLOOR
  clc
  adc #$0029
  sta EYEZ
  stz MOMX
  stz MOMY
  stz DEAD
  stz KILLS
  stz ARMOR
  stz SHELLS
  stz WEAP
  stz HURTT
  stz MOVER
  lda #$0064
  sta HEALTH
  lda #$0032
  sta AMMO
  lda #$0001
  sta OWNED
  sta HDIRTY
  sta WTIC
  lda #W_PIST
  sta WST
  ldx #$009E
il_t: stz THIN,x
  dex
  dex
  bpl il_t
  jsr init_things
  sep #$20
  rts

sar4: .m16
  cmp #$8000
  ror
  cmp #$8000
  ror
  cmp #$8000
  ror
  cmp #$8000
  ror
  rts

; sector of PX, PY -> Y (offset in SECT), PSEC
locate: .m16
  jsr loc_p
  sty PSEC
  rts
loc_p: .m16
  lda PX
  sta.b NX
  lda PY
  sta.b NY
loc_n: lda.b NX
  asl
  asl
  sta.b VXQ
  lda.b NY
  asl
  asl
  sta.b VYQ
  jsr find_ss
  tax
  lda.l SSECSEC,x
  tay
  rts

; ================================================================ one game tick, 30 a second
tick: .m16
  lda JOY
  sta JOYOLD
  lda TICKS                ; the two screen frames this tick stands for
  asl
  sta JOY
  lda LASTV
  inc
  sec
  sbc JOY
  asl
  and #$001E
  tax
  lda JOYR,x
  sta JOY
  dex
  dex
  txa
  and #$001E
  tax
  lda JOYR,x
  ora JOY
  sta JOY
  eor JOYOLD
  and JOY
  ora JOYNEW
  sta JOYNEW
  lda DEAD
  beq tk_alive
  lda PFLOOR               ; dead: sink, and start again with a button
  clc
  adc #$0008
  cmp EYEZ
  bpl tk_d1
  dec EYEZ
  dec EYEZ
tk_d1: jsr thinkers
  jsr run_things
  lda JOYNEW
  stz JOYNEW
  bit #$8080
  beq tk_d2
  jmp init_again
tk_d2: rts
tk_alive: lda JOYNEW        ; START: music off and on
  bit #$1000
  beq tk_mus
  lda MUSON
  eor #$0001               ; $FF from the start -> $FE is "on again", see below
  sta MUSON
  and #$0001
  beq tk_moff
  lda #$00FE
  bra tk_mset
tk_moff: lda #$0100
tk_mset: jsr snd
tk_mus: lda JOYNEW
  and #$0040
  beq tk_a1
  sta JOYNEW2
tk_a1: .m16
; turn
  lda JOY
  bit #$0300
  bne tk_t
  stz TURNT
  bra tk_mv
tk_t: bit #$0030           ; L or R held: step sideways instead
  bne tk_mv
  inc TURNT
  ldx #$0180
  ldy TURNT
  cpy #$0006
  bcc tk_t1
  ldx #$05D5
tk_t1: stx.b T0
  bit #$0200
  bne tk_left
  lda PANG
  sec
  sbc.b T0
  sta PANG
  bra tk_mv
tk_left: lda PANG
  clc
  adc.b T0
  sta PANG
tk_mv: lda PANG
  jsr sincos
  stz.b T6                 ; push forward and sideways, 8.8
  stz.b T7
  lda #$021C
  ldx JOY
  sta.b T5
  txa
  bit #$4000               ; Y held: walk
  beq tk_run
  lsr.b T5
tk_run: bit #$0800
  beq tk_f1
  ldy.b T5
  sty.b T6
tk_f1: bit #$0400
  beq tk_f2
  lda #$0000
  sec
  sbc.b T5
  sta.b T6
  txa
tk_f2: bit #$0010
  beq tk_f3
  ldy.b T5
  sty.b T7
tk_f3: bit #$0020
  beq tk_f4
  lda #$0000
  sec
  sbc.b T5
  sta.b T7
tk_f4: lda.b T6            ; momentum += push * direction
  beq tk_s
  ldy.b CS
  jsr smulh
  clc
  adc MOMX
  sta MOMX
  lda.b T6
  ldy.b SN
  jsr smulh
  clc
  adc MOMY
  sta MOMY
tk_s: lda.b T7
  beq tk_go
  ldy.b SN
  jsr smulh
  clc
  adc MOMX
  sta MOMX
  lda.b T7
  ldy.b CS
  jsr smulh
  eor #$FFFF
  sec
  adc MOMY
  sta MOMY
tk_go: jsr move
  lda MOMX                 ; friction: * 0.89
  jsr damp
  sta MOMX
  lda MOMY
  jsr damp
  sta MOMY
; eye follows the floor
  lda PSEC
  tay
  lda PFLOOR
  clc
  adc #$0029
  sec
  sbc EYEZ
  beq tk_eye
  bmi tk_dn
  cmp #$0007
  bcc tk_es
  lda #$0006
  bra tk_es
tk_dn: cmp #$FFF6
  bcs tk_es
  lda #$FFF6
tk_es: clc
  adc EYEZ
  sta EYEZ
tk_eye: jsr thinkers
  jsr run_things
  jsr run_weapon
  lda JOYNEW
  bit #$0080               ; A: use
  beq tk_nu
  jsr use
tk_nu: stz JOYNEW
  rts

damp: .m16
  sta.b T0
  cmp #$8000
  ror
  cmp #$8000
  ror
  cmp #$8000
  ror
  sta.b T1
  cmp #$8000
  ror
  cmp #$8000
  ror
  cmp #$8000
  ror
  sec
  sbc.b T1
  clc
  adc.b T0
  sta.b T0
  clc
  adc #$0010
  cmp #$0020
  bcs dm_1
  stz.b T0
dm_1: lda.b T0
  rts

; ---- move by the momentum, sliding along what is in the way
move: .m16
  lda MOMX
  ora MOMY
  bne mv_1
  rts
mv_1: lda MOMX
  sta.b C0
  lda MOMY
  sta.b C1
  jsr try
  bcc mv_ok
  ldx.b BLN
  cpx #$FFFF
  beq mv_ax
  ldx.b BLN                ; blocked: keep only the part along the wall
  lda MOMX
  phx
  pha
  lda.l LINES+4,x
  tay
  pla
  jsr smulh
  sta.b T6
  plx
  phx
  lda.l LINES+6,x
  tay
  lda MOMY
  jsr smulh
  clc
  adc.b T6
  sta.b T6
  plx
  phx
  lda.l LINES+4,x
  tay
  lda.b T6
  jsr smulh
  sta.b C0
  plx
  lda.l LINES+6,x
  tay
  lda.b T6
  jsr smulh
  sta.b C1
  jsr try
  bcc mv_sl
mv_ax: lda MOMX           ; a corner: one axis at a time
  sta.b C0
  stz.b C1
  jsr try
  bcc mv_sl
  stz.b C0
  lda MOMY
  sta.b C1
  jsr try
  bcc mv_sl
  stz MOMX
  stz MOMY
  rts
mv_sl: lda.b C0
  sta MOMX
  lda.b C1
  sta MOMY
mv_ok: rts

; try the step C0, C1 (8.8). Carry set: blocked by line BLN. Otherwise the player is there.
try: .m16
  jsr step1
  lda PFLOOR
  asl
  asl
  asl
  asl
  sta CURFL
  lda #$0010
  jsr boxroom
  bcs tr_no
  jsr bump
  bcs tr_thing
tr_free: jsr loc_n
  sty PSEC
  lda.b TFL
  jsr sar4
  sta PFLOOR
  lda.b NX
  sta PX
  lda.b NY
  sta PY
  lda.b T2
  sta PXF
  lda.b T3
  sta PYF
  clc
  rts
tr_thing: lda #$FFFF
  sta.b BLN
tr_no: lda NOCLIP
  bne tr_free
  sec
  rts
; room for something A units to each side at NX, NY? Carry set: no.
boxroom: .m16
  sta.b T0
  asl
  sta.b T1
  lda.b NX
  sec
  sbc.b T0
  sta.b BX1
  clc
  adc.b T1
  sta.b BX2
  lda.b NY
  sec
  sbc.b T0
  sta.b BY1
  clc
  adc.b T1
  sta.b BY2
  jsr loc_n
  lda SECT,y
  sta.b TFL
  lda SECT+2,y
  sta.b TCE
  stx PSS2
  jsr lines
  bcs br_no
  lda.b TCE
  sec
  sbc.b TFL
  cmp #$0380
  bmi br_no
  clc
br_no: rts
; NX.T2, NY.T3 = position + step
step1: .m16
  lda.b C0
  xba
  and #$FF00
  clc
  adc PXF
  sta.b T2
  lda.b C0
  php
  xba
  and #$00FF
  plp
  bpl st_1
  ora #$FF00
st_1: adc PX
  sta.b NX
  lda.b C1
  xba
  and #$FF00
  clc
  adc PYF
  sta.b T3
  lda.b C1
  php
  xba
  and #$00FF
  plp
  bpl st_2
  ora #$FF00
st_2: adc PY
  sta.b NY
  rts

; every line in the blocks the box touches. Carry set: blocked.
lines: .m16
  lda.b BY1
  sta.b T4
  jsr ln_row
  bcs ln_x
  lda.b BY2
  sec
  sbc #BLKY
  and #$FF80
  sta.b T4
  lda.b BY1
  sec
  sbc #BLKY
  and #$FF80
  cmp.b T4
  beq ln_ok
  lda.b BY2
  sta.b T4
  jsr ln_row
  bcs ln_x
ln_ok: clc
ln_x: rts
ln_row: lda.b BX1
  jsr ln_blk
  bcs ln_x
  lda.b BX2
  sec
  sbc #BLKX
  and #$FF80
  sta.b T5
  lda.b BX1
  sec
  sbc #BLKX
  and #$FF80
  cmp.b T5
  beq ln_ok
  lda.b BX2
; block of x = A, y = T4
ln_blk: jsr blk
  bcs ln_ok
  tay
ln_l: lda $0000,y          ; data bank = block lists
  cmp #$FFFF
  bne ln_do
  phk
  plb
  clc
  rts
ln_do: tax
  iny
  iny
  lda.l LINES+8,x          ; box against box
  cmp.b BX2
  bpl ln_l
  lda.b BX1
  cmp.l LINES+10,x
  bpl ln_l
  lda.l LINES+12,x
  cmp.b BY2
  bpl ln_l
  lda.b BY1
  cmp.l LINES+14,x
  bpl ln_l
  phb
  phk
  plb
  phy
  phx
  jsr touch
  plx
  bcc ln_no
  stx.b LNX
  jsr hit
  bcc ln_no
  ply
  plb
  phk
  plb
  lda.b LNX
  sta.b BLN
  sec
  rts
ln_no: ply
  plb
  bra ln_l

; A = x, T4 = y -> A = list address, data bank set; carry set if off the map
blk: .m16
  sec
  sbc #BLKX
  bmi bl_out
  asl
  xba
  and #$00FF
  cmp #BLKW
  bcs bl_out
  sta.b T0
  lda.b T4
  sec
  sbc #BLKY
  bmi bl_out
  asl
  xba
  and #$00FF
  cmp #BLKH
  bcs bl_out
  sep #$20
  sta $4202
  lda #<BLKW
  sta $4203
  rep #$20
  lda.b T0
  nop
  clc
  adc $4216
  asl
  tax
  lda.l BLOCKS,x
  pha
  sep #$20
  lda #^BLOCKS
  pha
  plb
  rep #$20
  pla
  clc
  rts
bl_out: sec
  rts

; does line X really cross the box? Straight lines whose box overlaps do.
touch: .m16
  lda.l LINES+4,x
  beq tc_yes
  lda.l LINES+6,x
  beq tc_yes
  eor.l LINES+4,x
  bmi tc_down              ; rising line: test top left and bottom right corners
  lda.b BX1
  ldy.b BY2
  jsr corner
  sta.b T6
  lda.b BX2
  ldy.b BY1
  jsr corner
  bra tc_cmp
tc_down: lda.b BX1
  ldy.b BY1
  jsr corner
  sta.b T6
  lda.b BX2
  ldy.b BY2
  jsr corner
tc_cmp: eor.b T6
  bmi tc_yes
  clc
  rts
tc_yes: sec
  rts
; signed distance of point A, Y from line X
corner: .m16
  sty.b T1
  phx
  sec
  sbc.l LINES,x
  pha
  lda.l LINES+6,x
  tay
  pla
  jsr smulh
  sta.b T0
  plx
  phx
  lda.b T1
  sec
  sbc.l LINES+2,x
  pha
  lda.l LINES+4,x
  tay
  pla
  jsr smulh
  eor #$FFFF
  sec
  adc.b T0
  plx
  rts

; line LNX is under the box: does it stop us? Raises TFL and lowers TCE.
hit: .m16
  lda.l LINES+18,x
  cmp #$FFFF
  beq ht_no
  lda.l LINES+20,x
  lsr
  bcs ht_no
  lsr                      ; lines only monsters cannot cross
  bcc ht_m
  lda MOVER
  bne ht_no
ht_m: .m16
  lda.l LINES+16,x
  tay
  lda SECT,y
  sta.b T0                 ; higher floor
  lda SECT+2,y
  sta.b T1                 ; lower ceiling
  lda.l LINES+18,x
  tay
  lda SECT,y
  sec
  sbc.b T0
  bmi ht_1
  lda SECT,y
  sta.b T0
ht_1: lda SECT+2,y
  sec
  sbc.b T1
  bpl ht_2
  lda SECT+2,y
  sta.b T1
ht_2: lda.b T1
  sec
  sbc.b T0
  sec
  sbc #$0380               ; 56 units to pass
  bmi ht_no
  lda CURFL
  sta.b T5
  lda.b T0
  sec
  sbc.b T5
  sec
  sbc #$0181               ; steps up to 24
  bpl ht_no
  lda.b T1
  sec
  sbc.b T5
  sec
  sbc #$0380
  bmi ht_no
  lda.b T0
  sec
  sbc.b TFL
  bmi ht_3
  lda.b T0
  sta.b TFL
ht_3: lda.b T1
  sec
  sbc.b TCE
  bpl ht_4
  lda.b T1
  sta.b TCE
ht_4: lda.l LINES+22,x     ; stepping on a trigger line
  beq ht_yes
  lda MOVER
  bne ht_yes
  jsr cross
ht_yes: clc
  rts
ht_no: sec
  rts

{SPECIALS}
"""

# doors, lifts and triggers. A thinker is 16 bytes: kind, sector, speed, wait, low, high (heights * 16), spare
SPECIALS = """
; ================================================================ moving sectors
; line X is touched while walking
cross: .m16
  lda.l LINES+22,x
  cmp #$0058               ; 88: lift down, wait, up
  beq cr_lift
  cmp #$0024               ; 36: floor down
  beq cr_low
  rts
cr_lift: lda.l LINES+24,x
  ldy #$0003
  jmp tagged
cr_low: lda.l LINES+24,x
  ldy #$0005
; start kind Y for every sector with tag A
tagged: .m16
  sta.b T6
  sty.b T7
  phx
  ldx #$0000
tg_l: lda.l TAGS,x
  cmp #$FFFF
  beq tg_x
  cmp.b T6
  bne tg_n
  phx
  lda.l TAGS+2,x
  ldy.b T7
  jsr start_mv
  plx
tg_n: txa
  clc
  adc #$000A
  tax
  bra tg_l
tg_x: plx
  rts

; sector offset A starts to move as kind Y (1 door, 3 lift, 5 floor down for good)
start_mv: .m16
  sta.b T0
  sty.b T1
  ldx #$0000
sm_f: lda THIN,x
  beq sm_new
  lda THIN+2,x
  cmp.b T0
  bne sm_nx
  lda THIN,x
  cmp #$0002               ; a closing door opens again
  bne sm_ret
  lda #$0001
  sta THIN,x
  lda #S_DOROPN
  ldy.b T0
  jsr snd_sec
sm_ret: rts
sm_nx: txa
  clc
  adc #$0010
  tax
  cpx #$00A0
  bcc sm_f
  rts
sm_new: lda.b T1
  sta THIN,x
  lda.b T0
  sta THIN+2,x
  phx                      ; limits come from the ROM table
  ldx #$0000
sm_t: lda.l TAGS+2,x
  cmp.b T0
  beq sm_got
  lda.l TAGS,x
  cmp #$FFFF
  beq sm_got
  txa
  clc
  adc #$000A
  tax
  bra sm_t
sm_got: lda.l TAGS+4,x
  sta.b T2
  lda.l TAGS+6,x
  sta.b T3
  plx
  lda.b T2
  sta THIN+8,x
  lda.b T3
  sta THIN+10,x
  ldy.b T0
  lda.b T1
  cmp #$0001
  beq sm_door
  lda #S_PSTART
  jmp snd_sec
sm_door: lda #S_DOROPN
  jmp snd_sec

thinkers: .m16
  ldx #$0090
th_l: lda THIN,x
  beq th_n
  phx
  asl
  tay
  lda thtab,y
  sta.b T0
  ldy THIN+2,x
  jsr th_do
  plx
th_n: txa
  sec
  sbc #$0010
  tax
  bpl th_l
  rts
th_do: jmp (T0)
thtab: dw 0,th_open,th_close,th_ldn,th_lup,th_low
th_open: lda THIN+6,x
  bne th_wait
  lda SECT+2,y
  clc
  adc #$0025               ; 2 units at 35 a second = 2.33 at 30
  sta SECT+2,y
  sec
  sbc THIN+10,x
  bmi th_r
  lda THIN+10,x
  sta SECT+2,y
  lda #$0080
  sta THIN+6,x
th_r: rts
th_wait: dec THIN+6,x
  bne th_r
  inc THIN,x
  lda THIN,x
  cmp #$0002
  beq th_wd
  lda #S_PSTART
  jmp snd_sec
th_wd: lda #S_DORCLS
  jmp snd_sec
th_close: lda PSEC         ; not on the player's head
  cmp THIN+2,x
  beq th_reop
  lda SECT+2,y
  sec
  sbc #$0025
  sta SECT+2,y
  sec
  sbc SECT,y
  beq th_shut
  bpl th_r
th_shut: lda SECT,y
  sta SECT+2,y
  stz THIN,x
  rts
th_reop: lda #$0001
  sta THIN,x
  lda #S_DOROPN
  jmp snd_sec
th_ldn: lda THIN+6,x
  bne th_wait
  lda SECT,y
  sec
  sbc #$004A
  sta SECT,y
  sec
  sbc THIN+8,x
  bpl th_ride
  lda THIN+8,x
  sta SECT,y
  lda #$005A
  sta THIN+6,x
  lda #S_PSTOP
  jsr snd_sec
th_ride: lda PSEC          ; the player goes with the floor
  cmp THIN+2,x
  bne th_r
  lda SECT,y
  phx
  jsr sar4
  plx
  sta PFLOOR
  rts
th_lup: lda SECT,y
  clc
  adc #$004A
  sta SECT,y
  sec
  sbc THIN+10,x
  bmi th_ride
  lda THIN+10,x
  sta SECT,y
  stz THIN,x
  lda #S_PSTOP
  jsr snd_sec
  bra th_ride
th_low: inc THIN+6,x
  lda THIN+6,x
  and #$0007
  bne th_lw
  lda #S_STNMOV
  jsr snd_sec
th_lw: lda SECT,y
  sec
  sbc #$004A
  sta SECT,y
  sec
  sbc THIN+8,x
  bpl th_ride
  lda THIN+8,x
  sta SECT,y
  stz THIN,x
  lda #S_PSTOP
  jsr snd_sec
  bra th_ride

; ---- the use button: the first special line within 64 units ahead
use: .m16
  lda PANG
  jsr sincos
  lda #$0040
  ldy.b CS
  jsr smulh
  clc
  adc PX
  sta.b NX
  lda #$0040
  ldy.b SN
  jsr smulh
  clc
  adc PY
  sta.b NY
  lda.b NX                 ; box around the reach
  cmp PX
  bmi us_1
  sta.b BX2
  lda PX
  sta.b BX1
  bra us_2
us_1: sta.b BX1
  lda PX
  sta.b BX2
us_2: lda.b NY
  cmp PY
  bmi us_3
  sta.b BY2
  lda PY
  sta.b BY1
  bra us_4
us_3: sta.b BY1
  lda PY
  sta.b BY2
us_4: inc.b BX2
  inc.b BY2
  dec.b BX1
  dec.b BY1
  ldx #$0000
us_l: lda.l USES,x
  cmp #$FFFF
  beq us_x
  phx
  tax
  lda.l LINES+8,x
  cmp.b BX2
  bpl us_n
  lda.b BX1
  cmp.l LINES+10,x
  bpl us_n
  lda.l LINES+12,x
  cmp.b BY2
  bpl us_n
  lda.b BY1
  cmp.l LINES+14,x
  bpl us_n
  lda PX                   ; the line must be crossed on the way
  ldy PY
  jsr corner
  sta.b T6
  lda.b NX
  ldy.b NY
  jsr corner
  eor.b T6
  bpl us_n
  jsr use_line
us_n: plx
  inx
  inx
  bra us_l
us_x: rts
use_line: .m16
  lda.l LINES+22,x
  cmp #$000B
  beq us_exit
  lda.l LINES+18,x         ; a door is the sector behind the line
  cmp #$FFFF
  beq us_x
  ldy #$0001
  jmp start_mv
us_exit: lda #S_SWTCHN
  jsr snd
  jmp init_again
init_again: jsr init_level
  rep #$20
  .m16
  rts
"""


def source(sym, copy=None, org=0x808000):
    """copy: None the game; "fast" or "wait": a second copy of the engine for the benchmark, of which only draw is called.
    fast leaves out the waits between the words of one block; wait counts how long the SNES waits"""
    import re
    safe = SAFE if copy is None else copy != "fast"
    s = dict(sym)
    s.update(L_BLANK=L_BLANK, L_ON=L_ON, L_STAT=L_STAT, WT=W // 8, HT=H // 8, HOFS=(-(128 - W)) & 0x1FFF, VOFS=(-VIEW_TOP) & 0x1FFF)
    s["NEARROMW"] = s["NEARROM"] & 0xFFFF
    s["PALW"] = s["PALETTE"] & 0xFFFF
    s["SKYW"] = s["SKY"] & 0xFFFF
    s["SEGR"] = s["SEGA"] + s["SEGOFS"]
    s["SPLITW"] = bk.SPLIT
    s["SEGM"] = s["SEGA"] + 22
    s.update(NSM1=bk.NS - 1, SMAXS=bk.SIZES[-1]['S'], HUDV=-172 & 0x3FF)
    eq = [EQU, engine_cpu.EQU, engine_things.EQU, engine_sound.EQU]
    code = CODE
    if copy:
        import engine_bench
        eq.append(engine_bench.EQU)
        a, b = code.index("; ================================================================ one picture"), code.index("{GAME}")
        code = f"\norg ${org:06X}\n" + code[a:b] + engine_bench.FAR            # only what draws walls
        if copy == "wait": code = code.replace("mloop: @poll\n", "mloop: inc WNM\n  @poll\n")
    elif "BENCH" in s:                                # the benchmark steers instead of the player
        import engine_bench
        eq.append(engine_bench.EQU)
        for a, b in (("main: .m16\n.x16\n  stz BEAT\n", "main: .m16\n.x16\n  stz BEAT\n  jsr bench\n  lda BSTEP\n  cmp #$0008\n  bne mn_play\n  jsr bn_page\n  jmp mn_w\nmn_play: .m16\n"),
                     ("mn_draw: jsr draw\n", "mn_draw: jsr bn_draw\n"),
                     ("v_rti: rti\n", "v_rti: rti\nv_brk: jml.l bn_brk\nv_th: jsr things_in\n  rtl\n"),
                     ("  lda $4211\n  ldx STATE\n", "  lda $4211\n  rep #$20\n" + engine_bench.SAMPLE + "  sep #$20\n  .m8\n  ldx STATE\n"),
                     ("  stz CHIP\n  ldx #$1FFF\n  txs\n  lda #$0000\n  tcd\n", "  stz CHIP\n  ldx #$1FFF\n  txs\n  lda #$0000\n  tcd\n  jsr bn_check\n  inc BTO\n"),
                     ("  jsr draw_gun\n", "  jsr draw_gun\n  jsr bn_over\n"), ("  lda $4218\n  sta JOYR,x\n", "  lda BJOY\n  sta JOYR,x\n"),
                     ("{SOUND}\n", "{SOUND}\n" + engine_bench.CODE)):
            assert code.count(a) == 1, (a, code.count(a))
            code = code.replace(a, b)
    for k, v in s.items():
        if isinstance(v, int):
            eq.append(f"{k} = ${v:06X}" if v > 0xFFFF else f"{k} = ${v & 0xFFFF:04X}")
    neark = "neark:\n" + "\n".join(f"  dw ${k * s['NEARSTEP']:04X}" for k in range(bk.KMAX))
    t = code
    for k, v in dict(UPLOAD=upload(), VIDEO=VIDEO, NEARK=neark, MSGS=msgs(), CPU=engine_cpu.code(), THINGS=engine_things.CODE, SOUND=engine_sound.CODE, GAME=GAME, SPECIALS=SPECIALS,
                     MATU=matsend(8, 0x4324, "NBU"), MATL=matsend(32, 0x4344, "NBL")).items():
        t = t.replace("{" + k + "}", v)
    t = t.replace("{SPECIALS}", SPECIALS)
    n = [0]

    def poll(m):
        n[0] += 1
        return engine_bench.count_poll(n[0]) if copy == "wait" else f"pl{n[0]}: bit $7000\n  bpl pl{n[0]}"
    t = re.sub(r"@safe", "@poll" if safe else "", t)
    t = re.sub(r"([\w]+): @poll", lambda m: f"{m[1]}: nop_\n  @poll", t).replace(": nop_", ":")
    t = re.sub(r"@poll", poll, t)
    return "\n".join(eq) + t
