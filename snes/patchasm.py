"""Small two-pass 65816 assembler for patches and for the benchmark code.

Syntax (one statement per line, ';' comments):
  org $C0D10E            set SNES address
  label:                 define label (global)
  .m8 / .m16 / .x8 / .x16  set immediate sizes (rep/sep also update them)
  db 1,$02 / dw $1234,label / dl label
  lda #$12  lda #label   immediate
  lda $12   dp (2 hex digits)      lda $1234 abs (4)   lda $123456 long (6)
  lda.b x / lda.w x / lda.l x      force size for label operands
  ,x ,y  (dp) (dp),y (dp,x) [dp] [dp],y  $12,s  ($12,s),y
  bra/bne/... label      brl/per label     jsr/jmp label (abs)   jsl/jml label (long)
  mvn $7E,$7F
Expressions: $hex, decimal, label, label+N, label-N, <expr (low byte), >expr (high), ^expr (bank).
"""
import re
import sys
import os

from snes.dis816 import OPS

TABLE = {}
for opc, (mn, mode) in enumerate(OPS):
    if mn in ("brk", "cop", "wdm") and opc != 0x00 and opc != 0x02:
        pass
    TABLE.setdefault((mn, mode), opc)
TABLE[("brk", "s")] = 0x00
TABLE[("nop", "")] = 0xEA


class AsmError(Exception):
    pass


def hirom_off(addr, size):
    b = addr >> 16
    a = addr & 0xFFFF
    if (b & 0x7F) >= 0x40 or a >= 0x8000:
        return ((b & 0x3F) << 16 | a) % size
    raise AsmError(f"not ROM: {addr:06X}")


