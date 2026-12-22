"""Minimal 65816 disassembler for a headerless HiROM image.
usage: dis.py rom ADDR(hex 24-bit) count [m] [x]   m/x: 1 = 8-bit (default 1 1)
"""
import sys

M = """brk:s ora:dxi cop:s ora:sr tsb:d ora:d asl:d ora:dil php: ora:# asl:A phd: tsb:a ora:a asl:a ora:al
bpl:r ora:diy ora:di ora:sriy trb:d ora:dx asl:dx ora:dily clc: ora:ay inc:A tcs: trb:a ora:ax asl:ax ora:alx
jsr:a and:dxi jsl:al and:sr bit:d and:d rol:d and:dil plp: and:# rol:A pld: bit:a and:a rol:a and:al
bmi:r and:diy and:di and:sriy bit:dx and:dx rol:dx and:dily sec: and:ay dec:A tsc: bit:ax and:ax rol:ax and:alx
rti: eor:dxi wdm:s eor:sr mvp:mv eor:d lsr:d eor:dil pha: eor:# lsr:A phk: jmp:a eor:a lsr:a eor:al
bvc:r eor:diy eor:di eor:sriy mvn:mv eor:dx lsr:dx eor:dily cli: eor:ay phy: tcd: jml:al eor:ax lsr:ax eor:alx
rts: adc:dxi per:rl adc:sr stz:d adc:d ror:d adc:dil pla: adc:# ror:A rtl: jmp:ai adc:a ror:a adc:al
bvs:r adc:diy adc:di adc:sriy stz:dx adc:dx ror:dx adc:dily sei: adc:ay ply: tdc: jmp:axi adc:ax ror:ax adc:alx
bra:r sta:dxi brl:rl sta:sr sty:d sta:d stx:d sta:dil dey: bit:# txa: phb: sty:a sta:a stx:a sta:al
bcc:r sta:diy sta:di sta:sriy sty:dx sta:dx stx:dy sta:dily tya: sta:ay txs: txy: stz:a sta:ax stz:ax sta:alx
ldy:#x lda:dxi ldx:#x lda:sr ldy:d lda:d ldx:d lda:dil tay: lda:# tax: plb: ldy:a lda:a ldx:a lda:al
bcs:r lda:diy lda:di lda:sriy ldy:dx lda:dx ldx:dy lda:dily clv: lda:ay tsx: tyx: ldy:ax lda:ax ldx:ay lda:alx
cpy:#x cmp:dxi rep:#8 cmp:sr cpy:d cmp:d dec:d cmp:dil iny: cmp:# dex: wai: cpy:a cmp:a dec:a cmp:al
bne:r cmp:diy cmp:di cmp:sriy pei:d cmp:dx dec:dx cmp:dily cld: cmp:ay phx: stp: jml:ail cmp:ax dec:ax cmp:alx
cpx:#x sbc:dxi sep:#8 sbc:sr cpx:d sbc:d inc:d sbc:dil inx: sbc:# nop: xba: cpx:a sbc:a inc:a sbc:al
beq:r sbc:diy sbc:di sbc:sriy pea:a sbc:dx inc:dx sbc:dily sed: sbc:ay plx: xce: jsr:axi sbc:ax inc:ax sbc:alx"""
OPS = [t.split(":") for t in M.split()]
assert len(OPS) == 256

SIZE = {"": 1, "A": 1, "s": 2, "?": 2, "#8": 2, "d": 2, "dx": 2, "dy": 2, "di": 2, "dxi": 2, "diy": 2,
        "dil": 2, "dily": 2, "sr": 2, "sriy": 2, "r": 2, "a": 3, "ax": 3, "ay": 3, "ai": 3, "axi": 3,
        "ail": 3, "#": 2, "#x": 2, "rl": 3, "mv": 3, "al": 4, "alx": 4}


