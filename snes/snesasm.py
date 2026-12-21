"""Small 65816 assembler for the DSP-5 demo.

One code path. After reset the demo keeps A at 8 bits and X/Y at 16 bits,
except for the short 16-bit stretch inside print_line. REP and SEP update
the sizes the assembler uses, in source order.
"""

from __future__ import annotations

from pathlib import Path


class AssembleError(Exception):
    pass


IMPLIED = {
    "clc": 0x18,
    "sec": 0x38,
    "cld": 0xD8,
    "xce": 0xFB,
    "tax": 0xAA,
    "txa": 0x8A,
    "tay": 0xA8,
    "tya": 0x98,
    "txs": 0x9A,
    "tsx": 0xBA,
    "tcd": 0x5B,
    "inx": 0xE8,
    "dex": 0xCA,
    "iny": 0xC8,
    "dey": 0x88,
    "pha": 0x48,
    "pla": 0x68,
    "phy": 0x5A,
    "ply": 0x7A,
    "phx": 0xDA,
    "plx": 0xFA,
    "rts": 0x60,
    "rti": 0x40,
    "nop": 0xEA,
    "asl": 0x0A,
    "lsr": 0x4A,
    "inc": 0x1A,
    "dec": 0x3A,
}

BRANCHES = {
    "bra": 0x80,
    "bpl": 0x10,
    "bmi": 0x30,
    "bvc": 0x50,
    "bvs": 0x70,
    "bcc": 0x90,
    "bcs": 0xB0,
    "bne": 0xD0,
    "beq": 0xF0,
}

# (imm, dp, abs, abs_x, abs_y, long) opcode bytes. None is unsupported.
OPS = {
    "lda": (0xA9, 0xA5, 0xAD, 0xBD, 0xB9, 0xAF),
    "sta": (None, 0x85, 0x8D, 0x9D, 0x99, 0x8F),
    "cmp": (0xC9, 0xC5, 0xCD, 0xDD, 0xD9, 0xCF),
    "and": (0x29, 0x25, 0x2D, None, None, None),
    "ora": (0x09, 0x05, 0x0D, None, None, None),
    "eor": (0x49, 0x45, 0x4D, None, None, None),
    "adc": (0x69, 0x65, 0x6D, None, None, None),
    "sbc": (0xE9, 0xE5, 0xED, None, None, None),
    "stz": (None, 0x64, 0x9C, 0x9E, None, None),
    "inc": (None, 0xE6, 0xEE, 0xFE, None, None),
    "dec": (None, 0xC6, 0xCE, 0xDE, None, None),
    "ldx": (0xA2, 0xA6, 0xAE, None, 0xBE, None),
    "ldy": (0xA0, 0xA4, 0xAC, 0xBC, None, None),
    "cpx": (0xE0, 0xE4, 0xEC, None, None, None),
    "cpy": (0xC0, 0xC4, 0xCC, None, None, None),
    "jsr": (None, None, 0x20, None, None, None),
    "jmp": (None, None, 0x4C, None, None, 0x5C),
}

A_IMM = {"lda", "cmp", "and", "ora", "eor", "adc", "sbc"}
X_IMM = {"ldx", "cpx", "ldy", "cpy"}


def _strip_comment(line: str) -> str:
    out = []
    quote = False
    for ch in line:
        if ch == '"':
            quote = not quote
        if ch == ";" and not quote:
            break
        out.append(ch)
    return "".join(out).strip()


def _parse_number(text: str) -> tuple[int, str]:
    """Return (value, kind) where kind is dp, abs, or long."""
    raw = text[1:] if text.startswith("$") else text
    if text.startswith("$") or text.lower().startswith("0x"):
        digits = raw[2:] if raw.lower().startswith("0x") else raw
        value = int(digits, 16)
        width = len(digits)
        if width <= 2:
            return value, "dp"
        if width <= 4:
            return value, "abs"
        return value, "long"
    if text.isdigit() or (text.startswith("-") and text[1:].isdigit()):
        return int(text), "abs"
    raise AssembleError(f"bad number {text}")


