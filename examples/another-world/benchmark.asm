; The benchmark of Another World: five fixed scenes with fixed button presses, timed, checked
; and saved. This is the whole benchmark code, shown for reading and reuse. It is assembled
; together with the game's new drawing code, which is only in the patch, and with
; bench/record.asm from the top of this repository (xr_open, xr_put, and so on).
;
; A small script adds the constants (C_...), the scene list, the button presses, the expected
; picture checks (exptab), the texts (t_..., tx_...) and the font. "HASHROW" is
;     asl a / adc $0008,x / asl a / adc $000A,x / ... / adc $0076,x
;
; It is called from the game at these places:
;   bboot   at the start, in place of the title screen
;   bstart  a level is loaded, before its first frame
;   bpace   a frame is finished, before it is shown (in the game this holds the frame back)
;   bpad    the script reads the controller
;   bsame   the script loads something: the same sounds are not sent twice
;   btick   each VBlank interrupt; birqe: at the end of its video upload
;   bflip   before drawing on: is the last frame on the screen yet?
;   bton, btoff   around page copies and clears
;
; The wait for the chip counts too. When a word is ready at once, nothing is added. If not:
;     cwb: ldx #$C000
;     cwba: lda [@STATP]   ; 14 turns in a scanline
;      bmi cwbb
;      inx
;      bne cwba            ; 16384 turns without an answer: go on without the chip
;     cwbb: txa
;      and #$3FFF
;      clc
;      adc WI              ; turns waited
;      sta WI
;      ... and WN goes up by one

BV = $7E1500
BSTEP = $1500     ; step now
BPIC = $1502      ; frames since the scene began
BNEW = $1504      ; a new scene is loading
BTICK = $1506     ; VBlanks, counted at scanline 193
BPAD = $1508
BLPF = $150A      ; scanlines in a frame
BT0 = $150C       ; last time: VBlank, scanline
BL0 = $150E
BTOT = $1510      ; scanlines in all
BMAX = $1514
BSEC = $1516      ; scanlines and frames in this second
BSECN = $1518
BSLOW = $151A     ; slowest second, fps x 10
BFSN = $151C
BASK = $151E      ; frames the script asked for
BIRQ = $1520      ; scanlines in the upload interrupt
BCOP = $1524      ; ... copying and clearing pages
BFLW = $1528      ; ... waiting to show the frame
BCKN = $152C      ; picture checks so far * 2
BCK = $152E
BHAVE = $1530     ; the chip is there and has not stopped
BID1 = $1532
BID2 = $1534
BNOSAV = $1536
BMODE = $1538
BSCN = $153A      ; scene * 2
BTO = $153C       ; chip timeouts
BBAD = $153E      ; picture checks that differ
BIDW = $1540      ; wrong answers of the IDENT loop
BIDN = $1542
BT1 = $1544
BL1 = $1546
MA = $1548
MB = $154A
HI = $154C
LO = $154E
DV = $1550
P0 = $1552
P1 = $1554
P2 = $1556
ATTR = $1558
TA = $155A        ; bton: VBlank, scanline
TB = $155C
BWL = $155E       ; scanlines waiting in all (2 words)
BVB = $1562
BSUM = $1564      ; for the last line: chip frames*2, chip VBlanks, CPU the same
BIDL = $156C
BASKS = $156E     ; all scenes: frames asked for
BSTOP = $1570     ; step and frame where the chip stopped
BSTOPP = $1572
BRES = $1574       ; the sounds that are loaded
RB = $1580        ; one entry being made, 16 words
BFS = $15A0       ; frames in each second
BHL = $15D0       ; picture checks found, up to 24
ROWS = $1600      ; results per step, 8 bytes: done, fps x 10, slowest x 10, share of waiting x 10
TM = $1680        ; text of the results screen: 26 rows, up to $1CFF
; counters in the engine's own page
WI = $0FD0        ; turns of the waiting loops (2 words)
WN = $0FD4        ; how often it had to wait (2 words)
WC = $0FD8        ; shapes given to the chip
WP = $0FDA        ; shapes in all
WT = $0FDC        ; timeouts
XR_BASE = $700000
XR_W = $7E1480
XR_DR = $308000
XR_SR = $30C000

