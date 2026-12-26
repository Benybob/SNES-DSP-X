; Film sound: one voice plays a ring of 16 chunks of 16 BRR blocks. Every chunk ends with "end + loop"; the loop
; address in the directory is moved to the chunk after it while it plays.
; SNES -> port 0: bit 7 = play, low 7 bits = a new number each time; ports 1-3 = three bytes. The number comes back when they are stored,
; so a full ring simply answers later. Port 0 = 0 stops and starts over. Port 1 tells the SNES how many chunks have played.
.MEMORYMAP
DEFAULTSLOT 0
SLOT 0 $0300 $0400
.ENDME
.ROMBANKSIZE $0400
.ROMBANKS 1
.DEFINE p $00
.DEFINE last $02
.DEFINE wc $03
.DEFINE pc $04
.DEFINE fill $05
.DEFINE left $06
.DEFINE play $07
.DEFINE wait $08
.DEFINE n $09
.DEFINE done $0A
.DEFINE DIR $0200
.BANK 0 SLOT 0
.ORG 0
.SECTION "code" FORCE
start:
  clrp
  mov x,#$EF
  mov sp,x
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
  mov $FA,#8               ; 1 ms
again:
  mov $F1,#$01
  mov $F2,#$5C
  mov $F3,#$FF
  mov a,#$00
  mov last,a
  mov wc,a
  mov pc,a
  mov fill,a
  mov play,a
  mov wait,a
  mov done,a
  mov $F5,a
  mov p,a
  mov p+1,#$10
  mov left,#48
  mov !DIR,a
  mov a,#$10
  mov !DIR+1,a
  mov a,#1
  call !loopto
  mov $F4,#$00
loop:
  mov a,play
  beq host
  mov $F2,#$7C
  mov a,$F3
  and a,#$01
  beq nochunk
  mov $F3,a
  mov a,$FD                ; a chunk has just reached its last block
  mov wait,#4
  inc done
  mov $F5,done
  dec fill
  mov a,pc
  inc a
  and a,#15
  mov pc,a
  bra host
nochunk:
  mov a,wait
  beq host
  mov a,$FD
  beq host
  dec wait
  bne host
  mov a,pc                 ; now it plays the new chunk: point past that one
  inc a
  call !loopto
host:
  mov a,$F4
  cmp a,$F4
  bne host
  cmp a,last
  beq loop
  mov n,a
  cmp a,#$00
  bne ag1
  jmp !again
ag1:
  mov a,n
  bpl store
  mov a,play
  bne store
  mov play,#1
  mov $F2,#$5C
  mov $F3,#$00
  mov $F2,#$4C
  mov $F3,#$01
store:
  mov a,n
  eor a,last
  and a,#$7F
  bne new
  mov last,n
  mov $F4,n
  jmp !loop
new:
  mov a,fill
  cmp a,#15
  beq loop
  mov y,#$00
  mov a,$F5
  mov [p]+y,a
  inc y
  mov a,$F6
  mov [p]+y,a
  inc y
  mov a,$F7
  mov [p]+y,a
  mov a,n
  mov last,a
  mov $F4,a
  mov a,p
  clrc
  adc a,#3
  mov p,a
  adc p+1,#0
  dbnz left,lp1
  bra lp2
lp1:
  jmp !loop
lp2:
  mov left,#48
  dec p+1                  ; the chunk's last block: end + loop
  mov y,#247
  mov a,[p]+y
  or a,#3
  mov [p]+y,a
  inc p+1
  inc fill
  inc wc
  mov a,wc
  and a,#15
  mov wc,a
  beq lp0
  jmp !loop
lp0:
  mov p,#$00
  mov p+1,#$10
  jmp !loop
loopto:                    ; A = chunk
  and a,#15
  mov y,#144
  mul ya
  mov !DIR+2,a
  mov a,y
  clrc
  adc a,#$10
  mov !DIR+3,a
  ret
inits:
  .db $6C,$20,$5C,$FF,$5D,$02,$0C,$7F,$1C,$7F,$2C,0,$3C,0,$4D,0,$2D,0,$3D,0
  .db $00,$7F,$01,$7F,$02,$83,$03,$05,$04,0,$05,0,$07,$7F,$7C,0,$FF
.ENDS
