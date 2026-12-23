"""Benchmark build: chip waits, fixed places and a recorded flight, picture checks, a pass with the faster port code; three result pages
and a record in the save RAM (format: see bench/ in this repository). The steps are a list, so that a chip that stops only ends the step it is in."""

import os, re
RECORD = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "bench", "record.asm")).read()

EQU = """
BSTEP = $1D00               ; step, see bstab
BSUB = $1D02                ; 1 while a step works that cannot be continued
BPH = $1D04                 ; 0-7 places, 8 flight
BMD = $1D06                 ; 0 chip, 1 CPU, 2 chip with the faster port code
BINIT = $1D08
BT0 = $1D0A
BCNT = $1D0C
BS0 = $1D0E
BSC = $1D10
BFPS = $1D12                ; the last second, in tenths
BMIN = $1D14
BIDX = $1D16
BJOY = $1D18
BCHIP = $1D1A               ; chip there at the start
BEL = $1D1C
BFR = $1D1E
BADR = $1D20
BLIN = $1D22
BD0 = $1D24                 ; 6 bytes
BSEEN = $1D2A               ; chip as it was before the CPU part
BHZ = $1D2C                 ; 601 or 500
BLPF = $1D2E                ; 262 or 312
BLT = $1D30
BLONG = $1D32
SMPT = $1D34                ; samples: all, in a wait for the chip
SMPW = $1D36
BFS0 = $1D3A
BFSN = $1D3C
BTO = $1D3E                 ; chip timeouts
BRES = $1D40                ; fps * 10: [mode * 32 + part * 2], slowest second at 18, average of the places at 20
BWT = $1DA0                 ; share of waiting, per mille, part * 2
BANS = $1DB4                ; answers a picture, part * 2
BDW = $1DC6                 ; waiting lines a picture, part * 2
BCKN = $1DD8                ; pictures checked, mode 0 and 2 (index = mode)
BCKW = $1DDC                ; wrong ones
BSAVED = $1DF0
BPG = $1DF2
BKEY = $1DF4
BTRY = $1DF6
BCKH = $1DF8
BRND = $1DFA
BSEC = $1DFC                ; 60 or 50
BFSB = $1E00                ; frames in each second
BTMP = $1E40                ; what goes into the save
BSTR = $1E60
WNL = $1E80                 ; counted by the waiting build: short turns, waits, answers, long turns
WNC = $1E82
WNM = $1E84
WNB = $1E90
BVF = $1E86                 ; four words for the pages
TH80 = $808005
XR_BASE = $306000
XR_W = $7E1DE0
XR_DR = $006000
XR_SR = $007000
BKUP = $7FF000
"""