org $93E0AC
; ---- instead of the title: get everything ready, then load the first scene
bboot: phb
 phk
 plb
 stz $12
 stz $0E64
 stz $0E26
 ldx #$017E
bb_1: stz $1500,x
 dex
 dex
 bpl bb_1
 sep #$20
 lda $213F
 and #$10
 rep #$20
 bne bb_2
 lda #262
 bra bb_3
bb_2: lda #312
bb_3: sta BLPF
 lda #$0000
 sta $10CA        ; ask the chip anew
 lda #C_BUILD
 jsl xr_open
 lda #$0000
 rol a
 sta BNOSAV
 lda #$0001
 jsl xr_stage
 jsl xr_sys
 lda #$0002
 jsl xr_stage
 sep #$20
 lda.l $30C000
 sta RB
 lda.l $B0C000
 sta RB+1
 lda.l $604000
 sta RB+2
 lda.l $E04000
 sta RB+3
 rep #$20
 lda #$4C50
 ldx #RB
 ldy #$0004
 jsl xr_put
 jsr bload
 plb
 rtl
; the step in BSTEP: scene, mode, and the level to load
bload: lda BSTEP
 asl a
 tax
 lda.l steps,x
 and #$00FF
 asl a
 sta BSCN
 lda.l steps,x
 xba
 and #$00FF
 sta BMODE
 ldx BSCN
 lda.l scparts,x
 sta $0E48
 stz $0E26
 lda #$0001
 sta BNEW
 rts
; ---- a level has been loaded and its variables are set
bstart: stz $0B42
 stz $0E42
 stz $0E44
 lda BNEW
 bne bs_1
 jml $808A9C
bs_1: stz BNEW
 phb
 phk
 plb
 ldx BSCN
 lda scpos,x
 sta $0C42
 lda BIDN
 bne bs_2
 lda $0FB8
 sta BHAVE
bs_2: lda BHAVE        ; no chip: straight on to this scene's CPU run
 bne bs_2a
 lda BMODE
 cmp #$0001
 beq bs_2a
 inc BSTEP
 lda #$0001
 sta BMODE
bs_2a: lda BMODE
 cmp #$0001
 beq bs_cpu
 lda $0FB2
 and #$007F
 sta $0FB2
 lda $0FB6
 and #$007F
 sta $0FB6
 lda BMODE
 beq bs_3
 lda $0FB2        ; mode 2: the same chip through the fast banks
 ora #$0080
 sta $0FB2
 lda $0FB6
 ora #$0080
 sta $0FB6
bs_3: lda BHAVE
 bra bs_4
bs_cpu: lda #$0000
bs_4: sta $0FB8
 stz BPIC
 stz BTICK
 stz WT
 ldx #$001E
bs_5: stz $1510,x
 dex
 dex
 bpl bs_5
 ldx #$002E
bs_6: stz BFS,x
 dex
 dex
 bpl bs_6
 stz BCKN
 lda #$FFFF
 sta BSLOW
 jsr bpadn
 plb
 jml $808A9C
; 1024 times: is it there, and is it ours?
bident: lda #$0001
 sta BIDN
 lda BHAVE
 beq bi_8
 phd
 pea $0F00
 pld
 jsr btime
 sta BT0
 stx BL0
 lda #1024
 sta P0
bi_1: lda #$0000
 jsr biw
 bcs bi_7
 jsr bir
 bcs bi_7
 cmp #C_SIG
 beq bi_2
 inc BIDW
bi_2: jsr bir
 bcs bi_7
 cmp #C_ID
 beq bi_3
 inc BIDW
bi_3: inc BIDN
 dec P0
 bne bi_1
 dec BIDN
 jsr btime
 sta BT1
 stx BL1
 jsr bdiff
 sta BIDL
 pld
 bra bi_8
bi_7: inc BTO
 stz BHAVE
 pld
bi_8: lda BID1
 sta RB
 lda BID2
 sta RB+2
 lda BIDW
 sta RB+4
 lda BTO
 sta RB+6
 lda BIDL
 sta RB+8
 lda BHAVE
 beq bi_9
 lda #1024
bi_9: sta RB+10
 lda #$4449
 ldx #RB
 ldy #$000C
 jsl xr_put
 ldx #tx_no
 lda BHAVE
 beq bi_a
 ldx #tx_30
 lda $0FB2
 and #$0040
 beq bi_a
 ldx #tx_60
