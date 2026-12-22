; The matrix and camera that PROJECT and MODE7 read.

.state pose 10-1E init_state
.command SET_MATRIX cmd_matrix in=9 out=1 state=pose : nine matrix words
.command SET_CAMERA cmd_camera in=6 out=1 state=pose : x, y, z, angle, scale, pitch
.command RESET cmd_reset in=0 out=1 state=pose : back to the identity matrix and a camera at 0

init_state:
    ld 0x0010, dp
    ld 0x0100, a
    ld 0x0000, b
    mov a, ram | dpinc      ; identity matrix
    .rept 3
    mov b, ram | dpinc
    .endr
    mov a, ram | dpinc
    .rept 3
    mov b, ram | dpinc
    .endr
    mov a, ram | dpinc
    .rept 4
    mov b, ram | dpinc      ; camera x, y, z, angle
    .endr
    mov a, ram | dpinc      ; scale 1.0
    mov b, ram | ret        ; pitch

cmd_reset:
    call init_state
    ld 0x000B, a
    jmp reply

cmd_matrix:
    ld 0x0010, dp
    .rept 9
    call read_dp
    .endr
    ld 0x0001, a
    jmp reply

cmd_camera:
    ld 0x0019, dp
    .rept 6
    call read_dp
    .endr
    ld 0x0002, a
    jmp reply
