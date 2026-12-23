"""Things, monsters, weapons and the status bar."""

EQU = """
; ---- a thing, 28 bytes each
TNX = $0C00
TX = $0C02
TY = $0C04
TSS = $0C06
TSEC = $0C08
TKIND = $0C0A
TFRM = $0C0C
TST = $0C0E
TTIC = $0C10
TDIR = $0C12
THP = $0C14
TSEEN = $0C16
TMOV = $0C18
TFLG = $0C1A
TSIZ = $001C
; ---- a thing in the picture, 20 bytes each
VTH = $1900
VSZ = $1902
VK = $1904
VX1 = $1906
VN = $1908
VYF = $190A
VFR = $190C
VBK = $190E
VCL = $1910
VYS = $1912
VSIZ = $0014
VMAX = $01E0
SSH = $1AE0
OAMS = $7E3F80
CLIPB = $7E6000
; ---- game state
TEND = $0880
VSN = $0882
CLP = $0884
TARGET = $0886
HEALTH = $0888
ARMOR = $088A
AMMO = $088C
SHELLS = $088E
WEAP = $0890
OWNED = $0892
WST = $0894
WTIC = $0896
SEED = $0898
NOISE = $089A
CURFL = $089C
MOVER = $089E
THG = $08A0
FACE = $08A2
FACET = $08A4
HDIRTY = $08A6
DEAD = $08A8
KILLS = $08AA
HUDW = $08B0
PSS2 = $08E4
TRYDIR = $08D4
OLDX = $08D6
OLDY = $08D8
TMPD = $08DA
HURTT = $08DC
JOYNEW2 = $08DE
BOBY = $08E0
HUDGO = $08E2
MAPW = $7800
OAMSW = $3F80
; ---- direct page
TH = $D8
FP = $DA
SZP = $DE
XC = $E0
YF = $E2
KK = $E4
CI = $E6
CEND = $E8
POSTP = $EA
CSTEP = $EC
CACC = $EE
CT2 = $F0
CB2 = $F2
CPT = $F4
MIR = $F6
SCX = $F8
YB0 = $FA
YB1 = $FC
VS = $FE
"""

