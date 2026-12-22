; An example of a command of your own: fly towards a target at a given speed.
;
; In: dx, dy (target minus shooter, plain signed numbers) and a speed in any
; fraction you like, 0 to 0x7FFF. Out: the x and y speed in the same fraction.
; A dx and dy of 0 fly to the right.
;
; atanf, sinf and q115 are library routines. The kit sees that this code calls
; them and brings them along, tables included.

.equ DX_DY   0x50           ; atanf reads its arrow here
.equ SPEED   0x52
.equ ANGLE   0x53
.equ SINE    0x54

.command AIM cmd_aim in=3 out=2 scratch=50-54 : x and y speed to fly towards dx, dy

cmd_aim:
    ld DX_DY, dp
    call read_dp            ; dx, and DP moves on
    call read_dp            ; dy
    call read_dp            ; speed
    call atanf
    ld ANGLE, dp
    mov a, ram
    call sinf
    ld SINE, dp
    mov a, ram
    ld ANGLE, dp
    mov ram, a
    ld 0x4000, tr           ; a quarter turn on: the cosine
    add tr, a
    call sinf
    mov a, k                ; K and L multiply on their own
    ld SPEED, dp
    mov ram, l
    ld 0x0000, trb          ; q115 wants TRB at 0
    call q115
    call write_word         ; x speed
    ld SINE, dp
    mov ram, k
    call q115
    jmp reply               ; y speed