CODE = """
; ================================================================ benchmark
bench: .m16
  lda BSTEP
  asl
  tax
  jmp (bstab,x)
bstab: dw bs_open,bs_wait,bs_time,bs_check,bs_cpu,bs_check2,bs_fast,bs_end,bs_page
bs_next: inc BSTEP
  stz BSUB
  stz BPH
  stz BINIT
  jsr bn_copy
  bra bench

; ---- 0: the record, the console, the chip's name
bs_open: ldx #$013E
bs_o1: stz $1D00,x
  dex
  dex
  bpl bs_o1
  lda CHIP
  sta BCHIP
  sta BSEEN
  sep #$20
  lda $213F
  rep #$20
  ldx #$0106
  ldy #$0259
  bit #$0010
  beq bs_o2
  ldx #$0138
  ldy #$01F4
bs_o2: stx BLPF
  sty BHZ
  tya
  ldy #$0000
bs_oa: sec
  sbc #$000A
  iny
  cmp #$000A
  bcs bs_oa
  sty BSEC
  ldx #$005E               ; nothing measured
bs_o3: stz BRES,x
  dex
  dex
  bpl bs_o3
  jsr bn_copy
  lda #BBUILD
  jsl xr_open
  lda #$0000
  rol
  sta BSAVED               ; 1: no save RAM
  lda #$0001
  jsl xr_stage
  jsl xr_sys
  ldx #TX_HEAD
  jsr bn_tx
  lda CHIP
  bne bs_o4
  ldx #TX_NOCHIP
  jsr bn_tx
  jmp bs_next
bs_o4: ldx #$000E
bs_o5: stz BTMP,x
  dex
  dex
  bpl bs_o5
  jsr bn_time
  sta BTMP+8
  ldx #$0800
  stx BTMP+10
bs_o6: phx
  jsr bn_ident
  plx
  bcc bs_o7
  inc BTMP+6               ; no answer in time
  bra bs_o9
bs_o7: sta BTMP
  sty BTMP+2
  cmp #DSPX_SIG
  bne bs_o8
  cpy #DSPX_ID
  beq bs_o9
bs_o8: inc BTMP+4
bs_o9: dex
  bne bs_o6
  jsr bn_time
  sec
  sbc BTMP+8
  sta BTMP+8
  lda #$4449               ; ID
  ldx #BTMP
  ldy #$000C
  jsl xr_put
  jmp bs_next

; name of the chip program: A, Y. Carry set: no answer
bn_ident: jsr bn_rqm
  bcs bi_x
  stz $6000
  jsr bn_rqm
  bcs bi_x
  lda $6000
  pha
  jsr bn_rqm
  pla
  bcs bi_x
  ldy $6000
  clc
bi_x: rts
bn_rqm: ldy #$1000
bi_l: bit $7000
  bmi bi_ok
  dey
  bne bi_l
  sec
  rts
bi_ok: clc
  rts

; ---- 1: how long does the SNES wait? The build that counts, nothing moving: four pictures a place, then 47 along the way of the flight
bs_wait: lda BSUB
  bne bw_died
  lda CHIP
  beq bw_skip
  lda #$000A
  jsl xr_stage
  inc BSUB
  jsr bn_empty
bw_p: stz BTMP+2           ; sums: lines, waiting lines, waits, answers
  stz BTMP+4
  stz BTMP+6
  stz BTMP+8
  stz BFR
  lda #$0004
  sta BRND
  lda BPH
  cmp #$0008
  bcc bw_l
  lda #$002F
  sta BRND
bw_l: lda BPH
  cmp #$0008
  bcc bw_s
  lda BRND                 ; every sixteenth point
  dec
  xba
  lsr
  tax
  jsr bn_point
  clc
  adc #$0029
  sta EYEZ
  bra bw_v
bw_s: jsr bn_view
bw_v: stz WNL
  stz WNB
  stz WNC
  stz WNM
  jsr bn_time
  sta BLT
  lda #$0004
  jsr bn_pic
  jsr bn_time
  sec
  sbc BLT
  clc
  adc BTMP+2
  sta BTMP+2
  lda WNL                  ; a short turn takes 46 clocks, a long one 108; a line has 1324 for the CPU
  ldy #$08E5
  jsr bw_add
  lda WNB
  ldy #$14E2
  jsr bw_add
  lda WNC
  clc
  adc BTMP+6
  sta BTMP+6
  lda WNM
  clc
  adc BTMP+8
  sta BTMP+8
  jsr bn_show
  dec BRND
  bne bw_l
  ldx #$0006               ; a picture
bw_d: phx
  lda BPH
  cmp #$0008
  lda BTMP+2,x
  bcs bw_47
  lsr
  lsr
  bra bw_e
bw_47: ldy #$0001
  ldx #$002F
  jsr bn_md
bw_e: plx
  sta BTMP+2,x
  dex
  dex
  bpl bw_d
  lda BPH
  sta BTMP
  asl
  tax
  lda BTMP+8
  sta BANS,x
  lda BTMP+4
  sta BDW,x
  lda #$5244               ; DR
  ldx #BTMP
  ldy #$000A
  jsl xr_put
  inc BPH
  lda BPH
  cmp #$0009
  bcs bw_skip
  jmp bw_p
bw_add: sta.b MA
  sty.b MB
  jsr umul
  lda.b MR                 ; rounded
  asl
  lda.b MR+2
  adc BTMP+4
  sta BTMP+4
  rts
bw_skip: jmp bs_next
bw_died: jsr bn_lost
  jmp bs_next
sar3: lsr
  lsr
  lsr
  rts

; ---- 2, 4, 6: the timed scenes
bs_time: stz BMD
  lda BINIT
  bne bt_go
  lda CHIP
  bne bt_go
  jmp bs_next
bs_cpu: lda BINIT
  bne bt_go
  lda BPH
  bne bt_go
  lda CHIP
  sta BSEEN
  stz CHIP
  lda #$0001
  sta BMD
  bra bt_go
bs_fast: lda #$0002
  sta BMD
  lda BINIT
  bne bt_go
  lda CHIP
  bne bt_go
  jmp bs_next
bt_go: lda BMD
  cmp #$0001
  beq bn_run1
  lda CHIP
  bne bn_run1
  jsr bn_lost              ; the chip stopped: the rest of this step is off
  jmp bs_next
bn_run1: lda BINIT
  bne bn_1
  jmp bn_new
bn_1: cmp #$0001
  bne bn_2
  inc BINIT                ; the first picture does not count
  lda VBL
  sta BT0
  sta BS0
  sta BFS0
  stz BCNT
  stz BSC
  stz BLONG
  stz SMPT
  stz SMPW
  jsr bn_time
  sta BLT
  jmp bn_keep
bn_2: inc BCNT
  inc BSC
  jsr bn_time
  tax
  sec
  sbc BLT
  stx BLT
  cmp BLONG
  bcc bn_3
  sta BLONG
bn_3: lda VBL
  sec
  sbc BT0
  sta BEL
  jsr bn_secs
  lda VBL                  ; the number on the screen, about once a second
  sec
  sbc BS0
  cmp #$0032
  bcc bn_4
  tax
  lda BSC
  ldy BHZ
  jsr bn_md
  sta BFPS
  stz BSC
  lda VBL
  sta BS0
  lda BFPS
  cmp BMIN
  bcs bn_4
  sta BMIN
bn_4: lda BPH
  cmp #$0008
  beq bn_run
  lda BEL
  cmp #BSPOTT
  bcs bn_4d
  jmp bn_keep
bn_4d: jmp bn_done
bn_run: lda BEL
  cmp #BPATHT
  bcc bn_path
  jmp bn_done
; frames in each second of the flight
bn_secs: lda BPH
  cmp #$0008
  bne bn_s1
  lda BMD
  bne bn_s1
  ldx BFSN
  cpx #$003C
  bcs bn_s1
  sep #$20
  inc BFSB,x
  rep #$20
  lda VBL
  sec
  sbc BFS0
  cmp BSEC
  bcc bn_s1
  lda BFS0
  clc
  adc BSEC
  sta BFS0
  inc BFSN
bn_s1: rts

; along the recorded way: one point every four frames, straight lines between them
bn_path: and #$0003
  sta BFR
  lda BEL
  lsr
  lsr
  sta.b T7
  lda #$0000               ; buttons pressed since the last picture
  sta.b T6
bp_l: lda BIDX
  cmp.b T7
  bcs bp_g
  inc BIDX
  lda BIDX
  asl
  asl
  asl
  tax
  lda.l BPATH+6,x
  ora.b T6
  sta.b T6
  bra bp_l
bp_g: lda BIDX
  asl
  asl
  asl
  tax
  lda.b T6
  bne bp_h
  lda.l BPATH+6,x
bp_h: sta BJOY
  jsr bn_point
bn_keep: lda #$0064
  sta HEALTH
  stz DEAD
  lda AMMO
  cmp #$0014
  bcs bn_x
  lda #$0032
  sta AMMO
  inc HDIRTY
bn_x: rts
bn_point: lda.l BPATH,x
  sta.b T0
  lda.l BPATH+8,x
  jsr bn_mix
  sta PX
  lda.l BPATH+2,x
  sta.b T0
  lda.l BPATH+10,x
  jsr bn_mix
  sta PY
  lda.l BPATH+4,x
  sta.b T0
  lda.l BPATH+12,x
  jsr bn_mix
  sta PANG
bn_place: stz PXF
  stz PYF
  stz MOMX
  stz MOMY
  jsr locate
  lda SECT,y
  jsr sar4
  sta PFLOOR
  rts
; T0 + (A - T0) * BFR / 4
bn_mix: sec
  sbc.b T0
  sta.b T1
  lda #$0000
  ldy BFR
  beq bm_x
bm_l: clc
  adc.b T1
  dey
  bne bm_l
  cmp #$8000
  ror
  cmp #$8000
  ror
bm_x: clc
  adc.b T0
  rts

bn_done: jsr bn_slot        ; X = place of the result
  lda BCNT
  ldy BHZ
  phx
  ldx BEL
  jsr bn_md
  plx
  sta BRES,x
  ldy BMIN
  cpy #$7FFF
  bne bd_1
  sta BMIN
bd_1: sta BTMP+20
  lda BPH                  ; the entry RS
  sta BTMP
  lda BMD
  xba
  ora BTMP
  sta BTMP
  lda BCNT
  sta BTMP+2
  lda BEL
  sta BTMP+4
  lda BMIN
  sta BTMP+6
  lda BLONG
  sta BTMP+8
  stz BTMP+10
  stz BTMP+12
  stz BTMP+14
  lda SMPW                 ; spare: samples in a wait of any kind, ready or not, per mille
  ldy #$03E8
  ldx SMPT
  jsr bn_md
  sta BTMP+14
  lda BMD
  bne bd_put               ; waiting is counted for the normal code only
  lda BPH
  asl
  tax
  lda BANS,x
  sta BTMP+10
  lda BDW,x
  sta BTMP+12
  phx
  lda BEL                  ; share of this scene's pictures: waiting lines * pictures * 1000 / 262 / VBlanks
  ldy BLPF
  ldx BCNT
  jsr bn_md
  tax
  lda BTMP+12
  ldy #$03E8
  jsr bn_md
  plx
  sta BWT,x
bd_put: lda #$5352
  ldx #BTMP
  ldy #$0010
  jsl xr_put
  lda BPH
  cmp #$0008
  bne bd_n
  lda BMD                  ; the flight: slowest second, waiting
  xba
  lsr
  lsr
  lsr
  tax
  lda BMIN
  sta BRES+18,x
  lda BMD
  bne bd_n
  lda #$4D53               ; SM: samples
  ldx #SMPT
  ldy #$0004
  jsl xr_put
  lda BFSN
  and #$FFFE
  beq bd_n
  tay
  lda #$5346               ; FS
  ldx #BFSB
  jsl xr_put
bd_n: inc BPH
  stz BINIT
  lda BMD
  cmp #$0002
  beq bd_f
  lda BPH
  cmp #$0009
  bcc bn_new
  lda BMD
  beq bd_x
  lda BSEEN                ; the chip may work again
  sta CHIP
bd_x: jmp bs_next
bd_f: lda BPH
  cmp #$0008
  bcs bd_x
bn_new: lda BMD            ; the step for the save: 20 chip, 40 CPU, 60 fast + place
  inc
  asl
  asl
  sta.b T0
  asl
  asl
  clc
  adc.b T0
  clc
  adc BPH
  jsl xr_stage
  jsr init_again
  .m16
  stz BJOY
  stz JOYNEW
  stz BFR
  stz BIDX
  lda #$7FFF
  sta BMIN
  lda BPH
  cmp #$0008
  bcs bw_3
  jsr bn_spot
  bra bw_4
bw_3: ldx #$0000
  jsr bn_point
bw_4: clc
  adc #$0029
  sta EYEZ
  lda VBL
  sta LASTV
  lda #$0001
  sta BINIT
  jmp bn_copy
; place BPH: position and angle; A = floor
bn_spot: lda BPH
  sta.b T0
  asl
  clc
  adc.b T0
  asl
  tax
  lda.l BSPOT,x
  sta PX
  lda.l BSPOT+2,x
  sta PY
  lda.l BSPOT+4,x
  sta PANG
  jmp bn_place
; X = mode * 32 + part * 2
bn_slot: lda BMD
  xba
  lsr
  lsr
  lsr
  sta.b T0
  lda BPH
  asl
  adc.b T0
  tax
  rts

; ---- 3, 5: are the pictures right? Eight rounds of the eight places, nothing moving
bs_check2: lda BSUB
  bne bc_go
  lda BCHIP
  beq bc_go
  ldx #TX_FAST             ; from here on the console may hang: the record is closed first and opened again
  jsr bn_tx
  jsl xr_close
bc_go: lda #$0002
  bra bc_0
bs_check: lda #$0000
bc_0: sta BMD
  lda CHIP
  beq bc_skip0
  lda BSUB
  beq bc_1
  jmp bc_died
bc_skip0: lda BSUB
  beq bc_skip
  jmp bc_died
bc_skip: jmp bs_next
bc_1: inc BSUB
  jsr bn_copy
  lda BMD
  asl
  asl
  asl
  asl
  clc
  adc #$0032
  jsl xr_stage
  jsr bn_empty
  stz BTRY                 ; a wrong picture was described
  stz BRND
  stz BCKH
bc_r: stz BPH
bc_p: jsr bn_view
  lda BMD
  jsr bn_pic
  jsr bn_hash
  pha
  ldx BMD
  inc BCKN,x
  lda BPH
  asl
  tax
  lda BRND
  bne bc_2
  lda BCKH                 ; first round: all places in one number, and each by itself
  asl
  adc $01,s
  sta BCKH
  lda $01,s
  sta BTMP+4,x
bc_2: pla
  cmp.l BHASH,x
  beq bc_ok
  ldx BMD
  inc BCKW,x
  lda BTRY
  bne bc_ok
  inc BTRY
  jsr bn_cols
bc_ok: jsr bn_copy
  jsr bn_show
  inc BPH
  lda BPH
  cmp #$0008
  bcc bc_p
  lda BRND
  bne bc_3
  lda BCKH
  sta BTMP+22
  lda #BHALL
  sta BTMP+20
  lda #$4B43               ; CK
  ldx #BTMP+20
  ldy #$0004
  jsl xr_put
  lda BMD
  sta BTMP
  stz BTMP+2
  lda #$4850               ; PH: mode, 0, the eight numbers
  ldx #BTMP
  ldy #$0014
  jsl xr_put
  jsr bn_copy
bc_3: inc BRND
  lda BRND
  cmp #$0008
  bcc bc_r
  jsr bn_cw
  jmp bc_skip
bc_died: jsr bn_cw
  jsr bn_lost
  jmp bs_next
; CP: pictures checked, right ones, mode
bn_cw: ldx BMD
  stx BTMP+4
  lda BCKN,x
  sta BTMP
  sec
  sbc BCKW,x
  sta BTMP+2
  lda #$5043
  ldx #BTMP
  ldy #$0006
  jsl xr_put
  rts
; h = h rotated left + next word, over the finished picture
bn_hash: lda.b FBCUR
  tax
  ldy #$0FC0
  lda #$0000
bh_l: asl
  adc.l $7E0000,x
  inx
  inx
  dey
  bne bh_l
  rts
; CC: mode * 256 + place, then one sum (8 bits) for each of the 112 columns
bn_cols: lda BMD
  xba
  ora BPH
  sta CLT
  ldx.b FBCUR
  ldy #$0000
  sep #$20
bl_c: lda #$48
  sta.b T0
  lda #$00
bl_r: clc
  adc.l $7E0000,x
  inx
  dec.b T0
  bne bl_r
  sta CLT+2,y
  iny
  cpy #W
  bcc bl_c
  rep #$20
  lda #$4343
  ldx #CLT
  ldy #$0072
  jsl xr_put
  rts

; ---- the chip stopped: write down where, get everything back that may be damaged, try to wake it
bn_lost: lda BSTEP
  sta BTMP
  lda BPH
  sta BTMP+2
  jsr bn_slot
  lda BSTEP
  cmp #$0002
  beq bk_m
  cmp #$0006
  bne bk_n
bk_m: lda #$FFFE           ; this scene and the rest of the step
bk_l: sta BRES,x
  inx
  inx
  pha
  txa
  and #$001F
  tay
  pla
  cpy #$0014
  bcc bk_l
bk_n: lda #$4000
  sta FBNEXT
  stz READY
  sep #$20
  lda #$5C
  sta JV
  lda #$7F
  sta JV+3
  rep #$20
  jsr bn_near
  jsr bn_sync
  lda BTRY
  sta BTMP+4               ; attempts until it answered with its name; $FFFF: never
  lda CHIP
  sta BTMP+6
  lda #$4F4C               ; LO: step, place, attempts, 1 = works again
  ldx #BTMP
  ldy #$0008
  jsl xr_put
  rts
; the code for enlarged walls in $7F once more
bn_near: ldx #$0000
bn_n1: lda.l NEARROM,x
  sta.l $7F0000,x
  inx
  inx
  cpx #NEARLEN
  bcc bn_n1
  rts
; IDENT is command 0: feed zeros and read until the chip gives its name three times
bn_sync: stz CHIP
  stz BTRY
by_1: inc BTRY
  lda BTRY
  cmp #$1800
  bcs by_no
  jsr bn_ident
  bcs by_no
  cmp #DSPX_SIG
  bne by_2
  cpy #DSPX_ID
  bne by_2
  jsr bn_ident
  bcs by_no
  cpy #DSPX_ID
  bne by_1
  jsr bn_ident
  bcs by_no
  cpy #DSPX_ID
  bne by_1
  inc CHIP
  rts
by_2: lda BTRY
  and #$003F
  bne by_1
  sep #$20                 ; perhaps half a word off
  lda $6000
  rep #$20
  bra by_1
by_no: lda #$FFFF
  sta BTRY
  rts

; a copy of the results in $7F: the chip's words choose addresses in $7E only, so a lost word cannot reach it
bn_copy: ldx #$0000
bz_1: lda $1D00,x
  sta.l BKUP,x
  inx
  inx
  cpx #$0140
  bcc bz_1
  rts
; after a chip that hung or a crash with the faster code: the results come back from the copy
bn_check: lda.l BKUP
  cmp #$0005
  bcc bz_x
  ldx #$0000
bz_3: lda.l BKUP,x
  sta $1D00,x
  inx
  inx
  cpx #$0140
  bcc bz_3
  lda #$0001
  sta BSUB
bz_x: rts
; the CPU ran into a zero
bn_brk: rep #$38
  ldx #$1FFF
  txs
  lda #$0000
  tcd
  sep #$20
  lda #$80
  pha
  plb
  rep #$20
  stz CHIP
  stz STATE                ; a stray copy may have hit the game's own variables: the screen's clock,
  stz READY
  stz SQW                  ; the queue of effects
  stz SQR
  ldx #$0060               ; and the copy channels
bn_b1: lda #$8000
  sta $4300,x
  txa
  sec
  sbc #$0010
  tax
  bne bn_b1
  lda #$1900
  sta $4370
  sep #$20
  lda #^RAMPS
  sta $4364
  lda #$7E
  sta $4374
  lda #<L_BLANK
  sta $4209
  stz $420A
  lda $4211
  rep #$20
  jsr bn_check
  inc BTO
  cli
  jmp main

; ---- 7: finish
bs_end: lda BTO
  tax
  lda #$4F54               ; TO
  jsl xr_word
  ldx #TX_END
  jsr bn_tx
  ldx #$0000               ; average of the eight places in each mode
be_m: phx
  lda BRES,x
  beq be_0
  stz.b T0
  ldy #$0008
be_a: lda BRES,x
  cmp #$FFFE
  beq be_l
  clc
  adc.b T0
  sta.b T0
  inx
  inx
  dey
  bne be_a
  lda.b T0
  jsr sar3
be_l: plx
  sta BRES+20,x
  phx
be_0: plx
  txa
  clc
  adc #$0020
  tax
  cpx #$0060
  bcc be_m
  lda #$0063
  jsl xr_stage
  jsl xr_close
  lda #$0000
  rol
  sta BSAVED
  stz BPG
  lda #$FFFF
  sta BKEY
  inc BSTEP
; ---- 8: pages; A or B turns the page, START runs everything again
bs_page: rts

; A * Y / X, 32 bits in between
bn_md: sta.b MA
  sty.b MB
  cpx #$0000
  bne bf_0
  inx
bf_0: phx
  jsr umul
  pla
  sta.b T2
  lda #$0000
  ldx #$0020
bf_l: asl.b MR
  rol.b MR+2
  rol
  cmp.b T2
  bcc bf_n
  sbc.b T2
  inc.b MR
bf_n: dex
  bne bf_l
  lda.b MR
  rts

; time in scanlines, 16 bits
bn_time: lda VBL
  sta.b T0
  sep #$20
  lda $2137
  lda $213F
  lda $213D
  xba
  lda $213D
  and #$01
  xba
  rep #$20
  sta.b T1
  lda VBL
  cmp.b T0
  bne bn_time
  lda.b T1                 ; lines since line 206, where VBL counts
  sec
  sbc #L_BLANK
  bcs bi_1
  adc BLPF
bi_1: sta.b T1
  phx
  phy
  lda VBL
  and #$00FF               ; 16 bits of the product are enough
  sta.b MA
  lda BLPF
  sta.b MB
  jsr umul
  lda VBL
  xba
  and #$00FF
  sta $1E8E
  lda.b MR
  clc
  adc.b T1
  sta.b T1
  lda $1E8E                ; high byte * 262 * 256
  sta.b MA
  jsr umul
  lda.b MR
  xba
  and #$FF00
  clc
  adc.b T1
  ply
  plx
  rts

; 24 letters at X in the list of texts -> TX
bn_tx: ldy #$0000
bx_l: lda.l BNTX,x
  sta BSTR,y
  inx
  inx
  iny
  iny
  cpy #$0018
  bcc bx_l
  lda #$5854
  ldx #BSTR
  ldy #$0018
  jsl xr_put
  rts

; ---- single pictures without anything moving
bn_empty: jsr init_again
  .m16
  ldx #SSHN-2
bp_e: stz SSH,x
  dex
  dex
  bpl bp_e
  rts
bn_view: jsr bn_spot
  clc
  adc #$0029
  sta EYEZ
  rts
; one picture: A = 0 as in the game, 2 faster port code, 4 counting
bn_pic: stz BEAT
  cmp #$0002
  beq bn_pf
  bcs bn_pw
  jmp draw
bn_pf: jsl FARFAST
  rts
bn_pw: jsl FARWAIT
  rts
bn_show: stz BEAT
bp_w: lda READY
  bne bp_w
  lda FBNEXT
  sta UPSRC
  eor #$6000
  sta FBNEXT
  inc READY
  lda VBL
  sta LASTV
  rts
; the picture of a timed scene
bn_draw: lda BMD
  cmp #$0002
  beq bn_pf
  jmp draw

; the number over the picture: eight sprites behind those of the weapon
bn_over: .m16
  lda BFPS
  jsr bn_dig
  ldx #$0000
bo_l: lda.l BOPOS,x
  sta.l OAMS+$60,x
  inx
  inx
  inx
  inx
  cpx #$0020
  bcc bo_l
  ldx BD0
  beq bo_1
  lda.l BOTILE,x
  bra bo_2
bo_1: lda.l BOTILE+20
  ora #$0000
  lda #$F000
  sta.l OAMS+$60
  lda.l BOTILE
bo_2: sta.l OAMS+$62
  ldx BD0+2
  lda.l BOTILE,x
  sta.l OAMS+$66
  lda.l BOTILE+20
  sta.l OAMS+$6A
  ldx BD0+4
  lda.l BOTILE,x
  sta.l OAMS+$6E
  lda.l BOTILE+22
  sta.l OAMS+$72
  lda.l BOTILE+24
  sta.l OAMS+$76
  ldx #$0000
  lda CHIP
  beq bo_c
  lda BMD
  cmp #$0002
  bne bo_3
  ldx #$0008
  bra bo_3
bo_c: ldx #$0004
bo_3: lda.l BOTILE+26,x
  sta.l OAMS+$7A
  lda.l BOTILE+28,x
  sta.l OAMS+$7E
  rts
; A -> three digits, times two, in BD0
bn_dig: ldy #$0000
bg_1: cmp #$0064
  bcc bg_2
  sbc #$0064
  iny
  iny
  bra bg_1
bg_2: sty BD0
  ldy #$0000
bg_3: cmp #$000A
  bcc bg_4
  sbc #$000A
  iny
  iny
  bra bg_3
bg_4: sty BD0+2
  asl
  sta BD0+4
  rts


; ---- the pages
bn_page: .m16
  ldx #$007C
  lda #$F000
bq_o: sta.l OAMS,x
  dex
  dex
  dex
  dex
  bpl bq_o
  lda $4218
  tax
  eor BKEY
  stx BKEY
  and BKEY
  bit #$1000               ; START: everything again
  beq bq_k
  lda BCHIP
  sta CHIP
  stz BSTEP
  jmp init_again
bq_k: bit #$8080
  beq bq_n
  lda BPG
  inc
  cmp #$0003
  bcc bq_g
  lda #$0000
bq_g: sta BPG
bq_n: lda FBNEXT
  sta.b FBCUR
  tax
  ldy #$0FC0
  lda #$0000
bq_c: sta.l $7E0000,x
  inx
  inx
  dey
  bne bq_c
  lda BPG                  ; 12 lines of 28 letters
  asl
  tax
  lda.l BPAGES,x
  tax
  stz BLIN
bq_l: lda BLIN
  asl
  sta.b T0
  asl
  clc
  adc.b T0                 ; * 6 rows
  adc.b FBCUR
  sta BADR
  lda #$001C
  sta.b T7
bq_t: lda.l BTEXT,x
  and #$00FF
  phx
  jsr bn_put
  plx
  inx
  dec.b T7
  bne bq_t
  inc BLIN
  lda BLIN
  cmp #$000C
  bcc bq_l
  lda BSAVED               ; words chosen by what happened
  asl
  sta BVF
  ldx #$0000
  ldy BCKN
  lda BCKW
  jsr bn_word
  ldx #$0002
  ldy BCKN+2
  lda BCKW+2
  jsr bn_word
  stz BVF+6
  lda BHZ
  cmp #$0259
  beq bq_y
  inc BVF+6
bq_y: lda BPG              ; the numbers: place in the picture, address, kind
  asl
  tax
  lda.l BFIELDS,x
  tax
bq_f: lda.l BTEXT,x
  cmp #$FFFF
  beq bq_x
  clc
  adc.b FBCUR
  sta BADR
  lda.l BTEXT+2,x
  tay
  lda $0000,y
  sta.b T6
  lda.l BTEXT+4,x
  phx
  jsr bn_field
  plx
  txa
  clc
  adc #$0006
  tax
  bra bq_f
bq_x: rts
; 0 all 64 pictures right, 1 some wrong, 2 not finished
bn_word: cpy #$0040
  bcs bq_w1
  lda #$0002
  bra bq_w2
bq_w1: cmp #$0001
  lda #$0000
  rol
bq_w2: sta BVF+2,x
  rts
; kinds: 0 tenths, a dash for 0; 1 whole number; 2 tenths; from 4 on a text list (word address): value = 0, 1, more
bn_field: cmp #$0004
  bcs bv_text
  cmp #$0001
  beq bv_int
  bcs bv_ten
  lda.b T6
  beq bv_none
  cmp #$FFFE
  beq bv_lost
bv_ten: lda.b T6
  cmp #$03E8
  bcs bv_big
  jsr bn_dig
  lda BD0
  beq bv_sp
  lsr
  clc
  adc #$0030
  bra bv_d1
bv_sp: lda #$0020
bv_d1: jsr bn_put
  jsr bv_two
  rts
bv_big: lda #$0039         ; 99.9 and more
  jsr bn_put
  lda #$0039
  jmp bn_put
bv_two: lda BD0+2
  lsr
  clc
  adc #$0030
  jsr bn_put
  lda #$002E
  jsr bn_put
  lda BD0+4
  lsr
  clc
  adc #$0030
  jmp bn_put
bv_none: lda #$0020
  jsr bn_put
  lda #$0020
  jsr bn_put
  lda #$0020
  jsr bn_put
  lda #$002D
  jmp bn_put
bv_lost: ldx #$0000
bv_l1: lda.l BLOSTT,x
  and #$00FF
  phx
  jsr bn_put
  plx
  inx
  cpx #$0004
  bcc bv_l1
  rts
bv_int: lda.b T6           ; three places
  cmp #$03E8
  bcc bv_i1
  lda #$03E7
bv_i1: jsr bn_dig
  lda #$0020               ; what stands for a leading zero
  sta.b T6
  lda BD0
  jsr bv_i2
  lda BD0+2
  jsr bv_i2
  lda #$0030
  sta.b T6
  lda BD0+4
bv_i2: lsr
  beq bv_i3
  clc
  adc #$0030
  ldx #$0030
  stx.b T6
  jmp bn_put
bv_i3: lda.b T6
  jmp bn_put
bv_text: tax               ; twelve letters each
  lda.b T6
  beq bv_t0
  cmp #$0001
  beq bv_t1
  txa
  clc
  adc #$0018
  tax
  bra bv_t0
bv_t1: txa
  clc
  adc #$000C
  tax
bv_t0: ldy #$000C
bv_t2: lda.l BTEXT,x
  and #$00FF
  phx
  phy
  jsr bn_put
  ply
  plx
  inx
  dey
  bne bv_t2
  rts
; letter A at BADR, three columns of five points and an empty one
bn_put: sec
  sbc #$0020
  sta.b T0
  asl
  clc
  adc.b T0
  tax
  lda BADR
  tay
  clc
  adc #$0120
  sta BADR
  lda #$0003
  sta.b T1
bu_c: lda.l BFONT,x
  sta.b T0
  phx
  tyx
  sep #$20
  lda #BTXC
  lsr.b T0
  bcc bq_1
  sta.l $7E0000,x
bq_1: lsr.b T0
  bcc bq_2
  sta.l $7E0001,x
bq_2: lsr.b T0
  bcc bq_3
  sta.l $7E0002,x
bq_3: lsr.b T0
  bcc bq_4
  sta.l $7E0003,x
bq_4: lsr.b T0
  bcc bq_5
  sta.l $7E0004,x
bq_5: rep #$20
  txa
  clc
  adc #$0048
  tay
  plx
  inx
  dec.b T1
  bne bu_c
  rts


; ---- record.asm as it came
.m16
.x16
XR_NAME: db $44,$4F,$4F,$4D,$20,$20,$20,$20
""" + RECORD

