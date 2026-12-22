"""Assembler for the DSP-5 uPD7725 program.

The source syntax is small on purpose. See dsp5.asm and README.md.
Instructions are encoded the way Mesen fetches them: 24-bit little-endian
in the program image, 16-bit little-endian in the data image.
"""

from __future__ import annotations

import math
import re
from pathlib import Path


SRCS = {
    "trb": 0,
    "a": 1,
    "b": 2,
    "tr": 3,
    "dp": 4,
    "rp": 5,
    "rom": 6,
    "drq": 8,
    "dr": 9,
    "sr": 10,
    "k": 13,
    "l": 14,
    "ram": 15,
    "none": 0,
}
DSTS = {
    "none": 0,
    "a": 1,
    "b": 2,
    "tr": 3,
    "dp": 4,
    "rp": 5,
    "drq": 6,
    "sr": 7,
    "k": 10,
    "l": 13,
    "trb": 14,
    "ram": 15,
}
ALUS = {
    "or": 0x1,
    "and": 0x2,
    "xor": 0x3,
    "sub": 0x4,
    "add": 0x5,
    "sbb": 0x6,
    "adc": 0x7,
    "shr1": 0xB,
    "shl1": 0xC,
    "dec": 0x8,
    "inc": 0x9,
    "not": 0xA,
    "xchg": 0xF,
}
PSELECT = {"ram": 0, "idb": 1, "m": 2, "n": 3}
BRANCHES = {
    "jnca": 0x080,
    "jca": 0x082,
    "jncb": 0x084,
    "jcb": 0x086,
    "jnza": 0x088,
    "jza": 0x08A,
    "jnzb": 0x08C,
    "jzb": 0x08E,
    "jnsa0": 0x0A0,
    "jsa0": 0x0A2,
    "jnsa1": 0x0A8,
    "jsa1": 0x0AA,
    "jnrqm": 0x0BC,
    "jrqm": 0x0BE,
    "jdpl0": 0x0B0,
    "jdpln0": 0x0B1,
}


def _op(pselect: int, alu: int, asl: int, src: int, dst: int, dpl: int = 0) -> int:
    word = (
        ((pselect & 3) << 20)
        | ((alu & 0xF) << 16)
        | ((asl & 1) << 15)
        | ((dpl & 3) << 13)
        | ((src & 0xF) << 4)
        | (dst & 0xF)
    )
    return word & 0xFFFFFF


def _ld(imm: int, dst: int) -> int:
    return (0xC00000 | ((imm & 0xFFFF) << 6) | (dst & 0xF)) & 0xFFFFFF


def _jp(brch: int, addr: int) -> int:
    return (0x800000 | ((brch & 0x1FF) << 13) | ((addr & 0x7FF) << 2)) & 0xFFFFFF


class AssembleError(Exception):
    pass


def _parse_imm(text: str, labels: dict[str, int], pc_labels: dict[str, int]) -> int:
    text = text.strip()
    if text in labels:
        return labels[text]
    if text in pc_labels:
        return pc_labels[text]
    if text.lower().startswith("0x"):
        return int(text, 16)
    return int(text, 10)


def assemble(source: str) -> tuple[bytes, bytes, dict[str, int]]:
    """Return (program_rom, data_rom, code_labels)."""
    lines: list[tuple[int, str]] = []
    block: list[tuple[int, str]] | None = None
    times = 0
    for n, raw in enumerate(source.splitlines(), 1):
        raw = raw.split(";")[0].strip()
        if raw.startswith(".rept"):
            if block is not None:
                raise AssembleError(f"line {n}: .rept inside .rept")
            block, times = [], int(raw.split()[1])
        elif raw == ".endr":
            if block is None:
                raise AssembleError(f"line {n}: .endr without .rept")
            lines += block * times
            block = None
        elif raw:
            (lines if block is None else block).append((n, raw))
    if block is not None:
        raise AssembleError(".rept without .endr")

    # Pass 1: labels and data, with code addresses.
    section = "prog"
    pc = 0
    data_pc = 0
    code: list[tuple[int, str]] = []
    data_words: list[int | None] = [0] * 1024
    labels: dict[str, int] = {}
    data_labels: dict[str, int] = {}
    pending_data: list[tuple[int, str]] = []

    for n, text in lines:
        if text == ".prog":
            section = "prog"
            continue
        if text == ".data":
            section = "data"
            continue
        if text.endswith(":"):
            name = text[:-1]
            if section == "prog":
                if name in labels:
                    raise AssembleError(f"line {n}: duplicate label {name}")
                labels[name] = pc
            else:
                if name in data_labels:
                    raise AssembleError(f"line {n}: duplicate data label {name}")
                data_labels[name] = data_pc
            continue
        if section == "prog":
            code.append((n, text))
            pc += 1
            if pc > 2048:
                raise AssembleError("program longer than 2048 instructions")
        else:
            pending_data.append((n, text))
            # Size the data item so labels that follow land correctly.
            parts = text.split(None, 1)
            op = parts[0].lower()
            if op == ".dw":
                data_pc += len(parts[1].split(",")) if len(parts) > 1 else 0
            elif op == ".sine":
                data_pc += int(parts[1])
            elif op == ".atan":
                data_pc += int(parts[1])
            else:
                raise AssembleError(f"line {n}: bad data directive {text}")
            if data_pc > 1024:
                raise AssembleError("data ROM longer than 1024 words")

    prog_words = [0] * 2048
    for addr, (n, text) in enumerate(code):
        # "." is the address of this instruction: "jnca .+2" skips the next one
        text = re.sub(r"\.\+(\d+)$", lambda m: str(addr + int(m.group(1))), text)
        prog_words[addr] = _encode(n, text, labels, data_labels)

    data_pc = 0
    for n, text in pending_data:
        parts = text.split(None, 1)
        op = parts[0].lower()
        if op == ".dw":
            for item in parts[1].split(","):
                data_words[data_pc] = _parse_imm(item, data_labels, labels) & 0xFFFF
                data_pc += 1
        elif op == ".sine":
            count = int(parts[1])
            for i in range(count):
                # i = 0 .. count-1 covers 0 to pi/2 inclusive when count == 257.
                s = math.sin((i / (count - 1)) * (math.pi / 2))
                data_words[data_pc] = min(0x7FFF, int(round(s * 32767))) & 0xFFFF
                data_pc += 1
        elif op == ".atan":
            count = int(parts[1])
            for i in range(count):
                # Input index i stands for ratio i/count, output is the angle
                # 0 .. almost 45 degrees in the DSP full-circle format.
                ratio = i / count
                angle = math.atan(ratio) / (2 * math.pi) * 65536
                data_words[data_pc] = int(round(angle)) & 0xFFFF
                data_pc += 1

    program = bytearray()
    for word in prog_words:
        program += bytes((word & 0xFF, (word >> 8) & 0xFF, (word >> 16) & 0xFF))
    data = bytearray()
    for word in data_words:
        w = 0 if word is None else word
        data += bytes((w & 0xFF, (w >> 8) & 0xFF))
    return bytes(program), bytes(data), labels


