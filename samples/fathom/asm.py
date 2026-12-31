"""A small build-time encoder for the MC68000 instructions in this demo.

Two passes, explicit operand sizes, word branches, absolute longs by default.
Keeps the ADF reproducible without installing a native cross toolchain.
"""

import re
from struct import pack

REG = r"([da])([0-7])"
SIZE = {"b": 0, "w": 1, "l": 2}
COND = "bra bsr bhi bls bcc bcs bne beq bvc bvs bpl bmi bge blt bgt ble".split()


def word(value):
    if not -32768 <= value <= 65535:
        raise ValueError(f"word out of range: {value}")
    return pack(">H", value & 65535)


def longword(value):
    if not -(1 << 31) <= value < (1 << 32):
        raise ValueError(f"long out of range: {value}")
    return pack(">I", value & 0xffffffff)


def signed(n, bits):
    if not -(1 << (bits-1)) <= n < (1 << (bits-1)):
        raise ValueError(f"signed {bits} bit overflow: {n}")
    return n & ((1 << bits)-1)


def evaluate(expr, names, first):
    # Assembly expressions are sums of integer constants and symbol offsets.
    total = 0
    for term in expr.replace("-", "+-").split("+"):
        if not term:
            continue
        name = term.lstrip("-")
        if name.startswith("$"):
            value = int(name[1:], 16)
        elif name.isdecimal():
            value = int(name)
        elif first and name not in names:
            value = 0
        else:
            value = names[name]
        total += -value if term.startswith("-") else value
    return total


def reg(op, kind="d"):
    if not re.fullmatch(kind + r"[0-7]", op):
        raise ValueError(op)
    return int(op[1])


