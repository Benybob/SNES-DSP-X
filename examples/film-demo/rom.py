"""Frames + sound program + chip program + player -> ROM."""
import chip, fmt
from kit import dspx, font, H, patchasm as sasm
def build(frames, info, head='DSP-X FILM', credit='', title='FILM', smooth=False):
    """-> ROM for the cartridge, chip program. Mesen wants one file: the ROM with the chip program behind it."""
    p = chip.build(title)
    spc = (H/'sound'/'player.bin').read_bytes() + b'\0'*2
    while (len(spc) + 2) & 255 in (0, 1, 0xCC): spc += b'\0'
    # ---- banks
    # bank 0: index, then the program. Up to 4 MB it is HiROM; above that ExHiROM: ROM banks $40-$7D sit at $40-$7D, and the
    # console starts from bank $40, so the program is there a second time.
    rom = bytearray(b'\xff'*0x800000); bank = 1; at = 0; idx = []
    for f in frames:
        if at + len(f) > (0x8000 if bank == 0x40 else 0x10000): bank += 1; at = 0
        assert bank < 0x7E, 'the film is too long'
        rom[(bank << 16)+at:(bank << 16)+at+len(f)] = f; idx.append((bank if bank >= 0x40 else 0xC0+bank) << 16 | at); at += len(f)
    big = bank >= 0x40; size = next(s for s in (0x100000, 0x200000, 0x400000, 0x500000, 0x600000, 0x800000) if bank < s >> 16); del rom[size:]
    assert len(frames)*4 <= 0x8000, 'more frames than the index holds'
    rom[0:len(idx)*3] = b''.join(i.to_bytes(3, 'little') for i in idx); KI = len(idx)*3; rom[KI:KI+len(idx)] = bytes(int(x[4]) for x in info)
    # ---- copy routines: a row of 8 pixels that starts S pixels into its strip
    t = []
    for s in range(8):
        t.append(f'v{s}:')
        for r in range(8):
            n = 8-s; q = 768-n                               # first n pixels from here, the rest from the next strip
            if s % 2 == 0: w = [(j, s+j if j < n else q+j) for j in range(0, 8, 2)]
            elif s == 1: w = [(6, q+6)] + [(j, s+j) for j in (0, 2, 4, 5)]
            elif s == 7: w = [(0, 7)] + [(j, q+j) for j in (1, 3, 5, 6)]
            elif s == 3: w = [(j, s+j) for j in (0, 2, 3)] + [(j, q+j) for j in (5, 6)]
            else: w = [(j, s+j) for j in (0, 1)] + [(j, q+j) for j in (3, 5, 6)]
            for d, o in w: t += [f'        lda.w {o+r*8},x', f'        sta.w {d+r*8},y']
        t.append('        rts')
    vec = ['vectors: dw 0,0']
    for dy in range(-7, 8):
        for dx in range(-7, 8): vec.append(f'        dw {(dy*8 + (dx >> 3)*768) & 0xFFFF},v{dx & 7}')
    fnt = []; EX = {'.': [0, 0, 0, 0, 0, 0, 0x60, 0x60], '-': [0, 0, 0, 0x78, 0, 0, 0, 0]}
    for ch in range(32, 128):
        g = font.CHR[(ch-32)*16:(ch-32)*16+16:2] if hasattr(font, 'CHR') else font._ART.get(chr(ch), bytes(8))
        if chr(ch) in EX: g = EX[chr(ch)]
        g = g if len(g) == 8 else bytes(8); fnt.append('        db ' + ','.join('15' if g[y] >> 7-x & 1 else '0' for y in range(8) for x in range(8)))
    fnt[0] = 'font:  ' + fnt[0].strip()
    txt = lambda c, r, s: f"        db {c},{r}," + ','.join(str(ord(x)) for x in s) + ',0'
    t += vec + fnt
    t += ['textpal: dw ' + ','.join(str(i*2 * 0x421) for i in range(16)) + ',0'*240, 'spc:'] + ['        db ' + ','.join(map(str, spc[i:i+16])) for i in range(0, len(spc), 16)]
    t += ['t_res:', txt(1, 1, head), txt(1, 3, 'FRAMES'), txt(1, 5, 'LATE'), txt(1, 7, 'AVERAGE MS'), txt(1, 9, 'SLOWEST MS')] + ([txt(0, 11, credit)] if credit else []) + ['        db 255', 't_none:', txt(1, 3, 'THIS FILM NEEDS'), txt(1, 5, 'DSPXFILM.BIN'), txt(1, 7, 'IT IS NOT LOADED'), '        db 255']
    src = f'index = $C00000\nSMOOTH = {int(smooth)}\nkinds = ${0xC00000+KI:X}\nC_SIG = {p.ident[0]}\nC_ID = {p.ident[1]}\nNFRAMES = {len(frames)}\nSPCLEN = {len(spc)}\n' + open(H/'player.asm').read() + '\n'.join(t) + '\n        org $80FFE0\n        dw irq,irq,irq,irq,irq,irq,irq,irq,irq,irq,irq,irq,irq,irq,reset,irq\n'
    A = sasm.Asm(); end = 0
    for pc, bs, raw in A.run(src):
        o = pc & 0xFFFF; assert pc >> 16 == 0x80 and 0x8000 <= o and o+len(bs) <= 0x10000; rom[o:o+len(bs)] = bytes(bs); end = max(end, o+len(bs)) if o < 0xFFC0 else end
    assert end < 0xFFB0, end
    rom[0xFFB0:0xFFC0] = bytes(16); rom[0xFFC0:0xFFE0] = title.encode().ljust(21) + bytes([0x35 if big else 0x31, 0, {0x100000: 10, 0x200000: 11, 0x400000: 12}.get(size, 13), 0, 1, 0, 0, 0, 0, 0, 0])
    if big: rom[0x408000:0x410000] = rom[0x8000:0x10000]; rom[0xFFC0:0xFFE0] = bytes(32)
    return dspx.make_rom(bytes(rom), p), p.image, size