def count_poll(n):
    """a wait that counts how often the chip was not ready. It counts after the answer is there, when the chip already stands and
    waits for the SNES; so the counting hides next to nothing. The turns take as long as those of the game (46 clocks, there 52)"""
    k = 4
    return "\n".join([l for i in range(k) for l in ("bit $7000", f"  bmi po{n}_{i}")][0:1] + [f"  bmi po{n}_0"] + [l for i in range(1, k) for l in ("  bit $7000", f"  bmi po{n}_{i}")]
                     + ["  jsr pwait", "  inc WNL"] + [f"po{n}_{i}: inc WNL" for i in range(k - 1, 0, -1)] + [f"po{n}_0: inc WNC"])


FAR = """
; the drawing part of this copy, called from the other bank
far_draw: .m16
  .x16
  phb
  sep #$20
  lda #$80                 ; the chip's port as everywhere else; no table is read through this bank
  pha
  plb
  rep #$20
  jsr draw
  plb
  rtl
things_in: jsl.l TH80      ; the things of an area: the game's own routine, waits and all
  rts
draw_cpu: rts              ; never without the chip
to8: rts                   ; for draw_cpu only
; a long wait in the counting build: one turn takes 108 master clocks
pwait: inc WNB
  bit $7000
  bpl pwait
  rts
"""