bi_a: jsr btext
 ldx #tx_sc
 jsr btext
 ldx #tx_m2
 jsr btext
 ldx #tx_aw
; text X from this bank to the save, 40 letters
btext: ldy #$0000
bx_1: lda $0000,x
 sta BFS,y
 inx
 inx
 iny
 iny
 cpy #$0028
 bne bx_1
 lda #$5854
 ldx #BFS
 jsl xr_put
 rts
biwt: ldy #$4000
 sep #$20
bw_1: lda [$B4]
 bmi bw_2
 dey
 bne bw_1
 rep #$20
 sec
 rts
bw_2: rep #$20
 clc
 rts
biw: jsr biwt
 bcs bw_3
 lda #$0000
 sta [$B0]
bw_3: rts
bir: jsr biwt
 bcs bw_4
 lda [$B0]
 clc
bw_4: rts
; ---- time now: A = VBlanks, X = scanlines after line 193
btime: php
 rep #$30
bt_1: ldx BTICK
 sep #$20
 lda $213F
 lda $2137
 lda $213D
 xba
 lda $213D
 and #$01
 xba
 rep #$20
 cpx BTICK
 bne bt_1
 cmp #193
 beq bt_1
 bcs bt_2
 adc BLPF
bt_2: sec
 sbc #193
 tax
 lda BTICK
 plp
 rts
; A = scanlines from BT0/BL0 to BT1/BL1
bdiff: lda BT1
 sec
 sbc BT0
bdif2: pha
 xba
 and #$FF00
 sta DV
 lda BLPF
 cmp #262
 beq bd_1
 pla              ; 312 = 256 + 64 - 8
 asl a
 asl a
 asl a
 pha
 asl a
 asl a
 asl a
 sec
 sbc $01,s
 bra bd_2
bd_1: pla              ; 262 = 256 + 4 + 2
 asl a
 pha
 asl a
 clc
 adc $01,s
bd_2: clc
 adc DV
 clc
 adc BL1
 sec
 sbc BL0
 plx
 rts
; ---- before each frame is shown
bpace: php
 rep #$30
 phb
 phk
 plb
 inc BPIC
 lda BPIC
 and #$0007
 bne bp_1
bp_0: lda $0800        ; a picture check: let the last upload finish, as the game would
 bne bp_0
bp_1: lda BIDN         ; the frame interrupt runs now: test the chip
 bne bp_1a
 lda BPIC
 cmp #$0002
 bne bp_1a
 jsr bident
 lda BHAVE
 and $0FB8
 sta $0FB8
bp_1a: jsr btime
 sta BT1
 stx BL1
 lda BPIC
 cmp #C_WARM
 bcs bp_2
 jmp bp_7
bp_2: bne bp_3
 ldx #$000A       ; the clock starts here
bp_2a: stz WI,x
 dex
 dex
 bpl bp_2a
 ldx #$000A
bp_2b: stz BIRQ,x
 dex
 dex
 bpl bp_2b
 jmp bp_7
bp_3: jsr bdiff
 pha
 clc
 adc BTOT
 sta BTOT
 bcc bp_4
 inc BTOT+2
bp_4: lda $01,s
 cmp BMAX
 bcc bp_5
 sta BMAX
bp_5: lda $0E40
 bne bp_5a
 inc a
bp_5a: clc
 adc BASK
 sta BASK
 inc BSECN
 pla
 clc
 adc BSEC
 sta BSEC
 cmp #15734
 bcc bp_7
 sta DV
 ldx BFSN
 lda BSECN
 sta BFS,x        ; a byte each; the next one overwrites the zero
 inc BFSN
 sta MA
 lda BLPF
 cmp #262
 beq bp_6
 lda #7801        ; 156019 / 20
 bra bp_6a
bp_6: lda #7867        ; 157343 / 20
bp_6a: sta MB
 jsr mul
 lda #20
 jsr mul2
 jsr div
 cmp BSLOW
 bcs bp_6b
 sta BSLOW
bp_6b: stz BSEC
 stz BSECN
bp_7: lda BPIC
 and #$0007
 bne bp_8
 jsr bhash
 jsr btime
 sta BT1
 stx BL1