def _split_index(operand: str) -> tuple[str, str | None]:
    low = operand.lower()
    if low.endswith(",x"):
        return operand[:-2].strip(), "x"
    if low.endswith(",y"):
        return operand[:-2].strip(), "y"
    return operand, None


class Assembler:
    def __init__(self, source: str, base_dir: Path):
        self.base_dir = base_dir
        self.lines: list[tuple[int, str]] = []
        for number, raw in enumerate(source.splitlines(), 1):
            text = _strip_comment(raw)
            if text:
                self.lines.append((number, text))
        self.labels: dict[str, int] = {}
        self.rom = bytearray(0x8000)
        self.written = bytearray(0x8000)

    def assemble(self) -> tuple[bytes, dict[str, int]]:
        self._walk(write=False)
        self.rom = bytearray(0x8000)
        self.written = bytearray(0x8000)
        self._walk(write=True)
        return bytes(self.rom), dict(self.labels)

    def _walk(self, write: bool) -> None:
        pc = 0x8000
        m8 = True
        x8 = True
        for number, text in self.lines:
            if text.endswith(":") and " " not in text:
                name = text[:-1]
                if not write:
                    if name in self.labels:
                        raise AssembleError(f"line {number}: duplicate label {name}")
                    self.labels[name] = pc
                continue
            if text.lower().startswith(".org"):
                pc = self._org(number, text)
                continue
            if text.lower().startswith(".incbin"):
                data = self._incbin(number, text)
                if write:
                    self._place(number, pc, data)
                pc += len(data)
                continue
            if text.lower().startswith(".asciz") or text.lower().startswith(".db") or text.lower().startswith(".dw"):
                data = self._data(number, text)
                if write:
                    self._place(number, pc, data)
                pc += len(data)
                continue
            data, m8, x8 = self._instruction(number, text, pc, m8, x8, write)
            if write:
                self._place(number, pc, data)
            pc += len(data)
            if pc > 0x10000:
                raise AssembleError(f"line {number}: past the end of bank 0")

    def _file_off(self, number: int, pc: int) -> int:
        if pc < 0x8000 or pc > 0xFFFF:
            raise AssembleError(f"line {number}: address ${pc:04X} is outside the LoROM bank")
        return pc - 0x8000

    def _place(self, number: int, pc: int, data: bytes) -> None:
        off = self._file_off(number, pc)
        end = off + len(data)
        if end > len(self.rom):
            raise AssembleError(f"line {number}: data runs past $FFFF")
        for index in range(off, end):
            if self.written[index]:
                raise AssembleError(f"line {number}: overlap at ${0x8000 + index:04X}")
            self.written[index] = 1
        self.rom[off:end] = data

    def _org(self, number: int, text: str) -> int:
        parts = text.split()
        if len(parts) != 2:
            raise AssembleError(f"line {number}: .org address")
        value, _kind = self._expr(number, parts[1])
        return value

    def _incbin(self, number: int, text: str) -> bytes:
        parts = text.split(None, 1)
        if len(parts) != 2:
            raise AssembleError(f"line {number}: .incbin name")
        name = parts[1].strip().strip('"')
        path = self.base_dir / name
        if not path.is_file():
            raise AssembleError(f"line {number}: missing {path}")
        return path.read_bytes()

    def _data(self, number: int, text: str) -> bytes:
        op, _, rest = text.partition(" ")
        op = op.lower()
        if op == ".asciz":
            if not (rest.startswith('"') and rest.endswith('"') and len(rest) >= 2):
                raise AssembleError(f"line {number}: .asciz \"text\"")
            return rest[1:-1].encode("ascii") + b"\x00"
        items = [item.strip() for item in rest.split(",") if item.strip()]
        out = bytearray()
        for item in items:
            value, _kind = self._expr(number, item)
            if op == ".db":
                out.append(value & 0xFF)
            else:
                out.append(value & 0xFF)
                out.append((value >> 8) & 0xFF)
        return bytes(out)

    def _expr(self, number: int, text: str) -> tuple[int, str]:
        text = text.strip()
        if text in self.labels:
            return self.labels[text], "abs"
        try:
            return _parse_number(text)
        except AssembleError as exc:
            raise AssembleError(f"line {number}: {exc}") from exc
        except ValueError as exc:
            raise AssembleError(f"line {number}: bad value {text}") from exc

    def _instruction(
        self,
        number: int,
        text: str,
        pc: int,
        m8: bool,
        x8: bool,
        write: bool,
    ) -> tuple[bytes, bool, bool]:
        parts = text.replace("\t", " ").split(None, 1)
        mnemonic = parts[0].lower()
        force_long = mnemonic.endswith(".l")
        if force_long:
            mnemonic = mnemonic[:-2]
        operand = parts[1].strip() if len(parts) > 1 else ""

        if mnemonic in ("rep", "sep"):
            value, _kind = self._expr(number, operand[1:] if operand.startswith("#") else operand)
            mask = value & 0xFF
            if mnemonic == "rep":
                if mask & 0x20:
                    m8 = False
                if mask & 0x10:
                    x8 = False
            else:
                if mask & 0x20:
                    m8 = True
                if mask & 0x10:
                    x8 = True
            return bytes((0xC2 if mnemonic == "rep" else 0xE2, mask)), m8, x8

        if mnemonic in IMPLIED and operand == "":
            return bytes((IMPLIED[mnemonic],)), m8, x8

        if mnemonic in BRANCHES:
            if not write:
                return b"\x00\x00", m8, x8
            target, _kind = self._expr(number, operand)
            rel = target - (pc + 2)
            if rel < -128 or rel > 127:
                raise AssembleError(f"line {number}: branch to {operand} is out of range")
            return bytes((BRANCHES[mnemonic], rel & 0xFF)), m8, x8

        if mnemonic not in OPS:
            raise AssembleError(f"line {number}: unknown {text}")

        body, index = _split_index(operand)
        if body.startswith("#"):
            mode = "imm"
            value_text = body[1:]
        else:
            value_text = body
            mode = ""
        if mode != "imm":
            if not write and self._is_label(value_text):
                value, kind = 0, "abs"
            else:
                value, kind = self._expr(number, value_text)
            if force_long:
                kind = "long"
            if index == "x":
                mode = "abs_x" if kind != "dp" else "dp"
            elif index == "y":
                mode = "abs_y" if kind != "dp" else "dp"
            else:
                mode = kind
        else:
            if not write and self._is_label(value_text):
                value = 0
            else:
                value, _kind = self._expr(number, value_text)

        opcodes = OPS[mnemonic]
        mode_index = {"imm": 0, "dp": 1, "abs": 2, "abs_x": 3, "abs_y": 4, "long": 5}[mode]
        opcode = opcodes[mode_index]
        if opcode is None:
            raise AssembleError(f"line {number}: {mnemonic} does not support {operand}")

        if mode == "imm":
            if mnemonic in X_IMM:
                width = 1 if x8 else 2
            elif mnemonic in A_IMM:
                width = 1 if m8 else 2
            else:
                width = 1 if m8 else 2
            data = bytes((opcode, value & 0xFF))
            if width == 2:
                data += bytes(((value >> 8) & 0xFF,))
            return data, m8, x8
        if mode == "dp":
            return bytes((opcode, value & 0xFF)), m8, x8
        if mode == "long":
            return bytes((opcode, value & 0xFF, (value >> 8) & 0xFF, (value >> 16) & 0xFF)), m8, x8
        return bytes((opcode, value & 0xFF, (value >> 8) & 0xFF)), m8, x8

    def _is_label(self, text: str) -> bool:
        if not text or text.startswith("$") or text.startswith("0x") or text[0].isdigit():
            return False
        return text in self.labels or text.replace("_", "a").isidentifier() or True


def assemble(source: str, base_dir: Path | None = None) -> tuple[bytes, dict[str, int]]:
    return Assembler(source, base_dir or Path(".")).assemble()


def assemble_file(path: Path) -> tuple[bytes, dict[str, int]]:
    return assemble(path.read_text(encoding="utf-8"), path.parent)
