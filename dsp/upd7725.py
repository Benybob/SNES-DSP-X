"""Clean-room NEC uPD7725 / uPD77C25 core.

Behavior follows the SNES DSP path in Mesen (NecDsp): 2048 x 24-bit
program words, 1024 x 16-bit data ROM, 256 x 16-bit data RAM, 4-deep
stack, and the 16-bit host port (low byte then high byte). Serial pins
are unused. This is not a copy of any Nintendo DSP program.
"""

from __future__ import annotations


def sext16(v: int) -> int:
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


class Upd7725:
    PROG_WORDS = 2048
    DATA_WORDS = 1024
    RAM_WORDS = 256
    STACK = 4

    def __init__(self, program: bytes, data: bytes):
        if len(program) != self.PROG_WORDS * 3:
            raise ValueError(f"program ROM must be {self.PROG_WORDS * 3} bytes")
        if len(data) != self.DATA_WORDS * 2:
            raise ValueError(f"data ROM must be {self.DATA_WORDS * 2} bytes")
        self.prog = [
            program[i]
            | (program[i + 1] << 8)
            | (program[i + 2] << 16)
            for i in range(0, len(program), 3)
        ]
        self.data = [
            data[i] | (data[i + 1] << 8) for i in range(0, len(data), 2)
        ]
        self.reset()

    def reset(self) -> None:
        self.pc = 0
        self.rp = 0
        self.dp = 0
        self.sp = 0
        self.k = 0
        self.l = 0
        self.m = 0
        self.n = 0
        self.a = 0
        self.b = 0
        self.tr = 0
        self.trb = 0
        self.dr = 0
        self.sr = 0  # DRC clear: 16-bit host port. RQM clear.
        self.stack = [0] * self.STACK
        self.ram = [0] * self.RAM_WORDS
        self.trace: list[int] = []
        # Flag bits: s1, s0, c, z, ov1, ov0
        self.fa = [0, 0, 0, 0, 0, 0]
        self.fb = [0, 0, 0, 0, 0, 0]
        self.halted = None  # "rqm" when spinning on the host

    # Flag indexes
    S1, S0, C, Z, OV1, OV0 = range(6)

    def _flags(self, select_b: int):
        return self.fb if select_b else self.fa

    def _set_flags(self, select_b: int, flags) -> None:
        if select_b:
            self.fb = flags
        else:
            self.fa = flags

    def _src(self, src: int) -> int:
        if src == 0:
            return self.trb
        if src == 1:
            return self.a
        if src == 2:
            return self.b
        if src == 3:
            return self.tr
        if src == 4:
            return self.dp
        if src == 5:
            return self.rp
        if src == 6:
            return self.data[self.rp & (self.DATA_WORDS - 1)]
        if src == 7:
            return (0x8000 - self.fa[self.S1]) & 0xFFFF
        if src == 8:
            self.sr |= 0x8000
            return self.dr
        if src == 9:
            return self.dr
        if src == 10:
            return self.sr
        if src == 13:
            return self.k
        if src == 14:
            return self.l
        if src == 15:
            return self.ram[self.dp & (self.RAM_WORDS - 1)]
        return 0

    def _load(self, dst: int, value: int) -> None:
        value &= 0xFFFF
        if dst == 1:
            self.a = value
        elif dst == 2:
            self.b = value
        elif dst == 3:
            self.tr = value
        elif dst == 4:
            self.dp = value
        elif dst == 5:
            self.rp = value
        elif dst == 6:
            self.dr = value
            self.sr |= 0x8000
        elif dst == 7:
            self.sr = (self.sr & 0x907C) | (value & ~0x907C)
        elif dst == 10:
            self.k = value
        elif dst == 11:
            self.k = value
            self.l = self.data[self.rp & (self.DATA_WORDS - 1)]
        elif dst == 12:
            self.l = value
            self.k = self.ram[(self.dp & (self.RAM_WORDS - 1)) | 0x40]
        elif dst == 13:
            self.l = value
        elif dst == 14:
            self.trb = value
        elif dst == 15:
            self.ram[self.dp & (self.RAM_WORDS - 1)] = value

    def _alu(self, opcode: int, idb: int) -> None:
        alu = (opcode >> 16) & 0xF
        if alu == 0:
            return
        pselect = (opcode >> 20) & 0x3
        asl = (opcode >> 15) & 1
        if pselect == 0:
            p = self.ram[self.dp & (self.RAM_WORDS - 1)]
        elif pselect == 1:
            p = idb
        elif pselect == 2:
            p = self.m
        else:
            p = self.n
        p &= 0xFFFF
        flags = list(self._flags(asl))
        acc = self.b if asl else self.a
        other_c = self.fa[self.C] if asl else self.fb[self.C]
        if alu == 0x1:
            result = acc | p
        elif alu == 0x2:
            result = acc & p
        elif alu == 0x3:
            result = acc ^ p
        elif alu == 0x4:
            result = acc - p
        elif alu == 0x5:
            result = acc + p
        elif alu == 0x6:
            result = acc - p - other_c
        elif alu == 0x7:
            result = acc + p + other_c
        elif alu == 0x8:
            result = acc - 1
            p = 1
        elif alu == 0x9:
            result = acc + 1
            p = 1
        elif alu == 0xA:
            result = ~acc
        elif alu == 0xB:
            result = (acc >> 1) | (acc & 0x8000)
        elif alu == 0xC:
            result = (acc << 1) | (1 if other_c else 0)
        elif alu == 0xD:
            result = (acc << 2) | 0x3
        elif alu == 0xE:
            result = (acc << 4) | 0xF
        else:
            result = ((acc << 8) | (acc >> 8)) & 0xFFFF
        result &= 0xFFFF
        flags[self.Z] = 1 if result == 0 else 0
        flags[self.S0] = 1 if result & 0x8000 else 0
        if not flags[self.OV1]:
            flags[self.S1] = flags[self.S0]
        if alu in (0x1, 0x2, 0x3, 0xA, 0xD, 0xE, 0xF):
            flags[self.C] = 0
            flags[self.OV0] = 0
            flags[self.OV1] = 0
        elif alu in (0x4, 0x5, 0x6, 0x7, 0x8, 0x9):
            overflow = (acc ^ result) & (p ^ (result if (alu & 1) else acc))
            flags[self.OV0] = 1 if overflow & 0x8000 else 0
            if flags[self.OV0] and flags[self.OV1]:
                flags[self.OV1] = 1 if flags[self.S0] == flags[self.S1] else 0
            else:
                flags[self.OV1] = 1 if (flags[self.OV1] or flags[self.OV0]) else 0
            flags[self.C] = 1 if ((acc ^ p ^ result ^ overflow) & 0x8000) else 0
        elif alu == 0xB:
            flags[self.C] = acc & 1
            flags[self.OV0] = 0
            flags[self.OV1] = 0
        elif alu == 0xC:
            flags[self.C] = 1 if acc & 0x8000 else 0
            flags[self.OV0] = 0
            flags[self.OV1] = 0
        if asl:
            self.b = result
        else:
            self.a = result
        self._set_flags(asl, flags)

    def _exec_op(self, opcode: int) -> None:
        src = (opcode >> 4) & 0xF
        dst = opcode & 0xF
        idb = self._src(src) & 0xFFFF
        self._alu(opcode, idb)
        self._load(dst, idb)
        if dst != 4:
            dpl = (opcode >> 13) & 3
            if dpl == 1:
                self.dp = (self.dp & 0xF0) | ((self.dp + 1) & 0x0F)
            elif dpl == 2:
                self.dp = (self.dp & 0xF0) | ((self.dp - 1) & 0x0F)
            elif dpl == 3:
                self.dp = self.dp & 0xF0
            self.dp ^= ((opcode >> 9) & 0xF) << 4
            self.dp &= 0xFFFF
        if ((opcode >> 8) & 1) and dst != 5:
            self.rp = (self.rp - 1) & 0xFFFF

    def _jump_taken(self, brch: int) -> bool:
        fa, fb = self.fa, self.fb
        if brch == 0x080:
            return fa[self.C] == 0
        if brch == 0x082:
            return fa[self.C] == 1
        if brch == 0x084:
            return fb[self.C] == 0
        if brch == 0x086:
            return fb[self.C] == 1
        if brch == 0x088:
            return fa[self.Z] == 0
        if brch == 0x08A:
            return fa[self.Z] == 1
        if brch == 0x08C:
            return fb[self.Z] == 0
        if brch == 0x08E:
            return fb[self.Z] == 1
        if brch == 0x0A0:
            return fa[self.S0] == 0
        if brch == 0x0A2:
            return fa[self.S0] == 1
        if brch == 0x0A8:
            return fa[self.S1] == 0
        if brch == 0x0AA:
            return fa[self.S1] == 1
        if brch == 0x0BC:
            return (self.sr & 0x8000) == 0
        if brch == 0x0BE:
            return (self.sr & 0x8000) != 0
        if brch == 0x0B0:
            return (self.dp & 0x0F) == 0
        if brch == 0x0B1:
            return (self.dp & 0x0F) != 0
        return False

    def step(self) -> None:
        opcode = self.prog[self.pc & (self.PROG_WORDS - 1)]
        this = self.pc
        self.trace.append(this)
        if len(self.trace) > 64:
            del self.trace[0]
        self.pc = (self.pc + 1) & 0xFFFF
        kind = opcode >> 22
        if kind == 0:
            self._exec_op(opcode)
        elif kind == 1:
            self._exec_op(opcode)
            self.sp = (self.sp - 1) & (self.STACK - 1)
            self.pc = self.stack[self.sp]
        elif kind == 2:
            brch = (opcode >> 13) & 0x1FF
            na = (opcode >> 2) & 0x7FF
            bank = opcode & 3
            jps = (self.pc & 0x2000) | (bank << 11) | na
            jpl = (bank << 11) | na
            if brch == 0x100:
                self.pc = jpl
            elif brch == 0x140:
                self.stack[self.sp] = self.pc
                self.sp = (self.sp + 1) & (self.STACK - 1)
                self.pc = jpl
            elif self._jump_taken(brch):
                if jps == this and brch in (0x0BC, 0x0BE):
                    self.halted = "rqm"
                    self.pc = this
                else:
                    self.pc = jps
        elif kind == 3:
            imm = (opcode >> 6) & 0xFFFF
            dst = opcode & 0xF
            self._load(dst, imm)
        prod = sext16(self.k) * sext16(self.l)
        self.m = (prod >> 15) & 0xFFFF
        self.n = (prod << 1) & 0xFFFF

    def run_until_host(self, limit: int = 200000) -> None:
        self.halted = None
        for _ in range(limit):
            self.step()
            if self.halted:
                return
        raise TimeoutError("DSP did not reach the host port")

    def status(self) -> int:
        return (self.sr >> 8) & 0xFF

    def data_read(self) -> int:
        """One SNES byte read of DR. 16-bit mode, low byte then high byte."""
        if self.sr & 0x1000:  # DRS set: second byte (high)
            self.sr &= ~0x8000
            self.sr &= ~0x1000
            self.halted = None
            return (self.dr >> 8) & 0xFF
        self.sr |= 0x1000
        return self.dr & 0xFF

    def data_write(self, value: int) -> None:
        """One SNES byte write of DR. Low byte then high byte."""
        value &= 0xFF
        if self.sr & 0x1000:
            self.sr &= ~0x8000
            self.sr &= ~0x1000
            self.dr = ((value << 8) | (self.dr & 0x00FF)) & 0xFFFF
            self.halted = None
        else:
            self.sr |= 0x1000
            self.dr = (self.dr & 0xFF00) | value