bp_8: lda BT1
 sta BT0
 lda BL1
 sta BL0
 lda BSTEP
 inc a
 xba
 ora BPIC
 jsl xr_stage
 lda BPIC
 cmp #C_END
 bcs bp_9
 jsr bpadn
 plb
 plp
 rtl
bp_9: jsr bdone
bnext: inc BSTEP
 ldx BSTEP
 cpx #C_STEPS
 bcc bn_1
 jmp results
bn_1: jsr bload
 lda BMODE        ; without a chip only the CPU scenes
 cmp #$0001
 beq bn_2
 lda BHAVE
 beq bnext
bn_2: lda #$07FF
 tcs
 lda #$0000
 tcd
 pea $8080
 plb
 plb
 pea $86B2
 jml $808A40
; buttons for the coming frame
bpadn: ldx BSCN
 lda scpads,x
 clc
 adc BPIC
 tax
 lda $0000,x
 and #$00FF
 xba
 sta BPAD
 rts
; the script reads the buttons: ours, not the player's
bpad: stz $0E36
 stz $0E0C
 lda BPAD
 sta $0E50
 rtl
; the script loads something: the sounds that are there already need not be sent again (10 seconds)
bsame: cmp #$07D1
 bcc bm_1
 cmp #$07E2
 bcs bm_2
 cmp BRES
 beq bm_3
 sta BRES
bm_1: clc
bm_3: rtl
bm_2: clc
 rtl
; in the frame interrupt
btick: inc $0E46
 inc BTICK
 lda $4211
 rtl
; the interrupt's work on the frame is done: how long did it take?
birqe: sep #$20
 lda $213F
 lda $2137
 lda $213D
 xba
 lda $213D
 and #$01
 xba
 rep #$20
 sec
 sbc #193
 bcs be_1
 adc BLPF
be_1: clc
 adc BIRQ
 sta BIRQ
 bcc be_2
 inc BIRQ+2
be_2: rtl
; wait until the last frame is up
bflip: lda $0800
 beq bf_9
 jsr btime
 sta TA
 stx TB
bf_1: lda $0800
 bne bf_1
 ldx #$0004
 jsr badd
bf_9: rtl
; around the page copies and clears
bton: pha
 phx
 php
 rep #$30
 jsr btime
 sta TA
 stx TB
 plp
 plx
 pla
 rtl
btoff: pha
 phx
 php
 rep #$30
 ldx #$0000
 jsr badd
 plp
 plx
 pla
 rtl
; add the time since TA/TB to counter X
badd: phx
 lda BT1
 pha
 lda BL1
 pha
 lda BL0
 pha
 lda BT0
 pha
 jsr btime
 sta BT1
 stx BL1
 lda TA
 sta BT0
 lda TB
 sta BL0
 jsr bdiff
 sta P2
 pla
 sta BT0
 pla
 sta BL0
 pla
 sta BL1
 pla
 sta BT1
 plx
 lda P2
 clc
 adc BCOP,x
 sta BCOP,x
 bcc ba_1
 inc BCOP+2,x
ba_1: rts
; the finished frame as one number: 160 rows of 112 bytes
bhash: phb
 ldx $0E56
 lda $0E58
 sep #$20
 pha
 plb
 rep #$20
 ldy #160
 lda #$0000
bh_1:
HASHROW
 pha
 txa
 clc
 adc #$0080
 tax
 pla
 dey
 beq bh_2
 jmp bh_1
bh_2: plb
 ldx BCKN
 sta BHL,x
 inx
 inx
 stx BCKN
 rts
; MA * MB -> HI:LO
mul: stz HI
 stz LO
 ldx #16
mu_1: asl LO
 rol HI
 asl MB
 bcc mu_2
 lda LO
 clc
 adc MA
 sta LO
 bcc mu_2
 inc HI
mu_2: dex
 bne mu_1
 rts
; HI:LO * A (small)
mul2: sta MB
 lda LO
 sta MA
 lda HI
 sta P0
 lda MB
 pha
 jsr mul
 lda P0
 sta P1
 pla
 tax
 lda HI
m2_1: clc
 adc P1
 dex
 bne m2_1
 sta HI
 rts
; HI:LO / DV -> HI:LO, A = LO
div: lda DV
 beq dv_z
 lda #$0000
 ldx #32
dv_1: asl LO
 rol HI
 rol a
 bcs dv_2
 cmp DV
 bcc dv_3
