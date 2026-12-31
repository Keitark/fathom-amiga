"""Build one bootable 880 KiB disk and verify both streams, including overlap."""

from pathlib import Path
import struct

from asm import assemble

CHIP = 0x1000
SLOW = 0xC00000
BANK = 0x80000
STAGING_TOP = SLOW + BANK - 0x4000   # leave Kickstart's stack out of the probe
CHUNK = 11264                     # one DD cylinder
ADF_SIZE = 80 * CHUNK
HERE = Path(__file__).resolve().parent


def compress(raw):
    """Literals 1..127, or a 3..130 byte copy with a big-endian distance."""
    history = {}
    out = bytearray()
    run = bytearray()

    def flush():
        if run:
            out.append(len(run))
            out.extend(run)
            run.clear()

    i = 0
    while i < len(raw):
        key = raw[i:i+4]
        best, start = 0, 0
        limit = min(130, len(raw)-i)
        for at in reversed(history.get(key, ())):
            if i-at > 65535:
                break
            n = 4
            while n < limit and raw[at+n] == raw[i+n]:
                n += 1
            if n > best:
                best, start = n, at
            if n >= limit:
                break
        if best >= 4:
            flush()
            out.extend(struct.pack(">BH", best+125, i-start))
            count = best
        else:
            run.append(raw[i])
            if len(run) == 127:
                flush()
            count = 1
        for j in range(i,i+count):
            locations = history.setdefault(raw[j:j+4], [])
            locations.append(j)
            if len(locations) > 8:
                del locations[0]
        i += count
    flush()
    out.append(0)
    return bytes(out)


def decompress(data, pos=0, space=None):
    decoded = bytearray()
    while data[pos]:
        code = data[pos]
        pos += 1
        if code < 128:
            decoded.extend(data[pos:pos+code])
            pos += code
        else:
            delta = int.from_bytes(data[pos:pos+2], "big")
            pos += 2
            assert 0 < delta <= len(decoded)
            for _ in range(code-125):
                decoded.append(decoded[-delta])
        if space is not None:
            assert len(decoded) < space+pos, "unpacking would cross the source"
    return bytes(decoded), pos+1


def checkword(data):
    value = 0
    for (n,) in struct.iter_unpack(">I", data):
        value += n
        value = (value & 0xffffffff) + (value >> 32)
    return value ^ 0xffffffff


def make_disk(chip, cpu):
    chip_lz, cpu_lz = compress(chip), compress(cpu)
    packed = chip_lz + cpu_lz
    chunks = (len(packed)+CHUNK-1)//CHUNK
    size = chunks*CHUNK
    assert size < BANK - 65536, "too much working memory to load"
    assert len(chip)+CHIP < BANK-4096 and len(cpu) < BANK
    one, pos = decompress(packed)
    two, end = decompress(packed, pos, STAGING_TOP-SLOW-size)
    assert one == chip and two == cpu and end == len(packed)
    boot, sym = assemble((HERE/"boot.s").read_text(), 0, {
        "chip_start": CHIP, "code_start": SLOW, "packed_size": size,
        "packed_base": STAGING_TOP-size, "packed_top": STAGING_TOP,
        "chunks": chunks, "chunk_bytes": CHUNK,
        "progress_step": (138//chunks) & ~1
    })
    assert len(boot) <= 1024
    boot = bytearray(boot.ljust(1024, b"\0"))
    struct.pack_into(">I", boot, 4, checkword(boot))
    assert checkword(boot) == 0
    return (bytes(boot)+packed).ljust(ADF_SIZE,b"\0"), {
        "chip_packed":len(chip_lz), "cpu_packed":len(cpu_lz), "loader_buffer":size,
        "loader":sym
    }