SAMPLE = """
; three times a frame: does the SNES stand in a wait for the chip?
  inc SMPT
  lda 12,s                 ; program bank and address of what was interrupted
  and #$FF00
  xba
  cmp #$0080
  bcc sm_x9
  lda 11,s                 ; the address
  tax
  lda 12,s
  and #$FF00
  cmp #$8000
  beq sm_80
  lda.l $810000,x
  bra sm_op
sm_80: lda.l $800000,x
sm_op: cmp #$FB10            ; bpl to the line before
  beq sm_in
  cmp #$002C               ; bit $xx00
  bne sm_x9
sm_in: inc SMPW
sm_x9: .m16
"""

SPOTS = ["start", "start hall", "zigzag door", "zigzag room", "outdoor", "computer room", "near wall", "exit"]
NAMES = ["START", "START HALL", "ZIGZAG DOOR", "ZIGZAG ROOM", "OUTDOOR", "COMPUTER ROOM", "WALL UP CLOSE", "EXIT"]
BUILD = 3
TEXTS = {"TX_HEAD": "MODE 2 = CHIP, FAST PORT", "TX_NOCHIP": "NO CHIP: CPU PART ONLY", "TX_FAST": "FAST PORT PART BEGINS", "TX_END": "ALL PARTS WERE REACHED"}

