; Doom DSP-X sound player for the SPC700. Song and effects are prepared on the PC (convert/sound.py); this only plays them.
; From the game: port 1 = effect number (0-63), $FE music from the start, $FF music off, $FD music on again; ports 2 and 3 = left and right
; volume; then port 0 = any new value. The player answers with the same value in port 0.
.MEMORYMAP
DEFAULTSLOT 0
SLOT 0 $0500 $0400
.ENDME
.ROMBANKSIZE $0400
.ROMBANKS 1

.DEFINE ptr $00
.DEFINE back $02
.DEFINE rep $04
.DEFINE wait $05
.DEFINE kon $06
.DEFINE kof $07
.DEFINE last $08
.DEFINE play $09
.DEFINE v $0A
.DEFINE t $0B
.DEFINE cnt $0C
.DEFINE sfxv $0D
.DEFINE reg $0E
.DEFINE n $0F

.DEFINE ADSR1 $0300
.DEFINE ADSR2 $0340
.DEFINE SFXS $0380
.DEFINE SFXPL $03C0
.DEFINE SFXPH $0400
.DEFINE SONG $04F0
.DEFINE TIMER $04F2
.DEFINE NI $0900
.DEFINE NPL $0A00
.DEFINE NPH $0B00
.DEFINE NVL $0C00
.DEFINE NVR $0D00
.DEFINE BPL $0E00
.DEFINE BPH $0F00

.BANK 0 SLOT 0
.ORG 0
.SECTION "code" FORCE
start:
  clrp
  mov x,#$EF
  mov sp,x
  mov a,#$00
  mov x,#$00
clr:
  mov (x)+,a
  cmp x,#$EF
  bne clr
  mov x,#$00
ini:
  mov a,!inits+x
  bmi inid
  mov $F2,a
  inc x
  mov a,!inits+x
  mov $F3,a
  inc x
  bra ini
inid:
  mov a,!TIMER
  mov $FA,a
  mov $F1,#$01
  mov sfxv,#$07
  mov a,$F4                ; whatever is in the port now is old
  mov last,a
  mov $F4,#$C3             ; "player runs"
main:
  mov a,$F4
  cmp a,$F4
  bne main
  cmp a,last
  bne command
clock:
  mov a,$FD
  beq main
  mov cnt,a
  mov a,play
  beq main
tick:
  dbnz wait,ticked
  call !seq
ticked:
  dbnz cnt,tick
  bra main

command:
  mov last,a
  mov a,$F5
  cmp a,#$FD
  bcs music
  call !effect
  bra cdone
music:
  beq resume
  cmp a,#$FE
  beq begin
  mov play,#$00            ; off
  mov $F2,#$5C
  mov $F3,#$3F
  bra cdone
begin:
  call !restart
  mov wait,#$01
  mov rep,#$00
resume:
  mov play,#$01
cdone:
  mov a,last
  mov $F4,a
  bra clock

restart:
  mov a,!SONG
  mov ptr,a
  mov a,!SONG+1
  mov ptr+1,a
  ret

; the next byte of the song -> a
getb:
  mov y,#$00
  mov a,[ptr]+y
  incw ptr
  mov y,rep
  beq gb_x
  dec rep
  bne gb_x
  push a                   ; the repeated part ends: go on after it
  mov a,back
  mov ptr,a
  mov a,back+1
  mov ptr+1,a
  pop a
gb_x:
  ret

seq:
  call !getb
  cmp a,#$80
  bcs event
  mov wait,a
  mov $F2,#$5C             ; stop first, then start
  mov a,kof
  mov $F3,a
  mov a,kon
  beq sq_x
  mov $F2,#$4C
  mov $F3,a
  call !settle
sq_x:
  mov kon,#$00
  mov kof,#$00
  ret
event:
  cmp a,#$FF
  bne ev_1
  call !restart
  bra seq
ev_1:
  cmp a,#$F0
  bne ev_2
  call !getb
  push a
  call !getb
  push a
  call !getb
  mov rep,a
  mov a,ptr
  mov back,a
  mov a,ptr+1
  mov back+1,a
  pop a
  mov ptr+1,a
  pop a
  mov ptr,a
  bra seq
ev_2:
  mov t,a
  and a,#$07
  mov v,a
  xcn a
  mov reg,a
  mov a,t
  cmp a,#$C0
  bcs ev_off
  cmp a,#$90
  bcs ev_bend
  call !getb
  mov y,a
  mov a,!NI+y
  mov x,a
  mov a,reg
  or a,#$04
  mov $F2,a
  mov $F3,x                ; which sample
  inc $F2
  mov a,!ADSR1+x
  mov $F3,a
  inc $F2
  mov a,!ADSR2+x
  mov $F3,a
  mov a,reg
  mov $F2,a
  mov a,!NVL+y
  mov $F3,a
  inc $F2
  mov a,!NVR+y
  mov $F3,a
  inc $F2
  mov a,!NPL+y
  mov $F3,a
  inc $F2
  mov a,!NPH+y
  mov $F3,a
  mov x,v
  mov a,!bits+x
  or a,kon
  mov kon,a
  mov a,!bits+x
  eor a,#$FF
  and a,kof
  mov kof,a
  jmp !seq
ev_bend:
  call !getb
  mov y,a
  mov a,reg
  or a,#$02
  mov $F2,a
  mov a,!BPL+y
  mov $F3,a
  inc $F2
  mov a,!BPH+y
  mov $F3,a
  jmp !seq
ev_off:
  mov x,v
  mov a,!bits+x
  or a,kof
  mov kof,a
  jmp !seq

; the chip looks at "start" only every second sample: leave it standing a moment
settle:
  mov y,#$18
st_l:
  dbnz y,st_l
  ret

effect:
  mov n,a
  mov a,sfxv               ; the voice not used last, unless it is still busy and the other is free
  eor a,#$01
  mov v,a
  call !busy
  beq ef_go
  mov a,sfxv
  mov v,a
  call !busy
  beq ef_go
  mov a,sfxv
  eor a,#$01
  mov v,a
ef_go:
  mov a,v
  mov sfxv,a
  xcn a
  mov reg,a
  mov $F2,a
  mov a,$F6
  mov $F3,a
  inc $F2
  mov a,$F7
  mov $F3,a
  mov x,n
  inc $F2
  mov a,!SFXPL+x
  mov $F3,a
  inc $F2
  mov a,!SFXPH+x
  mov $F3,a
  inc $F2
  mov a,!SFXS+x
  mov $F3,a
  inc $F2
  mov $F3,#$8F
  inc $F2
  mov $F3,#$E0
  mov x,v
  mov $F2,#$5C             ; a stop from the song must not hold the voice down
  mov $F3,#$00
  mov $F2,#$4C
  mov a,!bits+x
  mov $F3,a
  jmp !settle
busy:
  mov a,v
  xcn a
  or a,#$08
  mov $F2,a
  mov a,$F3
  ret

bits:
  .db $01,$02,$04,$08,$10,$20,$40,$80
; voices off, no echo, no noise, sample list at $0200, volume up
inits:
  .db $6C,$20, $4C,$00, $5C,$00, $2D,$00, $3D,$00, $4D,$00, $0D,$00, $2C,$00, $3C,$00, $5D,$02, $0C,$7F, $1C,$7F, $FF
.ENDS
