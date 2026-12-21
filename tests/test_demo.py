"""Assemble the demo, run it on the 65816 model, and write the ROM images."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dsp.dspasm import assemble_file as assemble_dsp
from dsp.upd7725 import Upd7725
from snes.font import build as build_font
from snes.snes import Cpu, Machine
from snes.snesasm import assemble, assemble_file


SMOKE = """
.org $8000
reset:
    clc
    xce
    cld
    rep #$30
    lda #$BEEF
    sta $7E1000
    ldx #$1234
    phx
    plx
    cpx #$1234
    bne bad
    jsr sub
    lda $7E1002
    cmp #$0034
    bne bad
    sep #$20
    lda #$41
    sec
    sbc #$20
    cmp #$21
    bne bad8
    rep #$20
    lda #$0001
    sta $7E1004
    jmp spin
bad8:
    rep #$20
bad:
    lda #$0000
    sta $7E1004
spin:
    jmp spin
sub:
    lda #$0034
    sta $7E1002
    rts
.org $FFFC
.dw reset
"""


def patch_header(rom: bytearray) -> bytearray:
    off = 0x7FC0
    rom[off : off + 21] = b"DSP5 DEMO".ljust(21)
    rom[off + 0x15] = 0x20
    rom[off + 0x16] = 0x03
    rom[off + 0x17] = 0x05
    rom[off + 0x18] = 0x00
    rom[off + 0x19] = 0x01
    rom[off + 0x1A] = 0x00
    rom[off + 0x1B] = 0x00
    rom[off + 0x1C : off + 0x20] = b"\x00\x00\x00\x00"
    total = sum(rom) & 0xFFFF
    checksum = (total + 0x01FE) & 0xFFFF
    complement = checksum ^ 0xFFFF
    rom[off + 0x1C] = complement & 0xFF
    rom[off + 0x1D] = (complement >> 8) & 0xFF
    rom[off + 0x1E] = checksum & 0xFF
    rom[off + 0x1F] = (checksum >> 8) & 0xFF
    got = sum(rom) & 0xFFFF
    if got != checksum:
        raise AssertionError(f"checksum {got:04X} != stored {checksum:04X}")
    return rom


def row_text(vram: bytes, row: int) -> str:
    chars = []
    for col in range(32):
        tile = vram[(row * 32 + col) * 2]
        chars.append(" " if tile == 0 else chr(tile + 0x20))
    return "".join(chars).rstrip()


def screen(machine: Machine) -> list[str]:
    return [row_text(machine.vram, row) for row in range(16) if row_text(machine.vram, row)]


def word(buf: bytes, offset: int) -> int:
    return buf[offset] | (buf[offset + 1] << 8)


def run_rom(rom: bytes, dsp, labels: dict[str, int]) -> tuple[str, Cpu, Machine]:
    machine = Machine(rom, dsp)
    cpu = Cpu(machine)
    try:
        why = cpu.run()
    except Exception as exc:
        tail = " ".join(f"{pc:06X}:{op:02X}" for pc, op in cpu.trace[-12:])
        raise AssertionError(f"{exc}; trace {tail}") from exc
    if why != "spin":
        tail = " ".join(f"{pc:06X}:{op:02X}" for pc, op in cpu.trace[-12:])
        names = " ".join(f"{name}=${addr:04X}" for name, addr in sorted(labels.items(), key=lambda item: item[1])[:8])
        raise AssertionError(f"demo stopped by {why}; trace {tail}; {names}")
    return why, cpu, machine


def smoke() -> None:
    rom, _labels = assemble(SMOKE)
    _why, _cpu, machine = run_rom(bytes(rom), None, {})
    magic = word(machine.wram, 0x1000)
    flag = word(machine.wram, 0x1004)
    if magic != 0xBEEF or flag != 1:
        raise AssertionError(f"cpu smoke failed magic={magic:04X} flag={flag}")
    print("  ok  65816 smoke")


def load_demo() -> tuple[bytes, bytes, dict[str, int]]:
    font_path = ROOT / "snes" / "font.bin"
    font_path.write_bytes(build_font())
    rom, labels = assemble_file(ROOT / "snes" / "demo.asm")
    program, data, _dsp_labels = assemble_dsp(ROOT / "dsp" / "dsp5.asm")
    image = program + data
    if len(image) != 8192:
        raise AssertionError("DSP image is not 8192 bytes")
    patched = patch_header(bytearray(rom))
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    (build / "dsp5.bin").write_bytes(image)
    (build / "dsp5-demo.sfc").write_bytes(patched)
    (build / "dsp5-demo-mesen.sfc").write_bytes(bytes(patched) + image)
    return bytes(patched), image, labels


def expect_screen(machine: Machine, required: list[str]) -> None:
    rows = screen(machine)
    for line in required:
        if line not in rows:
            raise AssertionError(f"missing {line!r} in {rows}")


def main() -> None:
    smoke()
    rom, image, labels = load_demo()
    program, data = image[:6144], image[6144:]
    dsp = Upd7725(program, data)
    _why, _cpu, machine = run_rom(rom, dsp, labels)
    record = machine.wram
    magic = word(record, 0x1000)
    passes = word(record, 0x1002)
    fails = word(record, 0x1004)
    skips = word(record, 0x1006)
    status = record[0x100C]
    rows = screen(machine)
    if magic != 0xD505 or passes != 11 or fails != 0 or skips != 0 or status != 0:
        raise AssertionError(
            f"demo record magic={magic:04X} pass={passes} fail={fails} skip={skips} status={status} screen={rows}"
        )
    expect_screen(machine, ["DSP5 DEMO", "IDENT 00D5 0100", "ALL PASS"])
    print("  ok  demo with DSP-5")
    print("      " + " | ".join(rows))

    _why, _cpu, wrong = run_rom(rom, WrongIdent(), labels)
    if wrong.wram[0x100C] != 1 or word(wrong.wram, 0x1000) != 0xD505:
        raise AssertionError(f"wrong ident screen={screen(wrong)} status={wrong.wram[0x100C]}")
    expect_screen(wrong, ["IDENT 1234 5678", "NOT DSP5"])
    print("  ok  demo with a different DSP program")

    _why, _cpu, missing = run_rom(rom, None, labels)
    if missing.wram[0x100C] != 1 or word(missing.wram, 0x1000) != 0xD505:
        raise AssertionError(f"missing chip screen={screen(missing)} status={missing.wram[0x100C]}")
    expect_screen(missing, ["NOT DSP5"])
    print("  ok  demo with no chip")
    print("demo co-sim passed")


class WrongIdent:
    """Port that answers the first command with two words that are not DSP-5."""

    def __init__(self):
        self.sr = 0x8000
        self.dr = 0
        self.reads = [0x1234, 0x5678]

    def status(self) -> int:
        return 0x80 if self.sr & 0x8000 else 0x00

    def run_until_host(self) -> None:
        if not self.reads:
            return
        self.dr = self.reads.pop(0)
        self.sr |= 0x8000

    def data_write(self, value: int) -> None:
        if self.sr & 0x1000:
            self.sr &= ~0x1000
            self.sr &= ~0x8000
        else:
            self.sr |= 0x1000

    def data_read(self) -> int:
        if self.sr & 0x1000:
            self.sr &= ~0x1000
            self.sr &= ~0x8000
            return (self.dr >> 8) & 0xFF
        self.sr |= 0x1000
        return self.dr & 0xFF


if __name__ == "__main__":
    main()
