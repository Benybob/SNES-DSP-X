"""The wall drawing without the chip: the same walls, art and rules, in 56 double-width columns, all arithmetic on the 65816."""
from bake import W, H
import bake as bk
import math


def tables(sym, rom, sn, b, w16):
    """ROM tables this mode needs"""
    K = 589824                                    # rows per unit * 2048 * distance in quarter units
    rz = [min(32767, 2 * bk.zq(s)) for s in range(16384)]
    sym["RZ"] = sn(rom.put(w16(*rz), "CPU-only tables"))
    sym["SZT"] = sn(rom.put(bytes(bk.size_of(s) for s in range(16384)), "CPU-only tables"))
    qt = [min(65535, (36 << 16) // max(d, 64)) for d in range(4096)] + [min(65535, (36 << 20) // d) for d in range(4096, 16384)]
    sym["QT"] = sn(rom.put(w16(*qt), "CPU-only tables"))
    out = b""
    for m in b.mats:
        for i in range(bk.NS):
            i = min(i, m.imax)
            if i >= bk.SPLIT:
                a = (m.near & 0xFFFF) - bk.base(m.V2, m.Wd, bk.SPLIT) + bk.base(m.V2, m.Wd, i) - bk.mulM(m.cut * 16, bk.SIZES[i]["S"])
                st = bk.stride(m.V2, i)
            else:
                a, st = (m.far & 0xFFFF) + bk.base(m.V, m.Wd, i), bk.stride(m.V, i)
            assert st // 2 < 256
            out += w16(a - bk.CY + 3, st // 2)
    a = rom.put(out, "CPU-only tables")
    sym["CPUT"] = sn(a) & 0xFF0000
    return a & 0xFFFF


EQU = """
RX1 = $70
RY1 = $72
RX2 = $74
RY2 = $76
AX1 = $78
AZ1 = $7A
AX2 = $7C
AZ2 = $7E
CS8 = $80
SN8 = $82
XC1 = $84
XC2 = $86
DD = $88
UXH = $8A
UZH = $8C
DC = $8E
DST = $90
NC = $92
NST = $94
SS = $96
SST = $9A
SV = $9E
UF = $A0
CT = $A2
CB = $A4
YA = $A6
YB = $A8
DEST = $AA
MP = $AC
LASTI = $AE
MTOP = $B0
LU = $B2
LUI = $B4
LUM = $B6
LL = $B8
LLI = $BA
LLM = $BC
UU = $BE
UOK = $C0
OPENC = $C2
CC = $C4
PSRC = $C6
PLEN = $C8
PY0 = $CA
NK = $CC
SEGX = $CE
YC = $D0
NT = $D2
CHN = $D4
TI = $D6
CLT = $0B00
CLB = $0B80
"""


def piece():
    """copy PLEN bytes from PSRC with channel Y (its number * 16) to two neighbouring columns, from row PY0. Y register: fire mask in CHN"""
    return """
emit: .m16
  .x16
  lda.b PLEN
  beq em_x
  lda.b DEST
  clc
  adc.b PY0
  sta $2181
  lda.b PSRC
  sta $4302,x
  lda.b PLEN
  sta $4305,x
  sty $420B
  lda.b DEST
  clc
  adc.b PY0
  adc #H
  sta $2181
  lda.b PSRC
  sta $4302,x
  lda.b PLEN
  sta $4305,x
  sty $420B
em_x: rts
"""


def code():
    rt = ",".join(str(round((c + 1 - 56) * 32768 / 56) & 0xFFFF) for c in range(0, W, 2))
    at = ",".join(str(round(math.atan2(56 - c - 1, bk.FX) * 32768 / math.pi) & 0xFFFF) for c in range(0, W, 2))
    return """
; ================================================================ the same picture without the chip
draw_cpu: .m16
  .x16
  ldx #W-2
dc_c: stz CLT,x
  lda #H
  sta CLB,x
  dex
  dex
  bpl dc_c
  lda #W/2
  sta.b OPENC
  jsr set_prog
  ldy #$0000
  bra cw_next
cw_spec: cmp #$FFFF
  beq cw_ret
  jsr wnode
  bra cw_next
cw_ret: ldx.b WSP
  beq cw_done
  dex
  dex
  stx.b WSP
  ldy WSTK,x
cw_next: lda [PP],y
  bmi cw_spec
  iny
  iny
  sty.b WY
  tax
  lda.l BLK,x
  inx
  inx
  stx.b BPT
  tay
  bmi cw_seg
  lda SSH,y
  beq cw_seg
  jsr things_in
cw_seg: ldx.b BPT
  lda.l BLK,x
  bmi cw_back
  inx
  inx
  stx.b BPT
  tax
  jsr cseg
  lda.b OPENC
  bne cw_seg
  rts
cw_back: ldy.b WY
  bra cw_next
cw_done: ldx #W-2          ; columns left open: black
co_l: lda CLB,x
  beq co_n
  sta.b CB
  lda CLT,x
  sta.b PY0
  phx
  txa
  jsr coldest
  lda.b CB
  sec
  sbc.b PY0
  sta.b PLEN
  lda #zero
  sta.b PSRC
  ldy #$0040               ; from the floor bank: any colour strip will do
  ldx #$0060
  jsr emit
  plx
co_n: dex
  dex
  bpl co_l
  rts

to8: .m16                  ; Q15 to 8 bits and a sign in bit 15
  sta.b T0
  bpl t8_1
  eor #$FFFF
  inc
t8_1: clc
  adc #$0040
  bpl t8_3
  lda #$7FFF
t8_3: asl
  xba
  and #$00FF
  asl.b T0
  bcc t8_2
  ora #$8000
t8_2: rts

coldest: .m16              ; DEST = start of column A
  sep #$20
  sta $4202
  lda #<H
  sta $4203
  rep #$20
  lda.b FBCUR
  nop
  clc
  adc $4216
  sta.b DEST
  rts

; A * Y / 256, Y = 8 bits with the sign in bit 15
rot8: .m16
  sty.b MB
  cmp #$0000
  bpl r8_1
  eor #$FFFF
  inc
  sta.b MA
  tya
  eor #$8000
  sta.b MB+2               ; sign (in MR's first word)
  bra r8_2
r8_1: sta.b MA
  sty.b MB+2
r8_2: tya
  sep #$20
  sta $4202
  lda.b MA
  sta $4203
  lda.b MA+1
  nop
  nop
  ldx $4216
  sta $4203
  stx.b MA
  rep #$20
  lda.b MA+1
  and #$00FF
  clc
  adc $4216
  bit.b MB+2
  bpl r8_x
  eor #$FFFF
  inc
r8_x: rts

; column of point A = side, Y = ahead (quarter units): 56 + 56 * side / ahead
proj: .m16
  sta.b T0
  cmp #$0000
  bpl pj_1
  eor #$FFFF
  inc
pj_1: sta.b T1
  tya
  ora #$0001
pj_l: bmi pj_2             ; ahead up to 8 full bits, side with it
  asl.b T1
  asl
  bpl pj_l
pj_2: clc
  adc #$0080
  bcc pj_3
  lda #$FF00
pj_3: xba
  ldx.b T1
  stx $4204
  sep #$20
  sta $4206
  rep #$20
  nop
  nop
  nop
  nop
  nop
  nop
  lda $4214
  cmp #$0100
  bcc pj_4
  lda #$00FF
pj_4: sep #$20
  sta $4202
  lda #$38
  sta $4203
  rep #$20
  nop
  nop
  lda.b T0
  bmi pj_n
  lda $4216
  clc
  adc #$3880
  bra pj_r
pj_n: lda #$3880
  sec
  sbc $4216
pj_r: xba
  and #$00FF
  inc                      ; to pairs of columns
  and #$00FE
  rts

cs_rej: rts
cseg: .m16
  stx.b SEGX
  lda.l SEGR+14,x
  sta.b PRB
  lda.l SEGR,x
  sec
  sbc.b VXQ
  sta.b RX1
  lda.l SEGR+2,x
  sec
  sbc.b VYQ
  sta.b RY1
  lda.l SEGR+4,x
  sec
  sbc.b VXQ
  sta.b RX2
  lda.l SEGR+6,x
  sec
  sbc.b VYQ
  sta.b RY2
  lda.b RX1
  ldy.b RY1
  jsr rotp
  sta.b AX1
  sty.b AZ1
  lda.b RX2
  ldy.b RY2
  jsr rotp
  sta.b AX2
  sty.b AZ2
; left end
  lda.b AX1
  clc
  adc.b AZ1
  bpl cs_1
  lda.b AX2
  clc
  adc.b AZ2
  bmi cs_rej
  lda #$0000
  bra cs_c1
cs_1: lda.b AZ1
  sec
  sbc.b AX1
  bmi cs_rej
  lda.b AX1
  ldy.b AZ1
  jsr proj
cs_c1: sta.b XC1
  lda.b AZ2
  sec
  sbc.b AX2
  bpl cs_2
  lda #W
  bra cs_c2
cs_2: lda.b AX2
  clc
  adc.b AZ2
  bmi cs_rej
  lda.b AX2
  ldy.b AZ2
  jsr proj
cs_c2: sta.b XC2
  ldx.b XC1
cs_sk: cpx.b XC2
  bcs cs_rej
  lda CLB,x
  bne cs_op
  inx
  inx
  bra cs_sk
cs_op: stx.b XC1
; distance to the line of the wall
  ldx.b SEGX
  lda.l SEGR+8,x
  tay
  lda.b RY1
  jsr smulh
  sta.b DD
  ldx.b SEGX
  lda.l SEGR+10,x
  tay
  lda.b RX1
  jsr smulh
  eor #$FFFF
  sec
  adc.b DD
  beq cs_rej
  bmi cs_rej
  cmp #$4000
  bcc cs_d1
  lda #$3FFF
cs_d1: sta.b DD
  jsr heights
; the wall's direction as the eye sees it
  ldx.b SEGX
  lda.l SEGR+8,x
  sta.b T4
  lda.l SEGR+10,x
  sta.b T5
  ldy.b SN
  lda.b T4
  jsr smulh
  cmp #$8000
  ror
  sta.b UXH
  ldy.b CS
  lda.b T5
  jsr smulh
  cmp #$8000
  ror
  eor #$FFFF
  sec
  adc.b UXH
  sta.b UXH
  ldy.b CS
  lda.b T4
  jsr smulh
  cmp #$8000
  ror
  sta.b UZH
  ldy.b SN
  lda.b T5
  jsr smulh
  cmp #$8000
  ror
  clc
  adc.b UZH
  sta.b UZH
; along the wall: u at the foot of the eye
  ldy.b T4
  lda.b RX1
  jsr smulh
  sta.b UF
  ldy.b T5
  lda.b RY1
  jsr smulh
  clc
  adc.b UF
  sta.b UF
  ldx.b SEGX
  lda.l SEGR+12,x
  sec
  sbc.b UF
  sta.b UF
; both change evenly from column to column
  lda.b UZH
  ldy #$0492
  jsr smulh
  eor #$FFFF
  inc
  sta.b DST
  lda.b UXH
  ldy #$0492
  jsr smulh
  sta.b NST
  ldx.b XC1
  lda rt2,x
  tay
  sty.b T6
  lda.b UZH
  jsr smulh
  eor #$FFFF
  sec
  adc.b UXH
  bpl cs_dp
  lda #$0001
cs_dp: sta.b DC
  ldy.b T6
  lda.b UXH
  jsr smulh
  clc
  adc.b UZH
  sta.b NC
; size at the first column and its step, 16.16
  lda.b DD
  asl
  tax
  lda.l QT,x
  sta.b MB
  lda.b DC
  sta.b MA
  jsr umul
  jsr qshift
  lda.b MR
  sta.b SS
  lda.b MR+2
  sta.b SS+2
  lda.b DST
  bpl cs_sp
  eor #$FFFF
  inc
cs_sp: sta.b MA
  jsr umul
  jsr qshift
  lda.b DST
  bpl cs_ss
  lda #$0000
  sec
  sbc.b MR
  sta.b SST
  lda #$0000
  sbc.b MR+2
  sta.b SST+2
  bra cs_go
cs_ss: lda.b MR
  sta.b SST
  lda.b MR+2
  sta.b SST+2
cs_go: lda.b XC1
  jsr coldest
  lda #$FFFF
  sta.b LUI
  sta.b LLI
; banks of the pieces
  ldx.b PRB
  lda.l SEGA+8+18,x
  sep #$20
  sta $4324
  rep #$20
  lda.l SEGA+32+18,x
  sep #$20
  sta $4344
  lda #^RAMPS
  sta.b T0
  lda.b KINDV
  bit #$02
  beq cs_nk
  lda #^SKY
  sta.b T0
cs_nk: lda.b T0
  sta $4314
  rep #$20
  lda.b FC                 ; twice the heights, for the multiply
  asl
  sta.b FC
  asl.b FF
  asl.b BC
  asl.b BF
; what the wall art hangs from
  lda.l SEGA+8+20,x
  tay
  lda $0000,y
  clc
  adc.l SEGA+8+2,x
  sta.b LU
  lda.l SEGA+32+20,x
  tay
  lda $0000,y
  clc
  adc.l SEGA+32+2,x
  sta.b LL
  ldx.b XC1
; ================ columns
cc_l: stx.b CC
  lda CLB,x
  bne cc_do
  jmp cc_next
cc_do: sta.b CB
  lda CLT,x
  sta.b CT
  stz.b UOK
  lda.b SS+2
  bmi cc_s1
  cmp #$0018
  bcs cc_s2
cc_s1: lda #$0018
cc_s2: cmp #$4000
  bcc cc_s3
  lda #$3FFF
cc_s3: sta.b SV
; ceiling
  lda.b FC
  jsr ycalc
  jsr clampa
  sta.b YA
  sec
  sbc.b CT
  beq cc_noc
  sta.b PLEN
  lda.b KINDV
  and #$0002
  bne cc_sky
  lda.b RCS
  bra cc_c1
cc_sky: ldx.b CC
  lda at2,x
  clc
  adc.b VANG
  and #$3F80
  clc
  adc #SKYW
cc_c1: clc
  adc.b CT
  sta.b PSRC
  lda.b CT
  sta.b PY0
  ldx #$0010
  ldy #$0002
  jsr emit
cc_noc: lda.b YA
  sta.b CT
  lda.b FF                 ; where the floor starts
  jsr ycalc
  jsr clampa
  sta.b YB
  lda.b KINDV
  lsr
  bcs cc_two
; one-sided wall: closes the column
  lda.b YB
  sec
  sbc.b CT
  beq cc_nw
  sta.b PLEN
  lda.b CT
  sta.b PY0
  jsr upper
cc_nw: jsr floor
  ldx.b CC
  stz CLB,x
  dec.b OPENC
  jmp cc_next
cc_two: lda.b BC
  sec
  sbc.b FC
  bpl cc_nu
  lda.b BC
  jsr ycalc
  jsr clampa
  sta.b YA
  sec
  sbc.b CT
  beq cc_nu
  sta.b PLEN
  lda.b CT
  sta.b PY0
  jsr upper
  lda.b YA
  sta.b CT
cc_nu: lda.b YB
  cmp.b CT
  bcs cc_yb
  lda.b CT
  sta.b YB
cc_yb: jsr floor
  lda.b YB
  sta.b CB
  lda.b FF
  sec
  sbc.b BF
  bpl cc_nl
  lda.b BF
  jsr ycalc
  jsr clampa
  sta.b YA
  eor #$FFFF
  sec
  adc.b CB
  beq cc_nl
  sta.b PLEN
  lda.b YA
  sta.b PY0
  sta.b CB
  jsr lower
cc_nl: ldx.b CC
  lda.b CT
  cmp.b CB
  bcs cc_shut
  sta CLT,x
  lda.b CB
  sta CLB,x
  bra cc_next
cc_shut: stz CLB,x
  dec.b OPENC
cc_next: lda.b SS
  clc
  adc.b SST
  sta.b SS
  lda.b SS+2
  adc.b SST+2
  sta.b SS+2
  lda.b NC
  clc
  adc.b NST
  sta.b NC
  lda.b DEST
  clc
  adc #H*2
  sta.b DEST
  ldx.b CC
  inx
  inx
  cpx.b XC2
  bcs cc_end
  jmp cc_l
cc_end: rts

qshift: .m16               ; far walls use a finer table
  lda.b DD
  cmp #$1000
  bcc qs_x
  ldy #$0004
qs_l: lsr.b MR+2
  ror.b MR
  dey
  bne qs_l
qs_x: rts

; both turns of a point: A = x, Y = y -> A = side, Y = ahead
rotp: .m16
  sta.b T0
  sty.b T1
  ldy.b CS8
  jsr rot8
  sta.b T2
  lda.b T1
  ldy.b SN8
  jsr rot8
  clc
  adc.b T2
  sta.b T2
  lda.b T0
  ldy.b SN8
  jsr rot8
  sta.b T3
  lda.b T1
  ldy.b CS8
  jsr rot8
  eor #$FFFF
  sec
  adc.b T3
  ldy.b T2
  rts

; screen row of height A (twice 16ths) at size SV
ycalc: .m16
  sta.b YC
  cmp #$0000
  bpl yc_1
  eor #$FFFF
  inc
yc_1: sta.b MA
  sep #$20
  .m8
  lda.b SV
  sta $4202
  lda.b MA+1
  sta $4203
  nop
  nop
  nop
  ldx $4216
  stx.b MR
  lda.b SV+1
  sta $4202
  lda.b MA
  sta $4203
  rep #$20
  .m16
  lda.b MR
  clc
  adc #$0060               ; stands for the smallest part, left out
  adc $4216
  sta.b MR
  lda #$0000
  rol
  sta.b MR+2
  sep #$20
  .m8
  lda.b MA+1
  sta $4203
  rep #$20
  .m16
  lda.b MR+1
  nop
  clc
  adc $4216
  bit.b YC
  bpl yc_2
  clc
  adc #$0024
  rts
yc_2: eor #$FFFF
  sec
  adc #$0024
  rts

clampa: .m16               ; into CT..CB
  cmp #$0000
  bmi ca_t
  cmp.b CT
  bcc ca_t
  cmp.b CB
  bcs ca_b
  rts
ca_t: lda.b CT
  rts
ca_b: lda.b CB
  rts

floor: .m16                ; YB..CB
  lda.b CB
  sec
  sbc.b YB
  beq fl_x
  sta.b PLEN
  lda.b YB
  sta.b PY0
  clc
  adc.b RFS
  sta.b PSRC
  ldx #$0060
  ldy #$0040
  jmp emit
fl_x: rts

; ---- a piece of wall art, rows PY0, PLEN
ucoord: .m16
  lda.b UOK
  bne uc_x
  inc.b UOK
  lda.b SV
  asl
  tax
  lda.l RZ,x
  tay
  lda.b NC
  jsr smulh
  clc
  adc.b UF
  sta.b UU
uc_x: rts

upper: .m16
  jsr ucoord
  lda.b PRB
  clc
  adc #$0008
  sta.b MP
  lda.b LU
  sta.b NT
  lda.b LUI
  sta.b LASTI
  lda.b LUM
  sta.b MTOP
  lda #$0020
  sta.b CHN
  jsr wallp
  lda.b LASTI
  sta.b LUI
  lda.b MTOP
  sta.b LUM
  rts
lower: .m16
  jsr ucoord
  lda.b PRB
  clc
  adc #$0020
  sta.b MP
  lda.b LL
  sta.b NT
  lda.b LLI
  sta.b LASTI
  lda.b LLM
  sta.b MTOP
  lda #$0040
  sta.b CHN
  jsr wallp
  lda.b LASTI
  sta.b LLI
  lda.b MTOP
  sta.b LLM
  rts

wallp: .m16
  ldx.b SV
  lda.l SZT,x
  and #$00FF
  stz.b NK
  ldx.b MP
  cmp.l SEGA+14,x          ; the largest size stored
  bcc wp_1
  beq wp_1
  sbc.l SEGA+14,x
  sta.b NK
  lda.l SEGA+14,x
wp_1: sta.b TI
  cmp.b LASTI
  beq wp_same
  sta.b LASTI
  asl
  tax
  lda sizs,x
  tay
  lda.b NT
  jsr smulh
  sta.b MTOP
wp_same: lda.b TI
  asl
  tax
  lda shs,x
  tay
  ldx.b MP
  lda.b UU
  and.l SEGA+16,x
wp_sh: lsr
  dey
  bne wp_sh
  sep #$20
  .m8
  sta $4202
  rep #$20
  .m16
  lda.b TI
  asl
  asl
  adc.l SEGM,x
  tax
  lda.l CPUT+2,x
  sep #$20
  .m8
  sta $4203
  rep #$20
  .m16
  lda.l CPUT,x
  clc
  adc.b MTOP
  sta.b PSRC
  lda $4216
  asl
  clc
  adc.b PSRC
  sta.b PSRC
  lda.b CHN
  tax
  ldy #$0004
  cpx #$0040
  bcc wp_ch
  ldy #$0010
wp_ch: lda.b NK
  bne wp_near
  lda.b PSRC
  clc
  adc.b PY0
  sta.b PSRC
  jmp emit
; larger than anything stored: the CPU stretches it
wp_near: lda $4304,x
  sta OPCS
  lda.b PSRC
  sta NSRC
  lda.b DEST
  clc
  adc.b PY0
  sta $2181
  lda.b NK
  asl
  tax
  lda.l neark-2,x
  sta NBASE
  lda.b PY0
  asl
  adc NBASE
  tax
  lda.l NROWS,x
  sta JV+1
  lda.l NROWR,x
  clc
  adc NSRC
  sta NFST
  lda.b PY0
  clc
  adc.b PLEN
  asl
  adc NBASE
  tax
  lda.l NROWE,x
  tax
  sep #$20
  .m8
  lda.l $7F0000,x
  pha
  lda #$6B
  sta.l $7F0000,x
  phx
  ldy NSRC
  ldx NFST
  lda OPCS
  pha
  plb
  lda $0000,x
  pea $2100
  pld
  jsl.l JV
  pea $0000
  pld
  lda #$80
  pha
  plb
  rep #$20
  .m16
  lda.b DEST
  clc
  adc.b PY0
  adc #H
  sta $2181
  ldx NFST
  sep #$20
  .m8
  lda OPCS
  pha
  plb
  lda $0000,x
  pea $2100
  pld
  jsl.l JV
  pea $0000
  pld
  lda #$80
  pha
  plb
  plx
  pla
  sta.l $7F0000,x
  rep #$20
  .m16
  rts
""" + piece() + f"""
rt2: dw {rt}
at2: dw {at}
sizs: dw {",".join(str(l["S"]) for l in bk.SIZES)}
shs: dw {",".join(str(l["sh"] + 2) for l in bk.SIZES)}
"""