dv_2: sbc DV
 inc LO
dv_3: dex
 bne dv_1
dv_z: lda LO
 rts
; the two words at X, times A, per frame
perpic: pha
 lda $0000,x
 sta LO
 lda $0002,x
 sta HI
 pla
 cmp #$0001
 beq pe_1
 jsr mul2
pe_1: lda #C_N
 sta DV
 jmp div
; ---- a scene is over: write what was found
bdone: lda $0FB8        ; did the chip stop on the way?
 bne bo_1
 lda BMODE
 cmp #$0001
 beq bo_1
 stz BHAVE
 lda BSTEP
 inc a
 sta BSTOP
bo_1: lda WT
 clc
 adc BTO
 sta BTO
 lda BTOT
 sta LO
 lda BTOT+2
 sta HI
 lda BLPF
 lsr a
 clc
 adc LO
 sta LO
 bcc bo_2
 inc HI
bo_2: lda BLPF
 sta DV
 jsr div
 sta BVB
 lda WI           ; turns of the waiting loop, and one more for each wait: 14 in a scanline, 15 through the fast banks
 clc
 adc WN
 sta LO
 lda WI+2
 adc WN+2
 sta HI
 lda BMODE
 lsr a
 clc
 adc #14
 sta DV
 jsr div
 sta BWL
 lda HI
 sta BWL+2
 lda BSCN
 lsr a
 inc a
 sta RB
 lda BMODE
 xba
 ora RB
 sta RB
 lda #C_N
 sta RB+2
 lda BVB
 sta RB+4
 lda BSLOW
 sta RB+6
 lda BMAX
 sta RB+8
 lda WC
 sta P2
 stz P2+2
 ldx #P2
 lda #$0001
 jsr perpic
 sta RB+10
 ldx #BWL
 lda #$0001
 jsr perpic
 sta RB+12
 lda WP
 sta P2
 stz P2+2
 ldx #P2
 lda #$0001
 jsr perpic
 sta RB+14
 lda #$5352
 ldx #RB
 ldy #$0010
 jsl xr_put
; more about it
 lda BMODE
 bne bo_3
 lda BFSN
 inc a
 and #$FFFE
 tay
 lda #$5346
 ldx #BFS
 jsl xr_put
bo_3: ldx #WN
 lda #$0001
 jsr perpic
 sta RB+2
 ldx #BIRQ
 lda #$0001
 jsr perpic
 sta RB+4
 ldx #BCOP
 lda #$0001
 jsr perpic
 sta RB+6
 ldx #BFLW
 lda #$0001
 jsr perpic
 sta RB+8
 lda BASK
 sta RB+10
 lda #$5741
 ldx #RB
 ldy #$000C
 jsl xr_put
; the picture check: the numbers found against those of the emulator
 lda BSCN
 lsr a
 xba
 lsr a
 lsr a
 clc
 adc #exptab
 tay
 ldx #$0000
 stz P0
 stz P1
 lda #$FFFF
 sta P2
bo_4: lda P0
 asl a
 adc $0000,y
 sta P0
 lda P1
 asl a
 adc BHL,x
 sta P1
 lda $0000,y
 cmp BHL,x
 beq bo_5
 lda P2
 bpl bo_5
 stx P2
bo_5: iny
 iny
 inx
 inx
 cpx #C_CK2
 bcc bo_4
 lda P0
 sta RB+2
 lda P1
 sta RB+4
 lda #$4B43
 ldx #RB+2
 ldy #$0004
 jsl xr_put
 lda P2
 bmi bo_6
 inc BBAD
 lsr a            ; which one was the first, then all that were found
 inc a
 sta BHL-2
 lda RB
 sta BHL-4
 lda #$5043
 ldx #BHL-4
 ldy #C_CK2+4
 jsl xr_put
bo_6: jsr brow
; the next scene starts clean
 ldx #$002E
bo_7: stz BFS,x
 dex
 dex
 bpl bo_7
 rts
; keep a line for the results screen
brow: lda BMODE
 ldy #C_FASTR
 cmp #$0002
 beq br_0
 ora BSCN
 asl a
 asl a
 asl a
 tay
