"""Build the DSP-X demo: a 32 KB ROM that shows whether its own chip program loaded and works.

    python examples/aim-demo/make_demo.py        writes build/dspx/DSPXDEMO.BIN, DSPXDEMO.sfc, and a copy for Mesen
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "dspx")]

import dspx  # noqa: E402
from dsp.upd7725 import Upd7725  # noqa: E402

# name on the screen, words to send, words to expect
TESTS = [
    ("SINCOS", [0x0001, 0x4000], [0x7FFF, 0x0000]),
    ("AIM RIGHT", [0x0002, 100, 0, 0x0200], [0x0200, 0x0000]),
    ("AIM UP LEFT", [0x0002, 0xFFFD, 0xFFFC, 0x0500], [0xFD00, 0xFC00]),     # a 3-4-5 triangle
    ("AIM DOWN", [0x0002, 0, 70, 0x0100], [0x0000, 0x0100]),
    ("UNKNOWN", [0x00EE], [0xFFFF]),
]


def source(p: dspx.Program) -> str:
    """The test list in front of the screen and port routines of the DSP-5 demo."""
    old = (ROOT / "snes" / "demo.asm").read_text(encoding="utf-8")
    routines = old[old.index("; ---- PPU"):old.index("; ---- pictures of the commands")]
    routines = routines.replace("lda #$0B\n    sec\n    sbc $40", f"lda #${len(TESTS) + 1:02X}\n    sec\n    sbc $40")
    start = old[old.index(".org $8000"):old.index("ident_ok:")].replace("not_dsp5", "not_ours")
    out = [start, "ident_ok:", "    inc $40"]
    data = ["rec_ident:", "    .db 1, 2", f"    .dw $0000, ${p.ident[0]:04X}, ${p.ident[1]:04X}"]
    text = ['msg_title:\n    .asciz "DSPX DEMO"', 'msg_idpref:\n    .asciz "IDENT "']
    for i, (name, send, want) in enumerate(TESTS):
        out += [f"    ldx #rec_{i}", "    jsr run_cmd", "    jsr tally", f"    ldx #yes_{i}", "    lda $30", f"    beq show_{i}",
                f"    ldx #no_{i}", f"show_{i}:", "    jsr print_line", "    lda $30", "    cmp #$02", f"    bne next_{i}", "    jmp aborted", f"next_{i}:"]
        data += [f"rec_{i}:", f"    .db {len(send)}, {len(want)}", "    .dw " + ", ".join(f"${v:04X}" for v in send + want)]
        text += [f'yes_{i}:\n    .asciz "{name} PASS"', f'no_{i}:\n    .asciz "{name} FAIL"']
    end = ["    lda $41", "    beq all_ok", "    jmp aborted", "all_ok:", "    ldx #msg_all", "    jsr print_line", "    stz $42", "    jmp finish"]
    for label, msg, code in (("not_ours", "msg_not", 1), ("aborted", "msg_failed", 2)):
        end += [f"{label}:", f"    ldx #{msg}", "    jsr print_line", f"    lda #${code:02X}", "    sta $42", "    jmp finish"]
    text += ['msg_all:\n    .asciz "ALL PASS"', 'msg_failed:\n    .asciz "FAILED"', 'msg_not:\n    .asciz "NOT DSPXDEMO"']
    return "\n".join([*out, *end, routines, *data, *text, old[old.index("\nfont:\n"):]])


def make() -> tuple[dspx.Program, bytes]:
    from snes.font import build as build_font
    from snes.snesasm import assemble

    p = dspx.build(ROOT / "examples" / "aim-demo" / "demo.toml", ROOT / "build" / "dspx")
    (ROOT / "snes" / "font.bin").write_bytes(build_font())
    rom = bytearray(assemble(source(p), ROOT / "snes")[0])
    rom[0x7FC0:0x7FE0] = b"DEMO".ljust(21) + bytes([0x20, 0x00, 0x05, 0, 1, 0, 0, 0, 0, 0, 0])
    return p, dspx.make_rom(bytes(rom), p)


def check() -> None:
    """Run the ROM on the 65816 model with the right program, with DSP-5, and with nothing."""
    from dsp.dspasm import assemble_file
    from tests.test_demo import run_rom, screen, word

    p, rom = make()
    prog, data, _ = assemble_file(ROOT / "dsp" / "dsp5.asm")
    for chip, last, passes in ((Upd7725(p.image[:6144], p.image[6144:]), "ALL PASS", len(TESTS) + 1),
                               (Upd7725(prog, data), "NOT DSPXDEMO", 0), (None, "NOT DSPXDEMO", 0)):
        _, _, machine = run_rom(rom, chip, {})
        rows = screen(machine)
        assert rows[-1] == last and word(machine.wram, 0x1002) == passes, rows


if __name__ == "__main__":
    program, game = make()
    check()
    folder = ROOT / "build" / "dspx"
    (folder / "DSPXDEMO.sfc").write_bytes(game)
    (folder / "DSPXDEMO (Mesen).sfc").write_bytes(game + program.image)
    print(dspx.report(program))
    print("written to", folder)
