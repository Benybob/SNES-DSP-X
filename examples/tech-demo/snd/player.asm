; Tech demo sound player: seven voices of music, one voice that talks.
; From the SNES: port 1 = command, ports 2 and 3 = data, then port 0 = any new value; answered with the same value.
;   1 address for data   2 two bytes of data   3 talk   4 music from the start   5 music off
.MEMORYMAP
DEFAULTSLOT 0
SLOT 0 $0500 $0400
.ENDME
.ROMBANKSIZE $0400
.ROMBANKS 1
.DEFINE ptr $00
.DEFINE last $02
.DEFINE row $03
.DEFINE play $05
.DEFINE tick $06
.DEFINE duck $07
.DEFINE v $08
.DEFINE kon $09
.DEFINE kof $0A
.DEFINE reg $0B
.DEFINE cnt $0C
.DEFINE beat $0D
.DEFINE PL $0300
.DEFINE PH $0360
.DEFINE SMP $03C0
.DEFINE AD1 $03C8
.DEFINE AD2 $03D0
.DEFINE VOL $03D8
.DEFINE SONG $03F0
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
  mov a,#$00               ; empty the echo
  mov y,#$00
  mov ptr,a
  mov ptr+1,#$E0
ce:
  mov [ptr]+y,a
  inc y
  bne ce
  inc ptr+1
  bne ce
  mov $FA,#68              ; 8.5 ms
  mov $F1,#$01
  mov a,$F4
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
tk:
  call !onetick
  dbnz cnt,tk
  bra main

command:
  mov last,a
  mov a,$F5
  cmp a,#$02
  beq c_data
  cmp a,#$01
  beq c_adr
  cmp a,#$03
  beq c_talk
  cmp a,#$04
  beq c_music
  mov play,#$00
  mov $F2,#$5C
  mov $F3,#$7F
  bra c_done
c_adr:
  mov a,$F6
  mov ptr,a
  mov a,$F7
  mov ptr+1,a
  bra c_done
c_data:
  mov y,#$00
  mov a,$F6
  mov [ptr]+y,a
  inc y
  mov a,$F7
  mov [ptr]+y,a
  incw ptr
  incw ptr
c_done:
  mov a,last
  mov $F4,a
  bra clock
c_talk:
  mov $F2,#$5C
  mov $F3,#$00
  mov $F2,#$7C
  mov $F3,#$00
  mov $F2,#$4C
  mov $F3,#$80
  mov duck,#$01
  call !vols
  bra c_done
c_music:
  mov $F2,#$6C
  mov $F3,#$00             ; echo may write now
  mov a,!SONG
  mov row,a
  mov a,!SONG+1
  mov row+1,a
  mov tick,#$01
  mov play,#$01
  bra c_done

onetick:
  mov a,duck
  beq ot_1
  mov $F2,#$7C             ; still talking?
  mov a,$F3
  bpl ot_1
  mov duck,#$00
  call !vols
ot_1:
  mov a,play
  beq ot_x
  dec tick
  beq ot_row
ot_x:
  ret
ot_row:
  mov tick,#$10
  inc beat
  mov a,beat
  mov $F5,a                ; the SNES may dance to this
  mov kon,#$00
  mov kof,#$00
  mov v,#$00
rw_l:
  mov y,#$00
  mov a,[row]+y
  incw row
  cmp a,#$FF               ; the end: again
  bne rw_1
  mov a,!SONG
  mov row,a
  mov a,!SONG+1
  mov row+1,a
  bra rw_l
rw_1:
  mov y,a
  beq rw_n
  mov x,v
  cmp a,#$01
  bne rw_on
  mov a,!bits+x
  or a,kof
  mov kof,a
  bra rw_n
rw_on:
  mov a,!bits+x
  or a,kon
  mov kon,a
  mov a,x
  xcn a
  or a,#$02
  mov $F2,a
  mov a,!PL+y
  mov $F3,a
  inc $F2
  mov a,!PH+y
  mov $F3,a
  cmp x,#$05               ; drums: the note is the sample
  bcc rw_n
  inc $F2
  mov a,!DRUM+y
  mov $F3,a
rw_n:
  inc v
  cmp v,#$07
  bne rw_l
  mov a,kof
  or a,kon
  mov $F2,#$5C
  mov $F3,a
  mov y,#$30
w1:
  dbnz y,w1
  mov $F3,#$00
  mov $F2,#$4C
  mov a,kon
  mov $F3,a
  ret
; music quieter while the voice talks
vols:
  mov x,#$06
vl_l:
  mov a,duck
  beq vl_1
  mov a,!VOL+x
  lsr a
  lsr a
  bra vl_2
vl_1:
  mov a,!VOL+x
vl_2:
  mov y,a
  mov a,x
  xcn a
  mov $F2,a
  mov $F3,y
  inc $F2
  mov $F3,y
  dec x
  bpl vl_l
  ret
bits:
  .db $01,$02,$04,$08,$10,$20,$40,$80
DRUM:
  .db 0,0,4,5,6,7
inits:
  .db $6C,$20, $4C,$00, $5C,$FF, $2D,$00, $3D,$00, $0D,$28, $2C,$20, $3C,$20, $5D,$02, $6D,$E0, $7D,$04, $0C,$70, $1C,$70, $4D,$0E
  .db $0F,$7F, $1F,$00, $2F,$00, $3F,$00, $4F,$00, $5F,$00, $6F,$00, $7F,$00
  .db $04,$00, $05,$8F, $06,$F2, $14,$01, $15,$8E, $16,$EE, $24,$02, $25,$8F, $26,$F4, $34,$03, $35,$A7, $36,$E8, $44,$03, $45,$A7, $46,$E8
  .db $55,$8F, $56,$E0, $65,$8F, $66,$E0, $70,$7F, $71,$7F, $72,$00, $73,$04, $74,$08, $75,$8F, $76,$E0, $FF
.ENDS