class Asm:
    def __init__(self):
        self.labels = {}
        self.wid = {}

    def val(self, e, need=True):
        e = e.strip()
        if e.startswith("<"):
            return self.val(e[1:], need) & 0xFF if self.val(e[1:], need) is not None else None
        if e.startswith(">"):
            v = self.val(e[1:], need)
            return None if v is None else (v >> 8) & 0xFF
        if e.startswith("^"):
            v = self.val(e[1:], need)
            return None if v is None else (v >> 16) & 0xFF
        m = re.fullmatch(r"(.+?)([+-])(\$?[0-9A-Fa-f]+)", e)
        if m and not e.startswith("$"):
            b = self.val(m.group(1), need)
            o = self.num(m.group(3))
            return None if b is None else (b + o if m.group(2) == "+" else b - o)
        if re.fullmatch(r"\$[0-9A-Fa-f]+|\d+", e):
            return self.num(e)
        if e in self.labels:
            return self.labels[e]
        m = re.fullmatch(r"(.+?)([*/])(\d+)", e)
        if m:
            b = self.val(m.group(1), need)
            return None if b is None else b * int(m.group(3)) if m.group(2) == "*" else b // int(m.group(3))
        if need:
            raise AsmError(f"unknown label {e}")
        return None

    @staticmethod
    def num(t):
        return int(t[1:], 16) if t.startswith("$") else int(t)

    def width(self, e):
        e = e.strip()
        if re.fullmatch(r"\$[0-9A-Fa-f]+", e):
            n = len(e) - 1
            return 1 if n <= 2 else 2 if n <= 4 else 3
        b = re.split(r"[+-]", e)[0].strip()
        return self.wid.get(b)

    def parse_operand(self, mn, op, sz):
        """return (mode, expr) """
        op = op.strip()
        if op == "":
            return ("A" if (mn, "") not in TABLE and (mn, "A") in TABLE else "", None)
        if op.lower() == "a":
            return ("A", None)
        if op.startswith("#"):
            return ("#", op[1:])
        m = re.fullmatch(r"\[(.+)\],y", op)
        if m:
            return ("dily", m.group(1))
        m = re.fullmatch(r"\[(.+)\]", op)
        if m:
            e = m.group(1)
            return ("ail" if (sz == 2 or self.width(e) == 2) else "dil", e)
        m = re.fullmatch(r"\((.+),s\),y", op)
        if m:
            return ("sriy", m.group(1))
        m = re.fullmatch(r"\((.+)\),y", op)
        if m:
            return ("diy", m.group(1))
        m = re.fullmatch(r"\((.+),x\)", op)
        if m:
            e = m.group(1)
            return ("axi" if (sz == 2 or self.width(e) == 2 or mn in ("jmp", "jsr")) else "dxi", e)
        m = re.fullmatch(r"\((.+)\)", op)
        if m:
            e = m.group(1)
            return ("ai" if (sz == 2 or self.width(e) == 2 or mn == "jmp") else "di", e)
        m = re.fullmatch(r"(.+),s", op)
        if m:
            return ("sr", m.group(1))
        if mn in ("mvn", "mvp"):
            return ("mv", op)
        idx = ""
        m = re.fullmatch(r"(.+),([xy])", op)
        if m:
            op, idx = m.group(1), m.group(2)
        w = sz or self.width(op)
        if w is None:
            w = 2
        if mn in ("jsl", "jml"):
            w = 3
        base = {1: "d", 2: "a", 3: "al"}[w]
        return (base + idx if idx else base, op)

    def stmt_size_and_bytes(self, mn, sz, op, pc, m8, x8, final):
        if mn in ("bra", "beq", "bne", "bcc", "bcs", "bpl", "bmi", "bvc", "bvs"):
            t = self.val(op, final)
            off = 0 if t is None else t - (pc + 2)
            if (self.nstmt in self.long) and mn != "bra":
                inv = {"beq": "bne", "bne": "beq", "bcc": "bcs", "bcs": "bcc", "bpl": "bmi", "bmi": "bpl", "bvc": "bvs", "bvs": "bvc"}[mn]
                return [TABLE[(inv, "r")], 3, TABLE[("jmp", "a")], (t or 0) & 0xFF, (t or 0) >> 8 & 0xFF]
            if self.nstmt in self.long:
                return [TABLE[("jmp", "a")], (t or 0) & 0xFF, (t or 0) >> 8 & 0xFF]
            if final and not -128 <= off <= 127:
                self.newlong.add(self.nstmt)
                return [0xEA, 0xEA]
            if final and not -128 <= off <= 127:
                raise AsmError(f"branch out of range {mn} {op} at {pc:06X}")
            return [TABLE[(mn, "r")], off & 0xFF]
        if mn in ("brl", "per"):
            t = self.val(op, final)
            off = 0 if t is None else t - (pc + 3)
            return [TABLE[(mn, "rl")], off & 0xFF, (off >> 8) & 0xFF]
        if mn in ("jsr", "jmp") and op and not op.startswith("(") :
            t = self.val(op, final)
            t = 0 if t is None else t
            if final and (t >> 16) != (pc >> 16) and self.width(op) != 2:
                raise AsmError(f"{mn} to other bank {t:06X} at {pc:06X}")
            return [TABLE[(mn, "a")], t & 0xFF, (t >> 8) & 0xFF]
        if mn in ("rep", "sep"):
            v = self.val(op[1:], True)
            return [TABLE[(mn, "#8")], v]
        mode, e = self.parse_operand(mn, op, sz)
        if mode == "#":
            v = self.val(e, final) or 0
            if mn in ("ldx", "ldy", "cpx", "cpy"):
                n = 1 if x8 else 2
                key = (mn, "#x")
            elif mn in ("pea",):
                raise AsmError("pea takes an address")
            else:
                n = 1 if m8 else 2
                key = (mn, "#")
            return [TABLE[key]] + [(v >> (8 * i)) & 0xFF for i in range(n)]
        if mode == "mv":
            a, b = op.split(",")
            return [TABLE[(mn, "mv")], self.val(a, final) or 0, self.val(b, final) or 0]
        if (mn, mode) not in TABLE:
            # promote dp to abs if no dp form exists
            for alt in ({"d": "a", "dx": "ax", "dy": "ay", "a": "al", "ax": "alx"}.get(mode),):
                if alt and (mn, alt) in TABLE:
                    mode = alt
                    break
            else:
                raise AsmError(f"no mode {mn} {mode}")
        opc = TABLE[(mn, mode)]
        n = {"": 0, "A": 0, "d": 1, "dx": 1, "dy": 1, "di": 1, "dxi": 1, "diy": 1, "dil": 1, "dily": 1, "sr": 1,
             "sriy": 1, "a": 2, "ax": 2, "ay": 2, "ai": 2, "axi": 2, "ail": 2, "al": 3, "alx": 3, "s": 1}[mode]
        v = 0 if e is None else (self.val(e, final) or 0)
        return [opc] + [(v >> (8 * i)) & 0xFF for i in range(n)]

    def run(self, text):
        """Branches that do not reach are made long, then everything is assembled again."""
        self.long, self.nstmt = set(), 0
        while True:
            self.newlong = set(); self.labels = {}; self.wid = {}
            out = self.run1(text)
            if not self.newlong: return out
            self.long |= self.newlong

    def run1(self, text):
        out = None
        for final in (False, True):
            out = []
            pc = 0
            m8 = x8 = False
            pstack = []
            for ln, raw in enumerate(text.splitlines(), 1):
                line = raw.split(";")[0].strip()
                self.nstmt = ln
                if not line:
                    continue
                try:
                    while True:
                        mm = re.match(r"([A-Za-z_.@][\w.@]*):\s*(.*)", line)
                        if not mm or mm.group(1) in (".m8",):
                            break
                        if not final:
                            if mm.group(1) in self.labels:
                                raise AsmError(f"dup label {mm.group(1)}")
                        self.labels[mm.group(1)] = pc
                        line = mm.group(2).strip()
                    if not line:
                        continue
                    parts = line.split(None, 1)
                    mn = parts[0].lower()
                    op = parts[1].strip() if len(parts) > 1 else ""
                    if mn == "org":
                        pc = self.val(op)
                        continue
                    if mn in (".m8", ".m16", ".x8", ".x16"):
                        if mn == ".m8": m8 = True
                        if mn == ".m16": m8 = False
                        if mn == ".x8": x8 = True
                        if mn == ".x16": x8 = False
                        continue
                    if re.fullmatch(r"[a-z_]\w*", mn) and op.startswith("="):
                        self.labels[parts[0]] = self.val(op[1:])
                        w = self.width(op[1:])
                        if w: self.wid[parts[0]] = w
                        continue
                    if mn in ("db", "dw", "dl"):
                        n = {"db": 1, "dw": 2, "dl": 3}[mn]
                        bs = []
                        for e in op.split(","):
                            v = self.val(e, final) or 0
                            bs += [(v >> (8 * i)) & 0xFF for i in range(n)]
                        out.append((pc, bs, raw))
                        pc += len(bs)
                        continue
                    sz = None
                    if "." in mn:
                        mn, s = mn.split(".")
                        sz = {"b": 1, "w": 2, "l": 3}[s]
                    bs = self.stmt_size_and_bytes(mn, sz, op, pc, m8, x8, final)
                    if mn == "php":
                        pstack.append((m8, x8))
                    if mn == "plp" and pstack:
                        m8, x8 = pstack.pop()
                    if mn == "rep":
                        if bs[1] & 0x20: m8 = False
                        if bs[1] & 0x10: x8 = False
                    if mn == "sep":
                        if bs[1] & 0x20: m8 = True
                        if bs[1] & 0x10: x8 = True
                    out.append((pc, bs, raw))
                    pc += len(bs)
                except AsmError as ex:
                    raise AsmError(f"line {ln}: {raw.strip()}: {ex}")
        return out


def apply(rom, chunks):
    for pc, bs, _ in chunks:
        o = hirom_off(pc, len(rom))
        rom[o:o + len(bs)] = bytes(bs)


if __name__ == "__main__":
    a = Asm()
    for pc, bs, raw in a.run(open(sys.argv[1]).read()):
        print(f"{pc:06X} {' '.join(f'{b:02X}' for b in bs):<14} {raw.strip()}")