CODE = """
; ================================================================ things: into the list of the picture
; A = first thing of a subsector the picture has just reached. What is open now is all this thing can show in.
things_in: .m16
  .x16
ti_l: .m16
  sec                  ; lists hold addresses, the rest counts from the first thing
  sbc #TNX
  sta.b TH
  tax
  lda CHIP
  beq ti_cpu
  @poll                    ; the chip turns the point into the view
  lda #$0004
  sta $6000
  @safe
  lda TX,x
  asl
  asl
  sta $6000
  @safe
  lda TY,x
  asl
  asl
  sta $6000
  @poll
  ldy $6000                ; ahead
  @poll                    ; it has to work this one out: never leave this wait out
  lda $6000                ; side
  sta.b T6
  sty.b T7
  bra ti_rot
ti_cpu: .m16
  lda TX,x
  asl
  asl
  sec
  sbc.b VXQ
  sta.b T4
  lda TY,x
  asl
  asl
  sec
  sbc.b VYQ
  tay
  lda.b T4
  jsr rotp
  ldx.b TH
  sta.b T6                 ; side
  sty.b T7                 ; ahead
ti_rot: tya
  bmi ti_n
  cmp #$0050
  bcc ti_n
  cmp #$4000
  bcs ti_n
  cmp #$0C00               ; small things far away: a dot at best
  bcc ti_far
  lda TFLG,x
  and #$0006
  beq ti_n
ti_far: lda.b T6
  bpl ti_1
  eor #$FFFF
  inc
ti_1: sec
  sbc.b T7
  bmi ti_in
  cmp #$0080               ; at most 32 units outside
  bcs ti_n
ti_in: lda VSN
  cmp #VMAX
  bcs ti_x
  jsr ti_one
ti_n: ldx.b TH
  lda TNX,x
  bne ti_l
ti_x: rts

ti_one: .m16
  lda.b T7
  asl
  tax
  lda.l RZ,x               ; scale from distance: the same table, it works both ways
  lsr
  sta.b SV
  ldy #$638E               ; * 56 / 72
  jsr smulh
  sta.b MB
  lda.b T6
  bpl ti_2
  eor #$FFFF
  inc
ti_2: sta.b MA
  jsr umul
  lda.b MR+1               ; / 8192
  lsr.b MR+3
  ror
  lsr
  lsr
  lsr
  lsr
  sta.b T0
  lda.b T0
  bit.b T6
  bpl ti_3
  eor #$FFFF
  inc
ti_3: clc
  adc #$0038
  sta.b XC
; size
  ldx.b SV
  lda.l SZT,x
  and #$00FF
  stz.b KK
  cmp #NSM1
  bcc ti_4
  sbc #NSM1
  sta.b KK
  lda #NSM1
ti_4: asl
  sta.b CI
; row of its foot
  ldx.b TH
  ldy TSEC,x
  lda SECT,y
  sec
  sbc.b EYE16
  asl
  sta.b T4
  jsr ycalc
  sta.b YF
  lda.b KK
  beq ti_5
  lda #SMAXS               ; and in the largest stored size
  sta.b SV
  lda.b T4
  jsr ycalc
ti_5: sta.b T5
; which way it looks
  ldx.b TH
  lda.b XC
  bpl ti_6
  lda #$0000
ti_6: cmp #W
  bcc ti_7
  lda #W-1
ti_7: and #$FFFE
  tay
  lda at2,y
  clc
  adc.b VANG
  clc
  adc #$9000
  sta.b T0
  lda TDIR,x
  xba
  asl
  asl
  asl
  asl
  asl
  eor #$FFFF
  sec
  adc.b T0
  xba
  lsr
  lsr
  lsr
  and #$001C
  clc
  adc TFRM,x
  tax
  lda.l FRMT,x
  sta.b FP
  lda.l FRMT+2,x
  sta.b FP+2
  and #$FF00
  sta.b MIR
; columns it covers
  ldy.b CI
  lda [FP],y
  tay
  stz.b FP                 ; from here: addresses inside the bank
  lda.l FRMT,x
  ldx VSN
  sta VFR,x
  tya
  sta VSZ,x
  lda.b FP+2
  sta VBK,x
  lda.b T5
  sta VYS,x
  lda [FP],y
  sta.b T0                 ; number of columns
  iny
  iny
  lda [FP],y
  sta.b T1                 ; first one, from the middle
  lda.b MIR
  beq ti_8
  lda.b T1                 ; seen the other way round
  clc
  adc.b T0
  eor #$FFFF
  inc
  sta.b T1
ti_8: lda.b KK
  sta VK,x
  beq ti_9
  phx
  asl
  tax
  lda.l MAGK,x
  tay
  plx
  phy
  lda.b T1
  jsr mag88
  sta.b T1
  ply
  lda.b T0
  jsr mag88
  sta.b T0
ti_9: lda.b T1
  clc
  adc.b XC
  sta VX1,x
  sta.b T1
  clc
  adc.b T0
  beq ti_out
  bmi ti_out
  cmp #W
  bcc ti_10
  lda #W
ti_10: sta.b CEND
  lda.b T1
  bpl ti_11
  lda #$0000
ti_11: cmp.b CEND
  bcs ti_out
  sta.b CI                 ; first column on the screen
  lda.b CEND
  sec
  sbc.b CI
  sta VN,x
  lda.b YF
  sta VYF,x
  lda.b TH
  sta VTH,x
  lda CLP
  sta VCL,x
  sta.b CPT
  jsr ti_clip              ; T0 = anything open?
  lda.b T0
  beq ti_out
  ldx VSN
  txa
  clc
  adc #VSIZ
  sta VSN
  lda VN,x
  asl
  adc CLP
  sta CLP
  ldx.b TH
  lda PICS
  sta TSEEN,x
; under the gun?
  lda TARGET
  bne ti_out
  lda TFLG,x
  and #$0002
  beq ti_out
  lda TCOL
  cmp.b CI
  bcc ti_out
  lda.b CEND
  cmp TCOL
  bcc ti_out
  lda TCOL
  dec
  sec
  sbc.b CI
  bpl ti_12
  lda #$0000
ti_12: asl
  adc.b CPT
  tax
  lda.l CLIPB,x
  beq ti_out
  lda.b TH
  clc
  adc #TNX
  sta TARGET
ti_out: rts

; copy the open rows of columns CI..CEND to the buffer at CLP
ti_clip: .m16
  stz.b T0
  ldx CLP
  lda CHIP
  beq tc_cpu
  @poll
  lda #$0003
  sta $6000
  @poll
  lda.b CI
  sta $6000
  @poll
  lda.b CEND
  sec
  sbc.b CI
  sta $6000
  tay
tc_l: @poll
  lda $6000
  sta.l CLIPB,x
  ora.b T0
  sta.b T0
  inx
  inx
  dey
  bne tc_l
  rts
tc_cpu: ldy.b CI
tc_c: phx
  tya
  and #$FFFE
  tax
  lda CLB,x
  beq tc_z
  lda CLT,x
  xba
  ora CLB,x
tc_z: plx
  sta.l CLIPB,x
  ora.b T0
  sta.b T0
  inx
  inx
  iny
  cpy.b CEND
  bcc tc_c
  rts

; A (signed) * Y / 256
mag88: .m16
  sty.b MB
  sta.b T2
  cmp #$0000
  bpl mg_1
  eor #$FFFF
  inc
mg_1: sta.b MA
  phx
  jsr umul
  plx
  lda.b MR+1
  bit.b T2
  bpl mg_2
  eor #$FFFF
  inc
mg_2: rts

; ================================================================ things: into the picture, far ones first
draw_things: .m16
  .x16
  lda VSN
dt_l: beq dt_x
  sec
  sbc #VSIZ
  sta.b VS
  jsr dt_one
  lda.b VS
  bra dt_l
dt_x: rts

dt_one: tax
  lda VBK,x
  sta.b FP+2
  and #$FF00
  sta.b MIR
  stz.b FP
  sep #$20
  lda.b FP+2
  sta $4314
  rep #$20
  lda VCL,x
  sta.b CPT
  lda VX1,x
  bpl dt_1
  lda #$0000
dt_1: sta.b CI
  clc
  adc VN,x
  sta.b CEND
  lda.b CI
  sec
  sbc VX1,x                ; columns of the thing left of the screen
  sta.b CACC
  lda.b CI
  jsr coldest
  ldx.b VS
  lda VYF,x
  sta.b YF
  lda VSZ,x
  sta.b SZP
  lda VK,x
  sta.b KK
  beq dt_plain
  jmp dt_big
dt_plain: ldy.b SZP
  lda.b MIR
  bne dt_mir
  lda.b CACC
  asl
  adc.b SZP
  adc #$0004
  sta.b POSTP
  lda #$0002
  bra dt_st
dt_mir: lda [FP],y         ; count
  dec
  sec
  sbc.b CACC
  asl
  adc.b SZP
  adc #$0004
  sta.b POSTP
  lda #$FFFE
dt_st: sta.b CSTEP
dt_c: ldx.b CPT
  lda.l CLIPB,x
  beq dt_nc
  tax
  and #$00FF
  sta.b CB2
  txa
  xba
  and #$00FF
  sta.b CT2
  ldy.b POSTP
  lda [FP],y
  tay
dt_p: lda [FP],y           ; rows above the foot
  cmp #$8000
  beq dt_nc
  eor #$FFFF
  sec
  adc.b YF
  sta.b YB0
  iny
  iny
  lda [FP],y
  sta.b T0
  clc
  adc.b YB0
  sta.b YB1
  iny
  iny
  lda [FP],y
  iny
  iny
  tax
  lda.b YB1
  bmi dt_p
  cmp.b CB2
  bcc dt_2
  lda.b CB2
  sta.b YB1
dt_2: lda.b YB0
  bmi dt_top
  cmp.b CT2
  bcs dt_3
dt_top: txa                ; start lower
  sec
  sbc.b YB0
  clc
  adc.b CT2
  tax
  lda.b CT2
  sta.b YB0
dt_3: lda.b YB1
  sec
  sbc.b YB0
  beq dt_p
  bmi dt_p
  sta $4315
  stx $4312
  lda.b DEST
  clc
  adc.b YB0
  sta $2181
  ldx #$0002
  stx $420B
  bra dt_p
dt_nc: lda.b DEST
  clc
  adc #H
  sta.b DEST
  lda.b POSTP
  clc
  adc.b CSTEP
  sta.b POSTP
  inc.b CPT
  inc.b CPT
  inc.b CI
  lda.b CI
  cmp.b CEND
  bcc dt_c
  rts

; closer than the largest stored size: rows and columns are repeated
dt_big: lda VYS,x
  sta.b YF
  lda.b KK
  asl
  tax
  lda.l MAGI,x
  sta.b CSTEP              ; stored columns per screen column, 8.8
  tay
  sty.b MB
  lda.b CACC
  sta.b MA
  jsr umul
  lda.b MR
  sta.b CACC
  lda.b KK
  asl
  tax
  lda.l MAGB-2,x
  sta.b SCX
  lda.l neark-2,x
  sta NBASE
  lda.b FP+2
  and #$00FF
  sta OPCS
db_c: ldx.b CPT
  lda.l CLIPB,x
  bne db_do
  jmp db_nc
db_do: tax
  and #$00FF
  sta.b CB2
  txa
  xba
  and #$00FF
  sta.b CT2
  ldy.b SZP
  lda.b CACC
  xba
  and #$00FF
  cmp [FP],y
  bcc db_1
  jmp db_nc
db_1: sta.b T0
  lda.b MIR
  beq db_2
  lda [FP],y
  dec
  sec
  sbc.b T0
  sta.b T0
db_2: lda.b T0
  asl
  adc.b SZP
  adc #$0004
  tay
  lda [FP],y
  tay
db_p: lda [FP],y
  cmp #$8000
  beq db_nc
  eor #$FFFF
  sec
  adc.b YF
  sta.b T5                 ; first stored row
  iny
  iny
  clc
  adc [FP],y
  sta.b T6
  iny
  iny
  lda [FP],y
  sec
  sbc.b T5
  sta NSRC
  iny
  iny
  sty.b POSTP
  lda.b T6                 ; the screen rows it covers
  jsr db_row
  sta.b YB1
  bmi db_np
  cmp.b CB2
  bcc db_3
  lda.b CB2
  sta.b YB1
db_3: lda.b T5
  jsr db_row
  bmi db_t
  cmp.b CT2
  bcs db_4
db_t: lda.b CT2
db_4: sta.b YB0
  cmp.b YB1
  bcs db_np
  jsr db_draw
db_np: ldy.b POSTP
  bra db_p
db_nc: lda.b DEST
  clc
  adc #H
  sta.b DEST
  lda.b CACC
  clc
  adc.b CSTEP
  sta.b CACC
  inc.b CPT
  inc.b CPT
  inc.b CI
  lda.b CI
  cmp.b CEND
  bcs db_x
  jmp db_c
db_x: rts
; stored row A -> first screen row that shows it or a later one
db_row: cmp #H
  bcs db_r1
  asl
  adc.b SCX
  tax
  lda.l MAGT,x
  rts
db_r1: bmi db_r2
  lda #H
  rts
db_r2: lda #$0000
  rts
db_draw: lda.b DEST
  clc
  adc.b YB0
  sta $2181
  lda.b YB0
  asl
  adc NBASE
  tax
  lda.l NROWS,x
  sta JV+1
  lda.l NROWR,x
  clc
  adc NSRC
  sta NFST
  lda.b YB1
  asl
  adc NBASE
  tax
  lda.l NROWE,x
  tax
  sep #$20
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
  plx
  pla
  sta.l $7F0000,x
  rep #$20
  rts

; ================================================================ the level's things
init_things: .m16
  .x16
  ldx #$01D8
it_h: stz SSH,x
  dex
  dex
  bpl it_h
  lda #TNX
  sta.b TH
  ldx #$0000
it_l: phx
  lda.l THROM,x
  cmp #$8000
  beq it_x
  ldy.b TH
  sta $0002,y
  lda.l THROM+2,x
  sta $0004,y
  lda.l THROM+4,x
  sta $0012,y
  lda.l THROM+6,x
  sta $000A,y
  lda.l THROM+8,x
  sta $0006,y
  lda.l THROM+10,x
  sta $0008,y
  tyx
  lda #$FF00
  sta $0016,x
  stz $0018,x
  jsr th_link
  ldx.b TH
  lda $000A,x
  tay
  phx
  tyx
  lda.l KINDS+4,x
  sta.b T0
  lda.l KINDS+6,x
  sta.b T1
  lda.l KINDS+8,x
  plx
  pha
  lda.b T0
  sta $001A,x
  lda.b T1
  sta $0014,x
  ply                      ; its first state
  phx
  txa
  sec
  sbc #TNX
  tax
  tya
  jsr set_state
  plx
  jsr rnd                  ; so that they do not walk in step
  and #$0007
  clc
  adc $0010,x
  ldy $0010,x
  beq it_n
  sta $0010,x
it_n: txa
  clc
  adc #TSIZ
  sta.b TH
  plx
  txa
  clc
  adc #$000C
  tax
  bra it_l
it_x: plx
  lda.b TH
  sec
  sbc #TNX
  sta TEND
  rts

; Things below are named by their distance X from the first one.
; thing X goes to state A
set_state: .m16
  sta TST,x
  phx
  tax
  lda.l STATES,x
  sta.b T0
  lda.l STATES+2,x
  sta.b T1
  lda.l STATES+4,x
  plx
  ldy.b T0
  sty.b T2
  tay
  lda.b T0
  sta TFRM,x
  lda.b T1
  sta TTIC,x
  lda TST,x                ; some states make a sound
  lsr
  lsr
  phx
  tax
  lda.l STSND,x
  plx
  cmp #$0000
  bne ss_snd
  rts
ss_snd: jmp snd_th

; put the thing at address X into the list of its subsector
th_link: ldy $0006,x
  lda SSH,y
  sta $0000,x
  txa
  sta SSH,y
  rts
; take thing X (distance) out of its list
th_unlink: txa
  clc
  adc #TNX
  sta.b T0
  ldy TSS,x
  lda SSH,y
  cmp.b T0
  bne ul_s
  lda TNX,x
  sta SSH,y
  rts
ul_s: tay
  beq ul_x
  lda $0000,y
  cmp.b T0
  bne ul_s
  lda TNX,x
  sta $0000,y
ul_x: rts

rnd: .m16
  lda SEED
  asl
  asl
  clc
  adc SEED
  clc
  adc #$3711
  sta SEED
  xba
  and #$00FF
  rts

; ---- one tick for every thing that has a clock
run_things: ldx #$0000
rt_l: lda TTIC,x
  beq rt_n
  dec
  sta TTIC,x
  bne rt_n
  phx
  lda TST,x
  tax
  lda.l STATES+6,x
  plx
  jsr set_state
  tya
  beq rt_n
  phx
  txa
  sta THG
  tya
  tax
  jsr (acts,x)
  plx
rt_n: txa
  clc
  adc #TSIZ
  tax
  cpx TEND
  bcc rt_l
  stz NOISE
  rts
acts: dw a_none,a_look,a_chase,a_face,a_shoot,a_shoot3,a_claw,a_fall,a_boom,a_none
a_none: rts

; carry set if the player and the thing X can see each other: it was in one of the last pictures
sees: lda PICS
  sec
  sbc TSEEN,x
  cmp #$0003
  bcc se_y
  clc
  rts
se_y: sec
  rts

a_look: ldx THG
  lda DEAD
  bne a_none
  jsr sees
  bcs al_go
  lda NOISE
  beq a_none
  jsr pdist                ; a shot wakes those near enough
  cmp #$0400
  bcs a_none
al_go: ldx THG
  lda TKIND,x
  cmp #KTROO
  bne al_z
  lda #S_BGSIT1
  bra al_s
al_z: lda #S_POSIT1
al_s: jsr snd_th
  lda TKIND,x
  tax
  lda.l KINDS+10,x
  ldx THG
  jmp set_state

; distance from thing THG to the player, roughly; T4, T5 = x and y to go
pdist: ldx THG
  lda PX
  sec
  sbc TX,x
  sta.b T4
  bpl pd_1
  eor #$FFFF
  inc
pd_1: sta.b T2
  lda PY
  sec
  sbc TY,x
  sta.b T5
  bpl pd_2
  eor #$FFFF
  inc
pd_2: cmp.b T2
  bcc pd_3
  pha                      ; the larger one plus half the smaller one
  lda.b T2
  lsr
  sta.b T2
  pla
  clc
  adc.b T2
  rts
pd_3: lsr
  clc
  adc.b T2
  rts

; direction 0..7 for T4, T5
dir8: lda.b T4
  bpl d8_1
  eor #$FFFF
  inc
d8_1: sta.b T2
  lda.b T5
  bpl d8_2
  eor #$FFFF
  inc
d8_2: sta.b T3
  asl
  cmp.b T2
  bcc d8_h                 ; mostly sideways
  lda.b T2
  asl
  cmp.b T3
  bcc d8_v
  lda.b T5
  bmi d8_dn
  lda.b T4
  bmi d8_nw
  lda #$0001
  rts
d8_nw: lda #$0003
  rts
d8_dn: lda.b T4
  bmi d8_sw
  lda #$0007
  rts
d8_sw: lda #$0005
  rts
d8_h: lda.b T4
  bmi d8_w
  lda #$0000
  rts
d8_w: lda #$0004
  rts
d8_v: lda.b T5
  bmi d8_s
  lda #$0002
  rts
d8_s: lda #$0006
  rts

a_face: jsr pdist
  jsr dir8
  ldx THG
  sta TDIR,x
  rts

a_chase: ldx THG
  lda DEAD
  beq ac_1
  rts
ac_1: jsr pdist
  sta TMPD
  ldx THG
  lda TKIND,x
  cmp #KTROO
  bne ac_gun
  lda TMPD                 ; an imp has to come close
  cmp #$0050
  bcs ac_walk
  bra ac_atk
ac_gun: lda TMOV,x
  bne ac_walk
  jsr sees
  bcs ac_see
  lda TMPD
  cmp #$0080
  bcs ac_walk
ac_see: jsr rnd            ; the farther, the less often
  asl
  asl
  cmp TMPD
  bcc ac_walk
ac_atk: ldx THG
  lda TKIND,x
  tax
  lda.l KINDS+16,x
  ldx THG
  jmp set_state
ac_walk: ldx THG
  lda TMOV,x
  beq ac_new
  dec
  sta TMOV,x
  lda TDIR,x
  jsr mmove
  bcc ac_x
ac_new: jsr pdist
  jsr dir8
  sta TRYDIR
  jsr mmove
  bcc ac_ok
  jsr rnd                  ; turn off to one side, then the other
  and #$0002
  dec
  sta TMPD
  clc
  adc TRYDIR
  jsr mmove
  bcc ac_ok
  lda TRYDIR
  sec
  sbc TMPD
  jsr mmove
  bcc ac_ok
  lda TMPD
  asl
  clc
  adc TRYDIR
  jsr mmove
  bcc ac_ok
  jsr rnd
  jsr mmove
  bcc ac_ok
  ldx THG                  ; boxed in: free to shoot next time
  stz TMOV,x
  rts
ac_ok: jsr rnd
  and #$0007
  inc
  ldx THG
  sta TMOV,x
ac_x: rts

; thing THG steps in direction A. Carry set: something is in the way.
mmove: .m16
  and #$0007
  sta.b T7
  asl
  tay
  ldx THG
  lda dirx,y
  clc
  adc TX,x
  sta.b NX
  lda diry,y
  clc
  adc TY,x
  sta.b NY
  lda.b T7
  pha
; the player in the way?
  lda.b NX
  sec
  sbc PX
  clc
  adc #$0023
  cmp #$0047
  bcs mm_1
  lda.b NY
  sec
  sbc PY
  clc
  adc #$0023
  cmp #$0047
  bcs mm_1
  pla
  sec
  rts
mm_1: ldy TSEC,x
  lda SECT,y
  sta CURFL
  lda #$0001
  sta MOVER
  lda #$0014
  jsr boxroom
  stz MOVER
  bcs mm_no
  lda PSS2                 ; no walking off ledges: the floor under its middle counts
  tax
  lda.l SSECSEC,x
  tay
  lda CURFL
  sec
  sbc SECT,y
  cmp #$0181
  bpl mm_no
  ldx THG
  pla
  sta TDIR,x
  jsr th_unlink
  ldx THG
  lda.b NX
  sta TX,x
  lda.b NY
  sta TY,x
  lda PSS2
  sta TSS,x
  tax
  lda.l SSECSEC,x
  ldx THG
  sta TSEC,x
  txa
  clc
  adc #TNX
  tax
  jsr th_link
  clc
  rts
mm_no: pla
  sec
  rts
dirx: dw 10,7,0,65529,65526,65529,0,7
diry: dw 0,7,10,7,0,65529,65526,65529

a_shoot: lda #$0001
  bra as_go
a_shoot3: lda #$0003
as_go: sta.b T7
  jsr a_face
  ldx THG
  jsr sees
  bcc as_x
as_l: jsr pdist
  lsr
  sta.b T6                 ; chance falls with distance
  jsr rnd
  cmp.b T6
  bcc as_m
  jsr rnd
  and #$0003
  inc
  sta.b T0
  asl
  clc
  adc.b T0
  jsr hurt
as_m: dec.b T7
  bne as_l
as_x: rts
a_claw: jsr a_face
  jsr pdist
  cmp #$0058
  bcs as_x
  jsr rnd
  and #$0007
  inc
  sta.b T0
  asl
  clc
  adc.b T0
; the player loses A
hurt: ldy DEAD
  bne as_x
  sta.b T0
  lda ARMOR
  beq hu_1
  lda.b T0                 ; armour takes a third
  ldy #$2AAB
  jsr smulh
  cmp ARMOR
  bcc hu_2
  lda ARMOR
hu_2: sta.b T1
  lda ARMOR
  sec
  sbc.b T1
  sta ARMOR
  lda.b T0
  sec
  sbc.b T1
  sta.b T0
hu_1: lda HURTT
  bne hu_4
  lda #S_PLPAIN
  jsr snd
hu_4: lda #$0010
  sta HURTT
  lda HEALTH
  sec
  sbc.b T0
  beq hu_d
  bpl hu_3
hu_d: lda #S_PLDETH
  jsr snd
  lda #$0001
  sta DEAD
  lda #$0000
hu_3: sta HEALTH
  inc HDIRTY
  rts

a_fall: ldx THG
  lda TFLG,x
  and #$FFFE
  sta TFLG,x
  rts

; a barrel goes off: everything within 128 units
a_boom: jsr pdist
  jsr blast
  bcc ab_1
  jsr hurt
ab_1: ldx THG
  lda TX,x
  sta OLDX
  lda TY,x
  sta OLDY
  ldx #$0000
ab_l: cpx THG
  beq ab_n
  lda TFLG,x
  and #$0002
  beq ab_n
  lda TX,x
  sec
  sbc OLDX
  bpl ab_2
  eor #$FFFF
  inc
ab_2: cmp #$0080
  bcs ab_n
  sta.b T2
  lda TY,x
  sec
  sbc OLDY
  bpl ab_3
  eor #$FFFF
  inc
ab_3: cmp #$0080
  bcs ab_n
  cmp.b T2
  bcs ab_4
  lda.b T2
ab_4: jsr blast
  bcc ab_n
  phx
  jsr damage
  plx
ab_n: txa
  clc
  adc #TSIZ
  tax
  cpx TEND
  bcc ab_l
  rts
blast: sta.b T0
  lda #$0080
  sec
  sbc.b T0
  bmi bl_n
  sec
  rts
bl_n: clc
  rts

; thing X loses A
damage: .m16
  sta.b T0
  lda TFLG,x
  and #$0002
  beq dg_x
  lda THP,x
  sec
  sbc.b T0
  sta THP,x
  beq dg_die
  bmi dg_die
  phx
  lda TKIND,x
  tax
  lda.l KINDS+12,x
  plx
  jmp set_state
dg_die: lda TFLG,x         ; no more a target; solid until it falls
  and #$FFFD
  sta TFLG,x
  and #$0004
  beq dg_b
  inc KILLS
dg_b: phx
  lda TKIND,x
  tax
  lda.l KINDS+14,x
  plx
  jmp set_state
dg_x: rts

; ================================================================ the player and things: carry set if one blocks NX, NY
bump: .m16
  ldx #$0000
bu_l: lda TX,x                 ; most are too far away: ask that first
  sec
  sbc.b NX
  clc
  adc #$0023
  cmp #$0047
  bcs bu_n
  lda TFLG,x
  and #$0009
  beq bu_n
  lda TX,x
  sec
  sbc.b NX
  bpl bu_1
  eor #$FFFF
  inc
bu_1: cmp #$0024
  bcs bu_n
  sta.b T0
  lda TY,x
  sec
  sbc.b NY
  bpl bu_2
  eor #$FFFF
  inc
bu_2: cmp #$0024
  bcs bu_n
  sta.b T1
  lda TFLG,x
  and #$0008
  bne bu_get
  phx
  lda TKIND,x
  tax
  lda.l KINDS,x
  clc
  adc #$0010
  plx
  cmp.b T0
  bcc bu_n
  cmp.b T1
  bcc bu_n
  lda TX,x                 ; already inside: only moving away is allowed
  sec
  sbc PX
  bpl bu_3
  eor #$FFFF
  inc
bu_3: sta.b T2
  lda TY,x
  sec
  sbc PY
  bpl bu_4
  eor #$FFFF
  inc
bu_4: clc
  adc.b T2
  sta.b T2
  lda.b T0
  clc
  adc.b T1
  cmp.b T2
  bcs bu_n
  sec
  rts
bu_get: jsr pickup
bu_n: txa
  clc
  adc #TSIZ
  tax
  cpx TEND
  bcc bu_l
  clc
  rts

pickup: .m16
  phx
  lda TKIND,x
  tax
  lda.l KINDS+20,x
  sta.b T0
  lda.l KINDS+18,x
  asl
  tax
  jmp (picks,x)
picks: dw pk_no,pk_med,pk_hb,pk_ab,pk_arm,pk_clip,pk_shl,pk_gun
pk_no: plx
  rts
pk_med: lda HEALTH
  cmp #$0064
  bcs pk_no
  adc.b T0
  cmp #$0065
  bcc pk_h
  lda #$0064
  bra pk_h
pk_hb: lda HEALTH
  adc.b T0
  cmp #$00C9
  bcs pk_got
pk_h: sta HEALTH
  bra pk_got
pk_ab: lda ARMOR
  clc
  adc.b T0
  cmp #$00C9
  bcs pk_got
  sta ARMOR
  bra pk_got
pk_arm: lda ARMOR
  cmp.b T0
  bcs pk_no
  lda.b T0
  sta ARMOR
  bra pk_got
pk_clip: lda AMMO
  clc
  adc.b T0
  cmp #$00C9
  bcc pk_c
  lda #$00C8
pk_c: sta AMMO
  bra pk_got
pk_shl: lda SHELLS
  clc
  adc.b T0
  cmp #$0033
  bcc pk_s
  lda #$0032
pk_s: sta SHELLS
  bra pk_got
pk_gun: lda #S_WPNUP
  jsr snd
  lda #$0003
  ldy OWNED
  sta OWNED
  cpy #$0003
  beq pk_shl
  lda #W_SHOT
  sta WST
  lda #$0001
  sta WTIC
  sta WEAP
  bra pk_shl
pk_got: lda #S_ITEMUP
  jsr snd
  plx
  inc HDIRTY
  stz TFLG,x
  phx
  jsr th_unlink
  plx
  rts

; ================================================================ weapons
run_weapon: .m16
  lda DEAD
  bne rw_x
  dec WTIC
  bne rw_x
  ldx WST
  lda.l WSTATES+6,x
  bne rw_go
; ready: fire, change or stay
  lda #$0001
  sta WTIC
  lda JOY
  bit #$0040               ; X: other weapon
  beq rw_f
  lda JOYNEW2
  beq rw_f
  stz JOYNEW2
  lda OWNED
  cmp #$0003
  bne rw_f
  lda WEAP
  eor #$0001
  sta WEAP
  inc HDIRTY
  lda WEAP
  beq rw_p
  lda #W_SHOT
  bra rw_go2
rw_p: lda #W_PIST
  bra rw_go2
rw_f: lda JOY
  bit #$8000               ; B: fire
  beq rw_x
  ldy WEAP
  bne rw_sg
  lda AMMO
  beq rw_x
  dec AMMO
  lda #S_PISTOL
  jsr snd
  lda #W_PFIRE
  bra rw_fire
rw_sg: lda SHELLS
  beq rw_x
  dec SHELLS
  lda #S_SHOTGN
  jsr snd
  lda #W_SFIRE
rw_fire: pha
  inc HDIRTY
  inc NOISE
  pla
rw_go: tax
  stx WST
  lda.l WSTATES+2,x
  sta WTIC
  lda.l WSTATES+4,x
  beq rw_o
  jsr fire
rw_o: rts
rw_go2: sta WST
rw_x: rts

fire: .m16
  sta.b T7                 ; pellets
  ldy TARGET
  beq rw_x
fi_l: ldx TARGET
  txa
  sec
  sbc #TNX
  tax
  phx
  lda TX,x                 ; far targets are missed more often
  sec
  sbc PX
  bpl fi_1
  eor #$FFFF
  inc
fi_1: sta.b T2
  lda TY,x
  sec
  sbc PY
  bpl fi_2
  eor #$FFFF
  inc
fi_2: clc
  adc.b T2
  lsr
  lsr
  lsr
  lsr
  ldy WEAP
  beq fi_3
  asl
  asl
fi_3: sta.b T2
  jsr rnd
  plx
  cmp.b T2
  bcc fi_m
  phx
  jsr rnd
  and #$0003
  bne fi_4
  inc
fi_4: sta.b T0
  asl
  asl
  adc.b T0
  plx
  jsr damage
fi_m: dec.b T7
  bne fi_l
  rts

; the gun as hardware sprites: OAMS, sent in the next screen blank
draw_gun: .m16
  ldx WST
  lda.l WSTATES,x
  tax
  lda.l GUNS,x             ; the list of this picture: count, then x, y / tile, colours
  tax
  lda.l GUNL,x
  sta.b T0
  inx
  inx
  ldy #$0000
  lda BOBY
  xba
  and #$FF00
  sta.b T1
  lda DEAD
  beq dg_go
  stz.b T0
dg_go: .m16
dg_l: lda.b T0
  beq dg_rest
  dec.b T0
  lda.l GUNL,x
  clc
  adc.b T1
  phx
  pha
  tyx
  pla
  sta.l OAMS,x
  plx
  lda.l GUNL+2,x
  phx
  tyx
  sta.l OAMS+2,x
  plx
  inx
  inx
  inx
  inx
  iny
  iny
  iny
  iny
  bra dg_l
dg_rest: tyx
dg_r: cpx #$0080
  bcs dg_x2
  lda #$F000
  sta.l OAMS,x
  inx
  inx
  inx
  inx
  bra dg_r
dg_x2: rts

; ================================================================ status bar: the words that change
hud: .m16
  lda HURTT
  beq hd_1
  dec HURTT
  bne hd_1
  inc HDIRTY
hd_1: lda HDIRTY
  bne hd_go
  rts
hd_go: lda WEAP
  beq hd_p
  lda SHELLS
  bra hd_a
hd_p: lda AMMO
hd_a: ldy #$0000
  jsr digits
  lda HEALTH
  ldy #$000C
  jsr digits
  lda ARMOR
  ldy #$0018
  jsr digits
; face
  lda DEAD
  beq hd_f1
  lda #$0006
  bra hd_f
hd_f1: lda HURTT
  beq hd_f2
  lda #$0001
  bra hd_f
hd_f2: lda HEALTH
  ldx #$0000
  cmp #$0050
  bcs hd_f3
  ldx #$0002
  cmp #$003C
  bcs hd_f3
  inx
  cmp #$0028
  bcs hd_f3
  inx
  cmp #$0014
  bcs hd_f3
  inx
hd_f3: txa
hd_f: sta.b T0             ; * 24 bytes
  asl
  adc.b T0
  asl
  asl
  asl
  adc #FACESW
  sta FACE
  stz HDIRTY
  lda #$0001
  sta HUDGO
  rts
; three digits of A to HUDW+Y (12 bytes: two tiles for each)
digits: sta.b T0
  sty.b T1
  tya                      ; first row of the table for these places: 3 * 11 * 4 bytes a field
  asl
  sta.b T2                 ; 24
  asl
  asl
  clc
  adc.b T2                 ; * 10
  sta.b T2
  tya
  clc
  adc.b T2                 ; * 11
  sta.b T2
  stz.b T3
  ldx #$0064
  jsr dg_one
  ldx #$000A
  jsr dg_one
  inc.b T3
  ldx #$0001
dg_one: stx.b T4
  ldy #$0000
dn_1: lda.b T0
  sec
  sbc.b T4
  bcc dn_2
  sta.b T0
  iny
  bra dn_1
dn_2: tya
  ora.b T3
  sta.b T3
  bne dn_3
  ldy #$000A               ; no leading zeros
dn_3: tya
  asl
  asl
  clc
  adc.b T2
  tax
  ldy.b T1
  lda.l DIGITS,x
  sta HUDW,y
  lda.l DIGITS+2,x
  sta HUDW+2,y
  lda.b T1
  clc
  adc #$0004
  sta.b T1
  lda.b T2
  clc
  adc #$002C
  sta.b T2
  rts
"""