class Rom:
    def __init__(self, data):
        self.d = data

    def off(self, bank, addr):
        """HiROM file offset, or None for non-ROM."""
        b = bank & 0x7F
        if b in (0x7E, 0x7F) and bank < 0x80:
            return None
        if b >= 0x40:
            return ((b & 0x3F) << 16 | addr) % len(self.d)
        if addr >= 0x8000:
            return ((b & 0x3F) << 16 | addr) % len(self.d)
        return None

    def rd(self, a):
        o = self.off(a >> 16, a & 0xFFFF)
        return None if o is None else self.d[o]


def insn(rom, pc, m, x):
    op = rom.rd(pc)
    mn, mode = OPS[op]
    n = SIZE[mode]
    if mode == "#":
        n = 2 if m else 3
    if mode == "#x":
        n = 2 if x else 3
    b = [rom.rd((pc & 0xFF0000) | ((pc + i) & 0xFFFF)) for i in range(n)]
    v = 0
    for i in range(n - 1, 0, -1):
        v = v << 8 | b[i]
    bank = pc & 0xFF0000
    if mode == "r":
        t = (pc + 2 + (v - 256 if v > 127 else v)) & 0xFFFF
        s = f"${t:04X}"
        tgt = bank | t
    elif mode == "rl":
        t = (pc + 3 + (v - 65536 if v > 32767 else v)) & 0xFFFF
        s = f"${t:04X}"
        tgt = bank | t
    else:
        tgt = None
        w = (n - 1) * 2
        fmt = {"": "", "A": "a", "#": f"#${v:0{w}X}", "#x": f"#${v:0{w}X}", "#8": f"#${v:02X}", "s": f"#${v:02X}",
               "?": f"#${v:02X}", "d": f"${v:02X}", "dx": f"${v:02X},x", "dy": f"${v:02X},y", "di": f"(${v:02X})",
               "dxi": f"(${v:02X},x)", "diy": f"(${v:02X}),y", "dil": f"[${v:02X}]", "dily": f"[${v:02X}],y",
               "sr": f"${v:02X},s", "sriy": f"(${v:02X},s),y", "a": f"${v:04X}", "ax": f"${v:04X},x",
               "ay": f"${v:04X},y", "ai": f"(${v:04X})", "axi": f"(${v:04X},x)", "ail": f"[${v:04X}]",
               "mv": (f"${b[1]:02X},${b[2]:02X}" if len(b)>2 else ""), "al": f"${v:06X}", "alx": f"${v:06X},x"}
        s = fmt[mode]
        if mn in ("jsr", "jmp") and mode == "a":
            tgt = bank | v
        if mn in ("jsl", "jml") and mode == "al":
            tgt = v
    nm, nx = m, x
    if mn == "rep":
        if v & 0x20: nm = 0
        if v & 0x10: nx = 0
    if mn == "sep":
        if v & 0x20: nm = 1
        if v & 0x10: nx = 1
    return dict(pc=pc, n=n, mn=mn, mode=mode, v=v, txt=f"{mn} {s}".strip(), tgt=tgt, bytes=b, m=nm, x=nx)


def lin(rom, pc, count, m=1, x=1, out=print):
    for _ in range(count):
        i = insn(rom, pc, m, x)
        out(f"{pc >> 16:02X}:{pc & 0xFFFF:04X}  {' '.join(f'{c:02X}' for c in i['bytes']):<12} {i['txt']}"
            + (f"   ; m{m}x{x}" if i['mn'] in ('rep', 'sep', 'plp') else ""))
        m, x = i["m"], i["x"]
        pc = (pc & 0xFF0000) | ((pc + i["n"]) & 0xFFFF)
        if i["mn"] in ("rts", "rtl", "rti", "jml", "brl", "bra", "stp") or (i["mn"] == "jmp"):
            out("        ----")


if __name__ == "__main__":
    rom = Rom(open(sys.argv[1], "rb").read())
    a = int(sys.argv[2], 16)
    c = int(sys.argv[3])
    m = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    x = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    lin(rom, a, c, m, x)
