"""Build FATHOM with Python, NumPy and Pillow. No assembler SDK required."""

from pathlib import Path
import argparse
import base64
import json
import struct
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

sys.dont_write_bytecode = True

from asm import assemble
from disk import CHIP, SLOW, BANK, HERE, compress, make_disk
import score
from show import Show, copper, sprites

ROOT = HERE.parents[1]
OUT = ROOT / "research/artifacts/binaries/fathom"
TMP = ROOT / "research/artifacts/tmp/fathom"
CAP = ROOT / "research/artifacts/captures/fathom"
CODE_LIMIT = 4096
SPLIT = 240


class Bank:
    def __init__(self,start):
        self.start = start
        self.data = bytearray()
        self.layout = {}
        self.bss = 0

    @property
    def pos(self):
        return self.start+len(self.data)+self.bss

    def label(self,name,size):
        if name:
            assert name not in self.layout, name
            self.layout[name] = [self.pos,size]

    def add(self,name,data):
        assert self.bss == 0
        if self.pos%2:
            self.data.append(0)
        self.label(name,len(data))
        ptr = self.pos
        self.data.extend(data)
        return ptr

    def reserve(self,name,size):
        assert self.pos%2 == 0
        self.label(name,size)
        self.bss += size


def build():
    module = score.compose()
    chip = Bank(CHIP)
    cpu = Bank(SLOW)
    cpu.add("code",bytes(CODE_LIMIT))
    chip.add("silent",bytes(8))
    mod = chip.add("module",module)
    constants = {"samples":mod+1084+score.ORDERS*1024,
                 "split":SPLIT,"length":score.FRAMES}
    constants["spr_bank_size"] = sprites(chip,cpu)
    chip.add("copper_a",copper())
    chip.add("copper_b",copper())
    cpu.add("ybits",struct.pack(">256i",*(i*384 for i in range(-128,128))))
    cpu.add("scope_rows",struct.pack(">2048h",*(
        max(-51,min(51,round(((i+128)%256-128)*.43*(1.48**gain))))*48
        for gain in range(8) for i in range(256))))
    show = Show(chip,cpu,SPLIT)
    show.direct(constants["samples"])
    chip.reserve("history",5*9216)
    cpu.reserve("columns",4*160*4)
    cpu.reserve("plotter",1024*26+4)
    cpu.reserve("plotter_ray",1024*26+4)
    for bank in [chip,cpu]:
        constants.update({k:pos for k,(pos,_) in bank.layout.items()})
    constants["plotter_two"] = constants["plotter"]+26*SPLIT+2
    constants["ray_two"] = constants["plotter_ray"]+26*SPLIT+2
    src = "\n".join((HERE/part).read_text(encoding="utf8") for part in
                    ("player.s","raster.s","lights.s","paula.s"))
    code,symbols = assemble(src,SLOW,constants)
    assert len(code)<=CODE_LIMIT
    assert symbols["prototype_end"]-symbols["prototype"]==26
    cpu.data[:len(code)] = code
    print(f"68000 code {len(code):,} bytes. MOD {len(module):,} bytes. {len(show.palettes)} palettes.")
    print(f"Chip high water ${chip.pos:06x}. Trapdoor high water ${cpu.pos:06x}.")
    print("Largest projected offsets", show.max_point)
    assert chip.pos <= BANK-4096, "reserve Chip top page for stack"
    assert cpu.pos <= SLOW+BANK
    adf,stats = make_disk(bytes(chip.data),bytes(cpu.data))
    print(f"Packed streams {stats['chip_packed']:,} + {stats['cpu_packed']:,} bytes.")
    return module,adf,chip,cpu,{
        **stats,"symbols":symbols, "code_bytes":len(code),
        "chip":chip.layout, "cpu":cpu.layout, "mod_size":len(module),
        "chip_end":chip.pos,"cpu_end":cpu.pos,"palettes":len(show.palettes),
        "frames":score.FRAMES, "peak_point_offsets":show.max_point.tolist()}


