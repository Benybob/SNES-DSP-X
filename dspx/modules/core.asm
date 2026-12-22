; Every program contains this: the port, IDENT, and the answer to an unknown
; command. The kit writes the main loop and the command table in front of it.

.command IDENT cmd_ident in=0 out=2 : is my program loaded? answers the kit's signature and this program's ID

cmd_ident:
    ld IDENT_A, a
    call write_word
    ld IDENT_B, a
    jmp reply

.command CAPS cmd_caps in=0 out=1 : the highest command number, as DSP-5 answers it

cmd_caps:
    ld CAPS_WORD, a
    jmp reply

read_word:
    mov drq, none
    jrqm .+0
    mov dr, a | ret

write_word:
    mov a, drq
    jrqm .+0
    ret

; Read a word into RAM and step DP inside its row of 16.
read_dp:
    mov drq, none
    jrqm .+0
    mov dr, ram | dpinc | ret