def encode(line, pc, names, first):
    op, _, args = line.partition(" ")
    mnemonic, _, suffix = op.partition(".")
    size = SIZE[suffix or "w"]
    args = re.split(r",(?![^()]*\))", args.replace(" ", "")) if args else []

    def expr(s):
        return evaluate(s, names, first)

    def imm(s):
        if not s.startswith("#"):
            raise ValueError(s)
        return expr(s[1:])

    def immediate(n):
        if size == 0:
            if not -128 <= n < 256:
                raise ValueError("byte out of range")
            return word(n & 255)
        return longword(n) if size == 2 else word(n)

    def ea(s):
        if re.fullmatch(REG, s):
            return (0 if s[0] == "d" else 8) + int(s[1]), b""
        for mode, pat in [(2, r"\(a([0-7])\)"), (3, r"\(a([0-7])\)\+"),
                          (4, r"-\(a([0-7])\)")]:
            m = re.fullmatch(pat, s)
            if m:
                return mode*8 + int(m[1]), b""
        m = re.fullmatch(r"([^()]*)\((a[0-7]|pc)(?:,([da])([0-7])\.([wl]))?\)", s)
        if m:
            n = expr(m[1])
            rel = m[2] == "pc"
            if rel:
                n = 0 if first else n - (pc+2)
            if m[3]:
                idx = (m[3] == "a")*0x8000 + int(m[4])*4096 + (m[5] == "l")*2048
                return (59 if rel else 48+int(m[2][1])), word(idx | signed(n, 8))
            return (58 if rel else 40+int(m[2][1])), word(signed(n, 16))
        if s.startswith("#"):
            return 60, immediate(imm(s))
        return 57, longword(expr(s))

    def unary(base, arg):
        mod, ext = ea(arg)
        return word(base | mod) + ext

    m = mnemonic
    if m == "dc":
        return b"".join((bytes([expr(a) & 255]) if size == 0 else immediate(expr(a))) for a in args)
    if m == "ds":
        return bytes(expr(args[0]) * (1 << size))
    if m == "even":
        return bytes(pc & 1)
    if pc & 1:
        raise ValueError("odd instruction address")
    if m in ("nop", "rts"):
        return word({"rts": 0x4e75, "nop": 0x4e71}[m])
    if m in ("jmp", "jsr"):
        return unary(0x4ec0 if m == "jmp" else 0x4e80, args[0])
    if m in COND or m == "dbra":
        base = 0x51c8 | reg(args[0]) if m == "dbra" else 0x6000 | COND.index(m) << 8
        return word(base) + word(0 if first else signed(expr(args[-1])-pc-2, 16))
    if m in ("clr", "neg", "not", "tst"):
        base = {"clr": 0x4200, "neg": 0x4400, "not": 0x4600, "tst": 0x4a00}[m]
        return unary(base | size << 6, args[0])
    if m in ("swap", "ext"):
        return word((0x4840 if m == "swap" else 0x4880 + (size == 2)*64) | reg(args[0]))

    src, dst = args
    if m == "move":
        sm, se = ea(src)
        dm, de = ea(dst)
        if dm >= 58 or (size == 0 and (sm >> 3 == 1 or dm >> 3 == 1)):
            raise ValueError("illegal move")
        return word([1, 3, 2][size] << 12 | (dm & 7) << 9 | (dm >> 3) << 6 | sm) + se + de
    if m == "moveq":
        return word(0x7000 | reg(dst) << 9 | signed(imm(src), 8))
    if m == "lea":
        return unary(0x41c0 | reg(dst, "a") << 9, src)
    if m in ("addq", "subq"):
        n = imm(src)
        if not 1 <= n <= 8:
            raise ValueError("quick arithmetic out of range")
        return unary(0x5000 | (n & 7) << 9 | (m == "subq") << 8 | size << 6, dst)
    if m in ("ori", "andi", "subi", "addi", "eori", "cmpi"):
        base = {"ori": 0, "andi": 2, "subi": 4, "addi": 6, "eori": 10, "cmpi": 12}[m]
        mod, ext = ea(dst)
        return word(base << 8 | size << 6 | mod) + immediate(imm(src)) + ext
    if m in ("add", "sub", "and", "or", "cmp", "eor"):
        base = {"add": 13, "sub": 9, "and": 12, "or": 8, "cmp": 11, "eor": 11}[m] << 12
        if re.fullmatch("a[0-7]", dst) and m in ("add", "sub", "cmp"):
            return unary(base | reg(dst, "a") << 9 | (7 if size == 2 else 3) << 6, src)
        if m == "eor" or not re.fullmatch("d[0-7]", dst):
            return unary(base | reg(src) << 9 | (4+size) << 6, dst)
        return unary(base | reg(dst) << 9 | size << 6, src)
    if m in ("mulu", "muls"):
        return unary(0xc0c0 | (m == "muls") << 8 | reg(dst) << 9, src)
    if m in ("asr", "asl", "lsl", "lsr", "ror", "rol"):
        count = imm(src) if src.startswith("#") else reg(src)
        if src.startswith("#") and not 1 <= count <= 8:
            raise ValueError("shift count")
        return word(0xe000 | (count & 7) << 9 | (m[-1] == "l") << 8 | size << 6 |
                    (not src.startswith("#")) << 5 | {"as": 0, "ls": 1, "ro": 3}[m[:2]] << 3 | reg(dst))
    if m in ("btst", "bchg", "bclr", "bset"):
        base = ("btst", "bchg", "bclr", "bset").index(m) << 6
        if src.startswith("#"):
            mod, ext = ea(dst)
            return word(0x0800 | base | mod) + word(imm(src)) + ext
        return unary(0x100 | reg(src) << 9 | base, dst)
    raise ValueError(f"unimplemented instruction {op}")


def assemble(source, origin, constants=None):
    names = dict(constants or {})
    for first in (True, False):
        data = bytearray()
        for number, raw in enumerate(source.splitlines(), 1):
            line = " ".join(raw.split(";")[0].strip().lower().split())
            if not line:
                continue
            pc = origin + len(data)
            try:
                if ":" in line:
                    label, line = line.split(":", 1)
                    if first:
                        if label in names:
                            raise ValueError(f"duplicate symbol {label}")
                        names[label] = pc
                    elif pc != names[label]:
                        raise ValueError("phase error")
                    line = line.strip()
                if line:
                    data.extend(encode(line, pc, names, first))
            except Exception as exc:
                raise ValueError(f"line {number} at ${pc:06x}: {raw} ({exc})") from exc
    return bytes(data), names
