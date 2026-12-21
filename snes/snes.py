"""65816 interpreter and a small SNES memory map for the DSP-5 demo.

The CPU covers the instructions in snes/demo.asm. The memory map is LoROM
plus the DSP-1 window in banks $30-$3F and $B0-$BF: data at $8000 and
status at $C000. A missing DSP returns zeros, so the demo's RQM timeout
can run.
"""

from __future__ import annotations


def _low_bank(bank: int) -> bool:
    bank &= 0xFF
    return bank <= 0x3F or 0x80 <= bank <= 0xBF


def _dsp_bank(bank: int) -> bool:
    bank &= 0xFF
    return 0x30 <= bank <= 0x3F or 0xB0 <= bank <= 0xBF


class Machine:
    def __init__(self, rom: bytes, dsp=None):
        if len(rom) != 0x8000:
            raise ValueError("demo ROM must be 32 KB")
        self.rom = bytes(rom)
        self.dsp = dsp
        self.wram = bytearray(0x20000)
        self.vram = bytearray(0x10000)
        self.ppu = bytearray(0x100)
        self.cpui = bytearray(0x200)
        self.vram_addr = 0
        self.vram_ctrl = 0x00

    def read(self, bank: int, addr: int) -> int:
        bank &= 0xFF
        addr &= 0xFFFF
        if _low_bank(bank) and addr <= 0x1FFF:
            return self.wram[addr]
        if _low_bank(bank) and 0x2100 <= addr <= 0x21FF:
            return self.ppu[addr - 0x2100]
        if _low_bank(bank) and 0x4200 <= addr <= 0x43FF:
            return self.cpui[addr - 0x4200]
        if _dsp_bank(bank) and addr >= 0x8000:
            return self._dsp_read(addr)
        if _low_bank(bank) and addr >= 0x8000:
            return self.rom[addr - 0x8000]
        if bank == 0x7E:
            return self.wram[addr]
        if bank == 0x7F:
            return self.wram[0x10000 + addr]
        return 0

    def write(self, bank: int, addr: int, value: int) -> None:
        bank &= 0xFF
        addr &= 0xFFFF
        value &= 0xFF
        if _low_bank(bank) and addr <= 0x1FFF:
            self.wram[addr] = value
            return
        if _low_bank(bank) and 0x2100 <= addr <= 0x21FF:
            self._ppu_write(addr - 0x2100, value)
            return
        if _low_bank(bank) and 0x4200 <= addr <= 0x43FF:
            self.cpui[addr - 0x4200] = value
            return
        if _dsp_bank(bank) and addr >= 0x8000:
            self._dsp_write(addr, value)
            return
        if bank == 0x7E:
            self.wram[addr] = value
            return
        if bank == 0x7F:
            self.wram[0x10000 + addr] = value

    def _dsp_ready(self) -> bool:
        if self.dsp is None:
            return False
        if self.dsp.sr & 0x8000:
            return True
        try:
            self.dsp.run_until_host()
        except TimeoutError:
            return False
        return bool(self.dsp.sr & 0x8000)

    def _dsp_read(self, addr: int) -> int:
        if not self._dsp_ready():
            return 0
        if addr >= 0xC000:
            return self.dsp.status()
        return self.dsp.data_read()

    def _dsp_write(self, addr: int, value: int) -> None:
        if addr >= 0xC000 or not self._dsp_ready():
            return
        self.dsp.data_write(value)

    def _ppu_write(self, reg: int, value: int) -> None:
        self.ppu[reg] = value
        if reg == 0x15:
            self.vram_ctrl = value
        elif reg == 0x16:
            self.vram_addr = (self.vram_addr & 0xFF00) | value
        elif reg == 0x17:
            self.vram_addr = (self.vram_addr & 0x00FF) | (value << 8)
        elif reg in (0x18, 0x19):
            off = (self.vram_addr & 0x7FFF) * 2
            self.vram[off + (0 if reg == 0x18 else 1)] = value
            on_high = bool(self.vram_ctrl & 0x80)
            if (reg == 0x19) == on_high:
                step = (1, 32, 128, 128)[self.vram_ctrl & 3]
                self.vram_addr = (self.vram_addr + step) & 0xFFFF