def _encode(n: int, text: str, labels: dict[str, int], data_labels: dict[str, int]) -> int:
    if "|" in text:
        return _parallel(n, text)
    parts = text.replace(",", " ").split()
    op = parts[0].lower()
    args = [a.lower() for a in parts[1:]]

    if op == "ld":
        if len(args) != 2:
            raise AssembleError(f"line {n}: ld needs imm, dst")
        imm = _parse_imm(args[0], data_labels, labels)
        if args[1] not in DSTS:
            raise AssembleError(f"line {n}: bad ld dest {args[1]}")
        return _ld(imm, DSTS[args[1]])

    if op == "nop":
        return 0

    if op == "mov":
        if len(args) < 2:
            raise AssembleError(f"line {n}: mov src, dst")
        src, dst = args[0], args[1]
        dpl = 1 if "dpinc" in args else 0
        if src not in SRCS or dst not in DSTS:
            raise AssembleError(f"line {n}: bad mov {text}")
        return _op(0, 0, 0, SRCS[src], DSTS[dst], dpl)

    if op == "ret":
        return 0x400000

    if op == "jmp":
        return _jp(0x100, _parse_imm(args[0], labels, data_labels))

    if op == "call":
        return _jp(0x140, _parse_imm(args[0], labels, data_labels))

    if op in BRANCHES:
        return _jp(BRANCHES[op], _parse_imm(args[0], labels, data_labels))

    if op in ("or", "and", "xor", "sub", "add", "sbb", "adc"):
        # alu <pselect-or-src>, <a|b>
        if len(args) != 2:
            raise AssembleError(f"line {n}: {op} src, acc")
        psrc, acc = args
        if acc not in ("a", "b"):
            raise AssembleError(f"line {n}: accumulator must be a or b")
        asl = 0 if acc == "a" else 1
        if psrc in ("m", "n", "ram"):
            return _op(PSELECT[psrc], ALUS[op], asl, 0, 0)
        if psrc not in SRCS:
            raise AssembleError(f"line {n}: bad operand {psrc}")
        return _op(PSELECT["idb"], ALUS[op], asl, SRCS[psrc], 0)

    if op in ("shr1", "shl1", "dec", "inc", "not", "xchg"):
        if args[0] not in ("a", "b"):
            raise AssembleError(f"line {n}: {op} a|b")
        asl = 0 if args[0] == "a" else 1
        return _op(0, ALUS[op], asl, 0, 0)

    raise AssembleError(f"line {n}: unknown {text}")


DPL = {"dpinc": 1, "dpdec": 2, "dpclr": 3}


def _parallel(n: int, text: str) -> int:
    """One instruction doing an ALU step, a move and a pointer step together.

    "add ram, a | mov b, k | dpinc". The ALU and the move both see the
    registers as they were; the pointer steps last. dpinc and dpdec change
    the low four bits of DP only. "dpx N" flips bits of its high nibble.
    """
    word, src, moved = 0, None, False
    for part in (p.strip().lower() for p in text.split("|")):
        name = part.split()[0]
        if part in DPL:
            word |= DPL[part] << 13
        elif name == "dpx":
            word |= (int(part.split()[1], 0) & 0xF) << 9
        elif part == "rpdec":
            word |= 1 << 8
        elif part == "ret":
            word |= 0x400000
        elif name == "mov" or name in ALUS:
            code = _encode(n, part, {}, {})
            uses_bus = name == "mov" or (code >> 20) & 3 == PSELECT["idb"]
            if uses_bus:
                if src is not None and src != (code >> 4) & 0xF:
                    raise AssembleError(f"line {n}: two different bus sources")
                src = (code >> 4) & 0xF
            if name == "mov":
                moved = True
            word |= code
        else:
            raise AssembleError(f"line {n}: cannot run in parallel: {part}")
    if moved and word & 0xF == DSTS["dp"] and word & (0x3F << 9):
        raise AssembleError(f"line {n}: DP is loaded and stepped at once")
    return word


def assemble_file(path: Path) -> tuple[bytes, bytes, dict[str, int]]:
    return assemble(path.read_text(encoding="utf-8"))