# screen interrupt parts and set-up
VID = """
; hardware sprites and the changed words of the status bar
irq_vram: .m8
  lda SHOFS
  sta $210D
  lda SHOFS+1
  sta $210D
  lda #<VOFS
  sta $210E
  lda #>VOFS
  sta $210E
  ldx #$0000
  stx $2102
  ldx #$0400
  stx $4300
  ldx #OAMSW
  stx $4302
  lda #$7E
  sta $4304
  ldx #$0080
  stx $4305
  lda #$01
  sta $420B
  lda HUDGO
  beq iv_x
  stz HUDGO
  lda #$80
  sta $2115
  rep #$20
  .m16
  ldx #$0000               ; digits: two rows
iv_d: phx
  txa
  lsr
  tax
  lda.l hudpos,x
  plx
  sta $2116
  tay
  lda HUDW,x
  sta $2118
  tya
  clc
  adc #$0020
  sta $2116
  lda HUDW+2,x
  sta $2118
  inx
  inx
  inx
  inx
  cpx #$0024
  bcc iv_d
  ldx FACE
  lda #MAPW+2+12
  ldy #$0004
iv_f1: sta $2116
  pha
  lda.l FACEB,x
  sta $2118
  lda.l FACEB+2,x
  sta $2118
  lda.l FACEB+4,x
  sta $2118
  txa
  clc
  adc #$0006
  tax
  pla
  clc
  adc #$0020
  dey
  bne iv_f1
  sep #$20
  .m8
iv_x: rts
status_mode: .m8
  lda #$01
  sta $2105
  sta $212C
  stz $210D
  stz $210D
  lda #<HUDV
  sta $210E
  lda #>HUDV
  sta $210E
  rts

init_hud: .m8
  lda #$02                 ; sprites 8 / 16, their tiles at $4000
  sta $2101
  lda #$78
  sta $2107
  lda #$06
  sta $210B
  lda #$80
  sta $2115
  ldx #$4000
  stx $2116
  ldx #$1801
  stx $4300
  ldx #GUNTW
  stx $4302
  lda #^GUNT
  sta $4304
  ldx #$4000
  stx $4305
  lda #$01
  sta $420B
  ldx #$6000
  stx $2116
  ldx #HUDTW
  stx $4302
  lda #^HUDT
  sta $4304
  ldx #HUDTLEN
  stx $4305
  lda #$01
  sta $420B
; the map
  rep #$20
  .m16
  ldx #MAPW
  stx $2116
  lda #BLANKT
  ldy #$0400
ih_b: sta $2118
  dey
  bne ih_b
  ldx #$0000
  lda #MAPW+2
ih_r: sta $2116
  pha
  ldy #28
ih_c: lda.l HUDM,x
  sta $2118
  inx
  inx
  dey
  bne ih_c
  pla
  clc
  adc #$0020
  cpx #224
  bcc ih_r
  sep #$20
  .m8
; all sprites large, none past 255
  ldx #$0100
  stx $2102
  ldy #$0020
  lda #$AA
ih_o: sta $2104
  dey
  bne ih_o
  ldx #$0000
  stx $2102
  ldy #$0080
ih_o2: stz $2104
  lda #$F0
  sta $2104
  stz $2104
  stz $2104
  dey
  bne ih_o2
  rts
hudpos: dw MAPW+2+1,MAPW+2+2,MAPW+2+3,MAPW+2+5,MAPW+2+6,MAPW+2+7,MAPW+2+16,MAPW+2+17,MAPW+2+18
"""