def viewer(chip,cpu,info):
    # Keep the standalone reference data-only. The browser gets neither the
    # bootblock nor the 68000 program. No emulator or host connection is used.
    keys=("module","spr_tables","spr_seeds","scope_rows","scope_card","cues")
    meta={key:info["symbols"][key] for key in keys}
    meta.update(chip=len(chip.data),cpu=len(cpu.data),frames=info["frames"],modSize=info["mod_size"])
    raw=compress(bytes(chip.data))+compress(bytes(CODE_LIMIT)+cpu.data[CODE_LIMIT:])
    template=(HERE/"viewer.html").read_text(encoding="utf8")
    script=(HERE/"viewer.js").read_text(encoding="utf8")
    return (template.replace("__MAP__",json.dumps(meta))
            .replace("__DATA__", base64.b64encode(raw).decode("ascii"))
            .replace("__PLAYER__",script))


def archive(folder):
    """Only original portable files. Never pick up local configuration or ROMs."""
    release = ("Fathom.adf", "Fathom.mod", "Fathom.html")
    source = ("README.md","TECHNIQUE.md","asm.py","art.py","build.py","check.py",
              "disk.py","medusa.py","score.py","show.py","test_viewer.py",
              "boot.s","lights.s","paula.s","player.s","raster.s","viewer.html","viewer.js")
    readme = """F A T H O M    /    IN THE BELL

One sea. Two instruments that remember its inhabitants.

Fathom.adf    Boot in DF0 on a PAL Amiga 500 with OCS, 68000,
              Kickstart 1.3, 512 KiB Chip RAM and 512 KiB trapdoor
              memory at $C00000. Reset to exit the loop.
Fathom.mod    Original four-channel ProTracker music, 16 patterns.
Fathom.html   Offline software preview. Open in a browser and press
              Space. Try Inside the instruments to inspect each model.

Source, build notes and technical details are in samples/fathom/.
Firmware is not included.
"""
    with ZipFile(folder/"Fathom.zip","w") as z:
        def put(name,data):
            item = ZipInfo(name)
            item.compress_type = ZIP_DEFLATED
            item.external_attr = 0o100644 << 16
            z.writestr(item,data)
        put("ReadMe.txt",readme.replace("\n","\r\n"))
        for name in release:
            put(name,(folder/name).read_bytes())
        for name in source:
            put("samples/fathom/"+name,(HERE/name).read_bytes())


def profile(rom,adf):
    """Local isolated profile. Paths and firmware stay out of the source."""
    if not rom.is_file():
        raise ValueError(f"Missing local Kickstart ROM {rom}")
    return f"""config_description=FATHOM | PAL A500 OCS 512K Chip + 512K trapdoor
use_gui=no
quickstart=0
chipset_compatible=A500
chipset=ocs
ntsc=false
cpu_type=68000
cpu_model=68000
cpu_speed=real
cpu_compatible=true
cpu_24bit_addressing=true
cpu_cycle_exact=true
cpu_memory_cycle_exact=true
blitter_cycle_exact=true
cycle_exact=true
chipmem_size=1
bogomem_size=2
fastmem_size=0
z3mem_size=0
kickstart_rom_file={rom.resolve()}
nr_floppies=1
floppy0type=0
floppy1type=-1
floppy2type=-1
floppy3type=-1
floppy0={adf.resolve()}
floppy0wp=true
floppy_write_protect=true
floppy_speed=100
gfx_fullscreen_amiga=false
gfx_width_windowed=752
gfx_height_windowed=574
gfx_linemode=double
gfx_center_horizontal=smart
gfx_center_vertical=smart
sound_output=normal
sound_channels=stereo
sound_frequency=44100
sound_interpol=anti
sound_filter=emulated
sound_filter_type=standard
show_leds=false
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rom",type=Path,help="Also prepare a local read-only A500 profile")
    parser.add_argument("--out",type=Path,default=OUT)
    args=parser.parse_args()
    mod,adf,chip,cpu,info=build()
    args.out.mkdir(parents=True,exist_ok=True)
    TMP.mkdir(parents=True,exist_ok=True)
    (args.out/"Fathom.adf").write_bytes(adf)
    (args.out/"Fathom.mod").write_bytes(mod)
    (args.out/"Fathom.html").write_text(viewer(chip,cpu,info),encoding="utf8",newline="\n")
    (TMP/"map.json").write_text(json.dumps(info,indent=2),encoding="utf8")
    (TMP/"chip.bin").write_bytes(chip.data)
    (TMP/"cpu.bin").write_bytes(cpu.data)
    if args.rom:
        (args.out/"Fathom.uae").write_text(profile(args.rom,args.out/"Fathom.adf"),encoding="utf8")
    archive(args.out)
    print(args.out)


if __name__=="__main__":
    main()
