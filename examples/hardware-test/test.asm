; Commands that measure the chip and its port instead of helping a game.

.command BURN cmd_burn in=1 out=1 : keep busy for a known number of steps: 99,999 for each count

cmd_burn:
    call read_word
    mov a, b
bu_o:
    ld 49998, a
bu_i:
    dec a
    jnza bu_i
    dec b
    jnzb bu_o
    ld 0x600D, a
    jmp reply

.command SINK cmd_sink in=* out=1 : take that many words as fast as possible, answer their sum

cmd_sink:
    call read_word
    mov a, b
    ld 0, a
sk_loop:
    mov drq, none | dec b
    jrqm .+0
    add dr, a
    jnzb sk_loop
    jmp reply

.command SOURCE cmd_source in=1 out=* : send that many words as fast as possible: n, n - 1, ... 1

cmd_source:
    call read_word
    mov a, b
so_loop:
    mov b, drq | dec b
    jrqm .+0
    jnzb so_loop
    jmp main

.command MEMTEST cmd_memtest in=1 out=2 scratch=00-FF : fill all RAM with a pattern from this seed; sum of the RAM, sum of the table

cmd_memtest:
    call read_word
    ld 0x6D2B, tr
    ld 256, b
mt_fill:
    mov b, dp
    mov a, ram
    add tr, a
    dec b
    jnzb mt_fill
    ld 0, a
    ld 256, b
mt_sum:
    mov b, dp
    add ram, a
    dec b
    jnzb mt_sum
    call write_word
    ld 0, a
    ld 1023, rp
    ld 1024, b
mt_table:
    add rom, a | rpdec
    dec b
    jnzb mt_table
    jmp reply
