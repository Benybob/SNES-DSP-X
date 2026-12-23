"""Sound on the game's side: filling the sound chip at start, a small queue of effects, volume by distance and left/right by direction."""

EQU = """
SNDQ = $1CC0                ; 8 effects waiting: number, left, right, spare
SQW = $1CE0
SQR = $1CE2
SNDC = $1CE4
SNDOK = $1CE6
MUSON = $1CE8
SNX = $1CEA
SNY = $1CEC
SNO = $1CEE
SNL = $1CF0
SNR = $1CF2
SND_D = $1CF4
SNDX = $1CF6
SNDY = $1CF8
"""

CODE = """
; ================================================================ sound
; the sound chip's own loader takes a byte at a time; every wait has an end, without an answer the game stays silent
init_sound: .m16
  .x16
  stz SNDOK
  ldy #$0000
is_1: lda $2140
  cmp #$BBAA
  beq is_go
  iny
  bne is_1
  rts
is_go: lda #SPCW
  sta.b T0
  sep #$20
  lda #^SPC
  sta.b T1
  ldx #$0200
  stx $2142
  lda #$01
  sta $2141
  lda #$CC
  sta $2140
  ldx #$0000
is_2: cmp $2140
  beq is_3
  inx
  bne is_2
  bra is_no
is_3: ldy #$0000
is_l: lda [T0],y
  sta $2141
  tya
  sta $2140
  ldx #$0000
is_4: cmp $2140
  beq is_5
  inx
  bne is_4
  bra is_no
is_5: iny
  cpy #SPCLEN
  bne is_l
  ldx #$0500               ; start the player
  stx $2142
  stz $2141
  tya
  inc
  bne is_6
  inc
is_6: sta $2140
  ldx #$0000
is_7: lda $2140
  cmp #$C3
  beq is_8
  inx
  bne is_7
  bra is_no
is_8: ldx #$FFFF           ; bring both sides to the same count
  stx $2141
  sta $2140
  rep #$20
  lda #$00C3
  sta SNDC
  sta SNDOK
  lda #$00FF               ; music from the start
  sta MUSON
  jmp snd
is_no: rep #$20
  rts

; one waiting effect per screen frame goes over (from the interrupt; keeps nothing but the data bank)
snd_irq: .m8
  lda SNDOK
  beq si_x
  lda $2140
  cmp SNDC
  bne si_x
  lda SQR
  cmp SQW
  beq si_x
  rep #$20
  and #$0007
  asl
  asl
  tax
  sep #$20
  lda SNDQ,x
  sta $2141
  lda SNDQ+1,x
  sta $2142
  lda SNDQ+2,x
  sta $2143
  lda SNDC
  inc
  sta SNDC
  sta $2140
  lda SQR
  inc
  and #$07
  sta SQR
si_x: rts

; effect A (from 1) at full strength in the middle. Keeps X and Y.
snd: .m16
  sta SNO
  lda #$0068
  sta SNL
  sta SNR
sn_put: phx
  lda SNDOK
  beq sn_x
  lda SQW
  asl
  asl
  tax
  lda SNO
  dec
  sep #$20
  sta SNDQ,x
  lda SNL
  sta SNDQ+1,x
  lda SNR
  sta SNDQ+2,x
  rep #$20
  lda SQW
  inc
  and #$0007
  cmp SQR
  beq sn_x                 ; full: this one is lost
  sta SQW
sn_x: plx
  rts

; effect A in the middle of the room at sector offset Y
snd_sec: .m16
  sta SNO
  phx
  tya
  lsr
  tax
  lda.l SECXY,x
  sta SNX
  lda.l SECXY+2,x
  sta SNY
  plx
  bra snd_xy
; effect A at thing X
snd_th: .m16
  sta SNO
  lda TX,x
  sta SNX
  lda TY,x
  sta SNY
snd_xy: phx
  phy
  lda.b T0
  pha
  lda.b T1
  pha
  lda.b T2
  pha
  lda.b T3
  pha
  lda SNX
  sec
  sbc PX
  sta SNDX
  bpl sx_1
  eor #$FFFF
  inc
sx_1: sta.b T0
  lda SNY
  sec
  sbc PY
  sta SNDY
  bpl sx_2
  eor #$FFFF
  inc
sx_2: cmp.b T0
  bcs sx_3
  ldy.b T0
  sta.b T0
  tya
sx_3: lsr.b T0             ; the larger one plus half the smaller one
  clc
  adc.b T0
  sta SND_D
  cmp #$04B0
  bcs sx_x                 ; too far to hear
  lda #$04B0
  sec
  sbc SND_D
  lsr
  lsr
  lsr
  cmp #$0080
  bcc sx_4
  lda #$007F
sx_4: sta SNL
  sta SNR
  lda SND_D
  cmp #$0030
  bcc sx_put
  lda SNDX
  ldy SNDY
  jsr rotp
  cmp #$0000
  bpl sx_r
  eor #$FFFF
  inc
  jsr sx_side
  sta SNR
  bra sx_put
sx_r: jsr sx_side
  sta SNL
sx_put: jsr sn_put
sx_x: pla
  sta.b T3
  pla
  sta.b T2
  pla
  sta.b T1
  pla
  sta.b T0
  ply
  plx
  rts
; A = how far to the side -> volume of the far ear
sx_side: asl
  asl
  cmp SND_D
  bcc sx_s0
  lsr
  cmp SND_D
  lda SNL
  bcc sx_s1
  lsr
sx_s1: lsr
  rts
sx_s0: lda SNL
  rts
"""