# 3 x 5 letters, own design: five rows of three points
_G = {"A": "010101111101101", "B": "110101110101110", "C": "011100100100011", "D": "110101101101110", "E": "111100110100111", "F": "111100110100100",
      "G": "011100101101011", "H": "101101111101101", "I": "111010010010111", "J": "001001001101010", "K": "101101110101101", "L": "100100100100111",
      "M": "101111111101101", "N": "110101101101101", "O": "010101101101010", "P": "110101110100100", "Q": "010101101111011", "R": "110101110101101",
      "S": "011100010001110", "T": "111010010010010", "U": "101101101101111", "V": "101101101101010", "W": "101101111111101", "X": "101101010101101",
      "Y": "101101010010010", "Z": "111001010100111", "0": "111101101101111", "1": "010110010010111", "2": "110001010100111", "3": "110001010001110",
      "4": "101101111001001", "5": "111100110001110", "6": "011100111101111", "7": "111001010010010", "8": "111101111101111", "9": "111101111001110",
      ".": "000000000000010", "-": "000000111000000", "/": "001001010100100", "+": "000010111010000", "%": "101001010100101", ",": "000000000010100", ":": "000010000010000"}


def font():
    """columns of 5 bits, letters 32-90"""
    o = bytearray()
    for c in range(32, 91):
        g = _G.get(chr(c), "0" * 15)
        o += bytes(sum(int(g[r * 3 + k]) << r for r in range(5)) for k in range(3))
    return bytes(o)