class Host:
    """SNES-side view of the port: 16-bit words, low byte first."""

    def __init__(self, dsp: Upd7725):
        self.dsp = dsp

    def _ready(self) -> None:
        if not (self.dsp.sr & 0x8000):
            self.dsp.run_until_host()

    def write_word(self, word: int) -> None:
        self._ready()
        if not (self.dsp.sr & 0x8000):
            raise TimeoutError("DSP not requesting a write")
        self.dsp.data_write(word & 0xFF)
        self.dsp.data_write((word >> 8) & 0xFF)

    def read_word(self) -> int:
        self._ready()
        if not (self.dsp.sr & 0x8000):
            raise TimeoutError("DSP not requesting a read")
        lo = self.dsp.data_read()
        hi = self.dsp.data_read()
        return lo | (hi << 8)

    def batch(
        self, opcode: int, head: list[int], items: list[tuple[int, ...]], outputs: int
    ) -> list[list[int]]:
        """ROTATE or PROJECT: send one item, read its results, repeat.

        The program answers each item before it takes the next one, so
        sending the whole list first loses results.
        """
        for word in [opcode, len(items), *head]:
            self.write_word(word & 0xFFFF)
        results = []
        for item in items:
            for word in item:
                self.write_word(word & 0xFFFF)
            results.append([self.read_word() for _ in range(outputs)])
        return results

    def command(self, opcode: int, args: list[int], outputs: int) -> list[int]:
        """Send every argument, then read every result.

        Use batch() for ROTATE or PROJECT with a count above 1.
        """
        self.write_word(opcode & 0xFFFF)
        for word in args:
            self.write_word(word & 0xFFFF)
        return [self.read_word() for _ in range(outputs)]