br_0: lda #$0001
 sta ROWS,y
 lda #C_N
 ldx BVB
 phy
 jsr fps10
 ply
 sta ROWS+2,y
 lda BSLOW
 sta ROWS+4,y
 lda BTOT         ; both by 16, so they fit; per 1000
 sta P0
 lda BTOT+2
 ldx #$0004
br_1: lsr a
 ror P0
 dex
 bne br_1
 lda BWL
 sta MA
 lda BWL+2
 ldx #$0004
br_2: lsr a
 ror MA
 dex
 bne br_2
 lda #1000
 sta MB
 phy
 jsr mul
 lda P0
 sta DV
 jsr div
 ply
 sta ROWS+6,y
 lda BMODE
 cmp #$0002
 beq br_9
 asl a
 asl a
 tax
 lda BSUM,x
 clc
 adc #C_N
 sta BSUM,x
 lda BSUM+2,x
 clc
 adc BVB
 sta BSUM+2,x
 lda BMODE
 beq br_9
 lda BASK
 clc
 adc BASKS
 sta BASKS
br_9: rts
; A frames in X VBlanks -> fps x 10
fps10: sta MA
 stx DV
 lda BLPF
 cmp #262
 beq fp_1
 lda #500
 bra fp_2
fp_1: lda #601
fp_2: sta MB
 jsr mul
 lda DV
 lsr a
 clc
 adc LO
 sta LO
 bcc fp_3
 inc HI
fp_3: jmp div

; ================================================================ results
results: lda #$07FF
 tcs
 lda #$0000
 tcd
 lda #$0F00
 jsl xr_stage
 lda #$4F54
 ldx BTO
 jsl xr_word
 lda BSTOP
 beq re_0
 lda #$5453      ; the step and the frame in which the chip stopped
 ldx #BSTOP
 ldy #$0004
 jsl xr_put
re_0: jsl xr_close
 lda #$0000
 rol a
 sta BNOSAV
 pea $8080
 plb
 plb
 jsl t_quiet
 phk
 plb
 lda BTICK
 clc
 adc #$0014
re_1: cmp BTICK
 bne re_1
 sei
 sep #$20
 stz $4200
 lda #$8F
 sta $2100
 stz $420C
 ldx #$0033
re_2: stz $2100,x
 dex
 bne re_2
 ldx #$0007
re_3: stz $210D,x      ; scroll registers take two writes
 stz $210D,x
 dex
 bpl re_3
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
re_4: lda pal,x
 sta $2122
 inx
 cpx #$0020
 bne re_4
 rep #$20
 lda #$1000
 sta $2116
 ldx #$0000
re_5: ldy #$0008
re_6: lda font,x
 and #$00FF
 sta $2118
 inx
 dey
 bne re_6
 cpx #$0200
 bne re_5
 ldx #$067E
re_7: stz TM,x
 dex
 dex
 bpl re_7
 jsr screen
 lda #$0400
 sta $2116
 ldx #$0000
re_8: lda TM,x
 sta $2118
 inx
 inx
 cpx #$0680
 bne re_8
 ldy #$00C0
re_9: stz $2118
 dey
 bne re_9
 sep #$20
 lda #$01
 sta $4200
re_a: lda $4212
 bpl re_a
 lda #$0F
 sta $2100
 rep #$20
re_b: lda $4212        ; wait for a new press of START
 and #$0080
 beq re_b
re_c: lda $4212
 and #$0001
 bne re_c
 lda $4218
 pha
re_d: lda $4212
 and #$0080
 bne re_d
 pla
 and #$1000
 beq re_b
 sep #$20
 lda #$8F
 sta $2100
 rep #$20
 pea $8080
 plb
 plb
 lda #$0000
 tcd
 jml $80868C
screen: ldx #t_1
 ldy #$0042
 jsr pstr
 ldx #t_2
 ldy #$0082
 jsr pstr
 ldx #t_ntsc
 lda BLPF
 cmp #262
 beq sc_1
 ldx #t_pal
sc_1: ldy #$00C2
 jsr pstr
 ldx #t_nochip
 lda BIDL
 beq sc_2
 ldx #t_chip30
 lda $0FB2
 and #$0040
 beq sc_2
 ldx #t_chip60
sc_2: ldy #$00D0
 jsr pstr
 ldx #t_head
 ldy #$0142
 jsr pstr
; one line per scene
 stz P2