def texts():
    o, at = bytearray(), {}
    for k, v in TEXTS.items(): at[k] = len(o); o += v.ljust(24)[:24].encode()
    return bytes(o), at


def addresses():
    return {n: int(v, 16) for n, v in re.findall(r"^(\w+) = \$(\w+)", EQU, re.M)}


def pages(L):
    """-> bytes, starts of the pages, starts of their fields. L: addresses of the results"""
    A = lambda m, p: L["BRES"] + m * 32 + p * 2
    P = [["DOOM BENCHMARK      A: MORE ", "", "FPS           CHIP  CPU FAST", "LEVEL RUN", "SLOWEST SEC", "8 PLACES AVG", "RUN: CHIP WAITS     %",
          "PICTURE CHECK", "FAST PORT", "CHIP TIMEOUTS", "", ""],
         ["FPS           CHIP  CPU FAST"] + NAMES + ["LEVEL RUN", "", "A: MORE   START: RUN AGAIN"],
         ["ONE PICTURE   WAIT % ANSWERS"] + [n for n in NAMES] + ["WAITS: SNES WAITS FOR CHIP", "ANSWERS: PIECES IT NAMED", "A: MORE   START: RUN AGAIN"]]
    F = [[(1, 0, "BVF+6", "console"), (1, 14, "BCHIP", "chip"), (10, 0, "BVF", "saved1"), (10, 12, "BVF", "saved2"), (11, 0, "BVF", "reset1"), (11, 12, "BVF", "reset2"),
          (7, 14, "BVF+2", "check"), (8, 14, "BVF+4", "check"), (9, 14, "BTO", 1), (6, 16, "BWT+16", 0)] +
         [(r, 14 + 5 * m, A(m, p), 0) for r, p in ((3, 8), (4, 9), (5, 10)) for m in range(3)],
         [(1 + p, 14 + 5 * m, A(m, p), 0) for p in range(9) for m in range(3) if not (m == 2 and p == 8)],
         [f for p in range(8) for f in ((1 + p, 14, L["BWT"] + p * 2, 2), (1 + p, 21, L["BANS"] + p * 2, 1))]]
    T = {"console": ["NTSC", "PAL", "PAL"], "chip": ["CHIP MISSING", "CHIP FOUND", ""], "saved1": ["RESULTS SAVE", "", "NOT SAVED:"], "saved2": ["D.", "", ""],
         "reset1": ["NOW RESET TO", "", "TAKE A PHOTO"], "reset2": [" THE X6 MENU", "", ""], "check": ["SAME AS PC", "DIFFERENT", "NOT RUN/LOST"]}
    o, at = bytearray(4), {}
    for k, v in T.items(): at[k] = len(o); o += b"".join(t.ljust(12)[:12].encode() for t in v)
    ps, fs = [], []
    for p in P: ps.append(len(o)); assert len(p) == 12; o += b"".join(l.ljust(28)[:28].encode() for l in p)
    def addr(a):
        if isinstance(a, int): return a
        n, _, k = a.partition("+"); return L[n] + int(k or 0)
    import struct
    for f in F:
        fs.append(len(o))
        for r, c, a, k in f: o += struct.pack("<HHH", c * 288 + r * 6, addr(a), at[k] if isinstance(k, str) else k)
        o += b"\xff\xff"
    return bytes(o), ps, fs


def cells(np):
    """16 x 16 sprites: digits, point, 'FPS' in two, 'CHIP' in two, 'CPU' in two. 0 empty, 1 light, 2 dark edge"""
    def word(w):
        a = np.zeros((16, 8 * len(w) + 16), int)
        for i, ch in enumerate(w):
            for r in range(5):
                for k in range(3):
                    if _G.get(ch, "0" * 15)[r * 3 + k] == "1": a[2 + r * 2:4 + r * 2, 1 + i * 8 + k * 2:3 + i * 8 + k * 2] = 1
        e = np.pad(a == 1, 1)
        near = sum(np.roll(np.roll(e, dy, 0), dx, 1) for dy in (-1, 0, 1) for dx in (-1, 0, 1)) > 0
        a[(a == 0) & near[1:-1, 1:-1]] = 2
        return a
    o = [word(c)[:, :16] for c in "0123456789."]
    for w in ("FPS", "CHIP", "CPU", "FAST"): a = word(w); o += [a[:, :16], a[:, 16:32]]
    return o