class Cpu:
    def __init__(self, machine: Machine):
        self.m = machine
        self.trace: list[tuple[int, int]] = []
        self.reset()

    def reset(self) -> None:
        self.a = 0
        self.x = 0
        self.y = 0
        self.sp = 0x01FF
        self.dp = 0
        self.dbr = 0
        self.pbr = 0
        self.e = True
        self.m8 = True
        self.x8 = True
        self.c = False
        self.z = False
        self.i = True
        self.d = False
        self.v = False
        self.n = False
        lo = self.m.read(0, 0xFFFC)
        hi = self.m.read(0, 0xFFFD)
        self.pc = lo | (hi << 8)
        self.trace = []

    def run(self, limit: int = 2_000_000) -> str:
        for _ in range(limit):
            start = self.pc
            op = self._fetch()
            self.trace.append((start, op))
            if len(self.trace) > 48:
                del self.trace[0]
            self._exec(op)
            if self.pc == start:
                return "spin"
        return "limit"

    def _fetch(self) -> int:
        bank = (self.pc >> 16) & 0xFF
        addr = self.pc & 0xFFFF
        value = self.m.read(bank, addr)
        self.pc = (bank << 16) | ((addr + 1) & 0xFFFF)
        return value

    def _push(self, value: int) -> None:
        self.m.write(0, self.sp, value & 0xFF)
        self.sp = (self.sp - 1) & 0xFFFF

    def _pull(self) -> int:
        self.sp = (self.sp + 1) & 0xFFFF
        return self.m.read(0, self.sp)

    def _nz(self, value: int, bits: int) -> None:
        mask = 0xFF if bits == 8 else 0xFFFF
        value &= mask
        self.z = value == 0
        self.n = bool(value & (0x80 if bits == 8 else 0x8000))

    def _readw(self, bank: int, addr: int, wide: bool) -> int:
        lo = self.m.read(bank, addr)
        if not wide:
            return lo
        hi = self.m.read(bank, (addr + 1) & 0xFFFF)
        return lo | (hi << 8)

    def _writew(self, bank: int, addr: int, value: int, wide: bool) -> None:
        self.m.write(bank, addr, value & 0xFF)
        if wide:
            self.m.write(bank, (addr + 1) & 0xFFFF, (value >> 8) & 0xFF)

    def _dp_addr(self) -> tuple[int, int]:
        return 0, (self.dp + self._fetch()) & 0xFFFF

    def _abs_addr(self) -> tuple[int, int]:
        lo = self._fetch()
        hi = self._fetch()
        return self.dbr, lo | (hi << 8)

    def _abs_xy(self, index: int) -> tuple[int, int]:
        bank, addr = self._abs_addr()
        return bank, (addr + index) & 0xFFFF

    def _long_addr(self) -> tuple[int, int]:
        lo = self._fetch()
        mid = self._fetch()
        bank = self._fetch()
        return bank, lo | (mid << 8)

    def _imm_a(self) -> int:
        if self.m8:
            return self._fetch()
        return self._fetch() | (self._fetch() << 8)

    def _imm_x(self) -> int:
        if self.x8:
            return self._fetch()
        return self._fetch() | (self._fetch() << 8)

    def _pack_p(self) -> int:
        return (
            (1 if self.c else 0)
            | (2 if self.z else 0)
            | (4 if self.i else 0)
            | (8 if self.d else 0)
            | (0x10 if self.x8 else 0)
            | (0x20 if self.m8 else 0)
            | (0x40 if self.v else 0)
            | (0x80 if self.n else 0)
        )

    def _unpack_p(self, value: int) -> None:
        self.c = bool(value & 1)
        self.z = bool(value & 2)
        self.i = bool(value & 4)
        self.d = bool(value & 8)
        new_x8 = bool(value & 0x10) or self.e
        self.m8 = bool(value & 0x20) or self.e
        if new_x8 and not self.x8:
            self.x &= 0xFF
            self.y &= 0xFF
        self.x8 = new_x8

    def _lda(self, value: int) -> None:
        if self.m8:
            self.a = (self.a & 0xFF00) | (value & 0xFF)
            self._nz(self.a, 8)
        else:
            self.a = value & 0xFFFF
            self._nz(self.a, 16)

    def _ldx(self, value: int) -> None:
        if self.x8:
            self.x = value & 0xFF
            self._nz(self.x, 8)
        else:
            self.x = value & 0xFFFF
            self._nz(self.x, 16)

    def _ldy(self, value: int) -> None:
        if self.x8:
            self.y = value & 0xFF
            self._nz(self.y, 8)
        else:
            self.y = value & 0xFFFF
            self._nz(self.y, 16)

    def _cmp(self, value: int) -> None:
        if self.m8:
            acc = self.a & 0xFF
            value &= 0xFF
            bits = 8
        else:
            acc = self.a & 0xFFFF
            value &= 0xFFFF
            bits = 16
        self.c = acc >= value
        self._nz(acc - value, bits)

    def _cpx(self, value: int) -> None:
        if self.x8:
            acc = self.x & 0xFF
            value &= 0xFF
            bits = 8
        else:
            acc = self.x & 0xFFFF
            value &= 0xFFFF
            bits = 16
        self.c = acc >= value
        self._nz(acc - value, bits)

    def _logic(self, kind: str, value: int) -> None:
        if self.m8:
            acc = self.a & 0xFF
            value &= 0xFF
            bits = 8
        else:
            acc = self.a & 0xFFFF
            value &= 0xFFFF
            bits = 16
        if kind == "and":
            result = acc & value
        elif kind == "ora":
            result = acc | value
        else:
            result = acc ^ value
        if bits == 8:
            self.a = (self.a & 0xFF00) | result
        else:
            self.a = result
        self._nz(result, bits)

    def _adc(self, value: int) -> None:
        if self.d:
            raise RuntimeError("decimal ADC is not used by the demo")
        if self.m8:
            acc = self.a & 0xFF
            value &= 0xFF
            result = acc + value + (1 if self.c else 0)
            self.v = bool((~(acc ^ value) & (acc ^ result) & 0x80))
            self.c = result > 0xFF
            self.a = (self.a & 0xFF00) | (result & 0xFF)
            self._nz(result, 8)
        else:
            acc = self.a & 0xFFFF
            value &= 0xFFFF
            result = acc + value + (1 if self.c else 0)
            self.v = bool((~(acc ^ value) & (acc ^ result) & 0x8000))
            self.c = result > 0xFFFF
            self.a = result & 0xFFFF
            self._nz(result, 16)

    def _sbc(self, value: int) -> None:
        if self.d:
            raise RuntimeError("decimal SBC is not used by the demo")
        if self.m8:
            acc = self.a & 0xFF
            value &= 0xFF
            result = acc - value - (0 if self.c else 1)
            self.v = bool(((acc ^ value) & (acc ^ result) & 0x80))
            self.c = result >= 0
            self.a = (self.a & 0xFF00) | (result & 0xFF)
            self._nz(result, 8)
        else:
            acc = self.a & 0xFFFF
            value &= 0xFFFF
            result = acc - value - (0 if self.c else 1)
            self.v = bool(((acc ^ value) & (acc ^ result) & 0x8000))
            self.c = result >= 0
            self.a = result & 0xFFFF
            self._nz(result, 16)

    def _branch(self, take: bool) -> None:
        offset = self._fetch()
        if offset & 0x80:
            offset -= 0x100
        if take:
            self.pc = (self.pc & 0xFF0000) | ((self.pc + offset) & 0xFFFF)

    def _push_a(self) -> None:
        if not self.m8:
            self._push(self.a >> 8)
        self._push(self.a)

    def _pull_a(self) -> None:
        lo = self._pull()
        if self.m8:
            self.a = (self.a & 0xFF00) | lo
            self._nz(self.a, 8)
        else:
            hi = self._pull()
            self.a = lo | (hi << 8)
            self._nz(self.a, 16)

    def _push_x(self) -> None:
        if not self.x8:
            self._push(self.x >> 8)
        self._push(self.x)

    def _pull_x(self) -> None:
        lo = self._pull()
        if self.x8:
            self.x = lo
            self._nz(self.x, 8)
        else:
            hi = self._pull()
            self.x = lo | (hi << 8)
            self._nz(self.x, 16)

    def _push_y(self) -> None:
        if not self.x8:
            self._push(self.y >> 8)
        self._push(self.y)

    def _pull_y(self) -> None:
        lo = self._pull()
        if self.x8:
            self.y = lo
            self._nz(self.y, 8)
        else:
            hi = self._pull()
            self.y = lo | (hi << 8)
            self._nz(self.y, 16)

    def _exec(self, op: int) -> None:
        if op == 0x18:
            self.c = False
        elif op == 0x38:
            self.c = True
        elif op == 0xD8:
            self.d = False
        elif op == 0xFB:
            new_e = self.c
            self.c = self.e
            self.e = new_e
            if self.e:
                self.m8 = True
                self.x8 = True
                self.x &= 0xFF
                self.y &= 0xFF
                self.sp = (self.sp & 0xFF) | 0x0100
        elif op in (0xC2, 0xE2):
            mask = self._fetch()
            flags = self._pack_p()
            flags = (flags & ~mask) if op == 0xC2 else (flags | mask)
            self._unpack_p(flags)
        elif op == 0xEA:
            pass
        elif op == 0xA9:
            self._lda(self._imm_a())
        elif op == 0xA5:
            bank, addr = self._dp_addr()
            self._lda(self._readw(bank, addr, not self.m8))
        elif op == 0xAD:
            bank, addr = self._abs_addr()
            self._lda(self._readw(bank, addr, not self.m8))
        elif op == 0xBD:
            bank, addr = self._abs_xy(self.x)
            self._lda(self._readw(bank, addr, not self.m8))
        elif op == 0xB9:
            bank, addr = self._abs_xy(self.y)
            self._lda(self._readw(bank, addr, not self.m8))
        elif op == 0xAF:
            bank, addr = self._long_addr()
            self._lda(self._readw(bank, addr, not self.m8))
        elif op == 0x85:
            bank, addr = self._dp_addr()
            self._writew(bank, addr, self.a, not self.m8)
        elif op == 0x8D:
            bank, addr = self._abs_addr()
            self._writew(bank, addr, self.a, not self.m8)
        elif op == 0x9D:
            bank, addr = self._abs_xy(self.x)
            self._writew(bank, addr, self.a, not self.m8)
        elif op == 0x99:
            bank, addr = self._abs_xy(self.y)
            self._writew(bank, addr, self.a, not self.m8)
        elif op == 0x8F:
            bank, addr = self._long_addr()
            self._writew(bank, addr, self.a, not self.m8)
        elif op == 0x64:
            bank, addr = self._dp_addr()
            self._writew(bank, addr, 0, not self.m8)
        elif op == 0x9C:
            bank, addr = self._abs_addr()
            self._writew(bank, addr, 0, not self.m8)
        elif op == 0x9E:
            bank, addr = self._abs_xy(self.x)
            self._writew(bank, addr, 0, not self.m8)
        elif op == 0xA2:
            self._ldx(self._imm_x())
        elif op == 0xA6:
            bank, addr = self._dp_addr()
            self._ldx(self._readw(bank, addr, not self.x8))
        elif op == 0xAE:
            bank, addr = self._abs_addr()
            self._ldx(self._readw(bank, addr, not self.x8))
        elif op == 0xBE:
            bank, addr = self._abs_xy(self.y)
            self._ldx(self._readw(bank, addr, not self.x8))
        elif op == 0xA0:
            self._ldy(self._imm_x())
        elif op == 0xA4:
            bank, addr = self._dp_addr()
            self._ldy(self._readw(bank, addr, not self.x8))
        elif op == 0xAC:
            bank, addr = self._abs_addr()
            self._ldy(self._readw(bank, addr, not self.x8))
        elif op == 0xBC:
            bank, addr = self._abs_xy(self.x)
            self._ldy(self._readw(bank, addr, not self.x8))
        elif op == 0xAA:
            self._ldx(self.a)
        elif op == 0xA8:
            self._ldy(self.a)
        elif op == 0x8A:
            self._lda(self.x)
        elif op == 0x98:
            self._lda(self.y)
        elif op == 0x9A:
            self.sp = self.x if not self.x8 else ((self.sp & 0xFF00) | (self.x & 0xFF))
        elif op == 0xBA:
            self._ldx(self.sp)
        elif op == 0x5B:
            self.dp = self.a & 0xFFFF
        elif op == 0xE8:
            self._ldx((self.x + 1))
        elif op == 0xCA:
            self._ldx((self.x - 1))
        elif op == 0xC8:
            self._ldy((self.y + 1))
        elif op == 0x88:
            self._ldy((self.y - 1))
        elif op == 0x48:
            self._push_a()
        elif op == 0x68:
            self._pull_a()
        elif op == 0xDA:
            self._push_x()
        elif op == 0xFA:
            self._pull_x()
        elif op == 0x5A:
            self._push_y()
        elif op == 0x7A:
            self._pull_y()
        elif op == 0x20:
            lo = self._fetch()
            hi = self._fetch()
            ret = (self.pc - 1) & 0xFFFF
            self._push(ret >> 8)
            self._push(ret)
            self.pc = (self.pbr << 16) | (lo | (hi << 8))
        elif op == 0x60:
            lo = self._pull()
            hi = self._pull()
            self.pc = (self.pbr << 16) | (((hi << 8) | lo) + 1) & 0xFFFF
        elif op == 0x40:
            self._unpack_p(self._pull())
            lo = self._pull()
            hi = self._pull()
            self.pc = (self.pbr << 16) | (lo | (hi << 8))
        elif op == 0x4C:
            lo = self._fetch()
            hi = self._fetch()
            self.pc = (self.pbr << 16) | (lo | (hi << 8))
        elif op == 0x5C:
            lo = self._fetch()
            mid = self._fetch()
            bank = self._fetch()
            self.pbr = bank
            self.pc = (bank << 16) | lo | (mid << 8)
        elif op == 0x80:
            self._branch(True)
        elif op == 0xF0:
            self._branch(self.z)
        elif op == 0xD0:
            self._branch(not self.z)
        elif op == 0x30:
            self._branch(self.n)
        elif op == 0x10:
            self._branch(not self.n)
        elif op == 0x90:
            self._branch(not self.c)
        elif op == 0xB0:
            self._branch(self.c)
        elif op == 0xC9:
            self._cmp(self._imm_a())
        elif op == 0xC5:
            bank, addr = self._dp_addr()
            self._cmp(self._readw(bank, addr, not self.m8))
        elif op == 0xCD:
            bank, addr = self._abs_addr()
            self._cmp(self._readw(bank, addr, not self.m8))
        elif op == 0xE0:
            self._cpx(self._imm_x())
        elif op == 0xE4:
            bank, addr = self._dp_addr()
            self._cpx(self._readw(bank, addr, not self.x8))
        elif op == 0xEC:
            bank, addr = self._abs_addr()
            self._cpx(self._readw(bank, addr, not self.x8))
        elif op == 0x29:
            self._logic("and", self._imm_a())
        elif op == 0x25:
            bank, addr = self._dp_addr()
            self._logic("and", self._readw(bank, addr, not self.m8))
        elif op == 0x2D:
            bank, addr = self._abs_addr()
            self._logic("and", self._readw(bank, addr, not self.m8))
        elif op == 0x09:
            self._logic("ora", self._imm_a())
        elif op == 0x05:
            bank, addr = self._dp_addr()
            self._logic("ora", self._readw(bank, addr, not self.m8))
        elif op == 0x0D:
            bank, addr = self._abs_addr()
            self._logic("ora", self._readw(bank, addr, not self.m8))
        elif op == 0x49:
            self._logic("eor", self._imm_a())
        elif op == 0x45:
            bank, addr = self._dp_addr()
            self._logic("eor", self._readw(bank, addr, not self.m8))
        elif op == 0x4D:
            bank, addr = self._abs_addr()
            self._logic("eor", self._readw(bank, addr, not self.m8))
        elif op == 0x69:
            self._adc(self._imm_a())
        elif op == 0x65:
            bank, addr = self._dp_addr()
            self._adc(self._readw(bank, addr, not self.m8))
        elif op == 0x6D:
            bank, addr = self._abs_addr()
            self._adc(self._readw(bank, addr, not self.m8))
        elif op == 0xE9:
            self._sbc(self._imm_a())
        elif op == 0xE5:
            bank, addr = self._dp_addr()
            self._sbc(self._readw(bank, addr, not self.m8))
        elif op == 0xED:
            bank, addr = self._abs_addr()
            self._sbc(self._readw(bank, addr, not self.m8))
        elif op == 0xE6:
            bank, addr = self._dp_addr()
            value = self._readw(bank, addr, not self.m8) + 1
            self._writew(bank, addr, value, not self.m8)
            self._nz(value, 8 if self.m8 else 16)
        elif op == 0xC6:
            bank, addr = self._dp_addr()
            value = self._readw(bank, addr, not self.m8) - 1
            self._writew(bank, addr, value, not self.m8)
            self._nz(value, 8 if self.m8 else 16)
        elif op == 0x1A:
            self._lda(self.a + 1)
        elif op == 0x3A:
            self._lda(self.a - 1)
        elif op == 0x0A:
            if self.m8:
                self.c = bool(self.a & 0x80)
                self._lda((self.a << 1) & 0xFF)
            else:
                self.c = bool(self.a & 0x8000)
                self._lda((self.a << 1) & 0xFFFF)
        elif op == 0x4A:
            if self.m8:
                self.c = bool(self.a & 0x01)
                self._lda((self.a & 0xFF) >> 1)
            else:
                self.c = bool(self.a & 0x01)
                self._lda((self.a & 0xFFFF) >> 1)
        elif op == 0x00:
            raise RuntimeError(f"BRK at ${self.pc - 1:06X}")
        else:
            raise RuntimeError(f"unimplemented opcode ${op:02X} at ${self.pc - 1:06X}")