sc_3: lda P2
 xba
 lsr a
 lsr a
 clc
 adc #$0182
 tay
 pha
 lda P2
 asl a
 tax
 lda t_names,x
 tax
 jsr pstr
 lda P2           ; its steps are 2 * scene and 2 * scene + 1
 asl a
 asl a
 asl a
 asl a
 tax
 pla
 pha
 clc
 adc #$000C
 tay
 lda ROWS,x
 phx
 pha
 lda ROWS+2,x
 plx
 jsr pdec
 plx
 lda $01,s
 clc
 adc #$0018
 tay
 phx
 lda ROWS+8,x
 pha
 lda ROWS+10,x
 plx
 jsr pdec
 plx
 lda $01,s
 clc
 adc #$0024
 tay
 phx
 lda ROWS,x
 pha
 lda ROWS+4,x
 plx
 jsr pdec
 plx
 lda $01,s
 clc
 adc #$0030
 tay
 lda ROWS,x
 pha
 lda ROWS+6,x
 plx
 jsr pdec
 pla
 inc P2
 lda P2
 cmp #C_SCENES
 bne sc_3
; all of them
 ldx #t_all
 ldy #C_ROWA+2
 jsr pstr
 lda BSUM
 ldx BSUM+2
 beq sc_4
 jsr fps10
 ldx #$0001
sc_4: ldy #C_ROWA+14
 jsr pdec
 lda BSUM+4
 ldx BSUM+6
 jsr fps10
 ldx #$0001
 ldy #C_ROWA+26
 jsr pdec
 ldx #t_ask
 ldy #C_ROWA+66
 jsr pstr
 lda BSUM+4
 ldx BASKS
 jsr fps10
 ldx #$0001
 ldy #C_ROWA+94
 jsr pdec
 ldx #t_fast
 ldy #C_ROWA+130
 jsr pstr
 ldx #C_FASTR
 ldy ROWS,x
 lda ROWS+2,x
 tyx
 ldy #C_ROWA+158
 jsr pdec
; checks
 ldx #t_pics
 ldy #C_ROWA+258
 jsr pstr
 ldx #t_same
 lda BBAD
 beq sc_5
 lda #$0800
 sta ATTR
 ldx #t_diff
 bra sc_6
sc_5: lda #$0400
 sta ATTR
sc_6: ldy #C_ROWA+278
 jsr pstr
 stz ATTR
 ldx #t_ident
 ldy #C_ROWA+322
 jsr pstr
 ldx #t_dash
 lda BIDL
 beq sc_8
 lda #$0400
 sta ATTR
 ldx #t_ok
 lda BIDW
 ora BSTOP
 beq sc_8
 lda #$0800
 sta ATTR
 ldx #t_stop
 lda BSTOP
 bne sc_8
 ldx #t_wrong
sc_8: ldy #C_ROWA+342
 jsr pstr
 stz ATTR
 lda BNOSAV
 bne sc_9
 lda #$0400
 sta ATTR
 ldx #t_saved
 ldy #C_ROWA+450
 jsr pstr
 ldx #t_reset
 ldy #C_ROWA+514
 jsr pstr
 bra sc_a
sc_9: lda #$0800
 sta ATTR
 ldx #t_nosave
 ldy #C_ROWA+450
 jsr pstr
sc_a: stz ATTR
 ldx #t_again
 ldy #C_ROWA+642
; text X at place Y (row * 64 + column * 2)
pstr: lda $0000,x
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
ps_x: rts
; A as 123.4 in six places at Y; X = 0: a dash
pdec: cpx #$0000
 bne pq1
 tya
 clc
 adc #$0008
 tay
 ldx #t_dash
 jmp pstr
pq1: sta LO
 stz HI
 lda #10
 sta DV
 jsr pdig         ; the last digit, right to left
 sta TM+10,y
 lda #$000E
 sta TM+8,y
 jsr pdig
 sta TM+6,y
 lda LO
 beq pq2
 jsr pdig
 sta TM+4,y
 lda LO
 beq pq2
 jsr pdig
 sta TM+2,y
pq2: rts
pdig: phy
 lda LO
 pha
 jsr div
 asl a
 sta P0
 asl a
 asl a
 clc
 adc P0
 sta P0
 pla
 sec
 sbc P0
 clc
 adc #$0010
 ply
 rts
