# FATHOM / how the two instruments turn into animals

At 38.4 seconds the picture shows the waveform of the chord you hear. At 44.8 seconds a jellyfish unfolds from the line. Later, a manta ray takes its place. Both complete models can be recovered from the standalone MOD. No claim of historical priority is intended.

In [score.py](score.py), instrument 01 pairs a minor ninth chord with Medusa. Instrument 02 pairs a major ninth chord with Manta. The chord voicings and the shapes are independent design choices. [medusa.py](medusa.py) packs the coordinates into each synthesized waveform. Changing the tracker playback period transposes the chord without changing those bytes. The demo’s cues control when the models appear and how they move.

For a concrete example, follow order 12, row 16 (decimal). The tracker triggers instrument 02 at field 3,920, or 78.40 seconds. At field 3,923 the new pose uses 3 manta points and 1,021 jellyfish points. By field 3,981 all 1,024 points in the new pose come from Manta. The older poses fade through the other bitplanes.

## The data path

1. `score.py` synthesizes all 20 instruments from oscillators, filtered transients, envelopes and deterministic noise. The first two are 16,384-byte chords. `medusa.py` selects the nearest signed PCM value with the required two low bits. Each four consecutive samples supply a signed 8-bit coordinate in most-significant-pair-first order. Sixteen samples supply one point.
2. Each point has X, Y and Z coordinates plus Q, a bending weight. The models use the signed range −80 to 79. Changing just the projection of Q can open a bell, trail a tentacle or flex a wing. There are 1,024 points in each instrument.
3. The loader expands the intact MOD to Chip RAM. During initialization `lights.s` turns the PCM pairs directly into four signed 68000 displacement operands per point. It generates two routines in trapdoor RAM. There is no second XYZQ array on the disk.
4. For each pose the CPU builds four columns of signed offsets in units of **bits**. One column supplies the projected contribution of each allowed coordinate value, including the row pitch. Four table reads and three additions collapse a point to its bit address. The generated plotter shifts to a byte address and uses the complemented low bits as the bit number for `BSET`.
5. Each routine is 1,024 × 26 bytes plus two return instructions. The first batch of points shares a field with column construction. The second batch finishes the exposure in the next field. The blitter clears a spare plane while the CPU works. Four previous exposures remain visible as four independent bits, so palette entries can reward repeated hits and fade isolated ones.
6. For the species change, both routines use the same camera columns. A temporary return at a vertex boundary ends the ray prefix. The CPU restores the instruction and calls the jellyfish suffix at the matching boundary. Each exposure still visits exactly 1,024 points. No branch per point and no extra transition frames are stored.

## Recover both models from the MOD

After [building FATHOM](README.md#build), run this Python 3 example from the repository root. It reads only `Fathom.mod` and uses the standard library. If you have the MOD on its own, change the path to your copy. Each entry in `models` contains all 1,024 signed (X, Y, Z, Q) tuples for one animal.

```python
from pathlib import Path

mod = Path("research/artifacts/binaries/fathom/Fathom.mod").read_bytes()
assert mod[1080:1084] == b"M.K."
orders = mod[952:952 + mod[950]]
offset = 1084 + 1024 * (1 + max(orders))


def coord(pcm, i):
    a, b, c, d = pcm[i:i+4]
    u = (a & 3) << 6 | (b & 3) << 4 | (c & 3) << 2 | (d & 3)
    return u - 256 if u >= 128 else u


models = {}
for n, name in enumerate(("MEDUSA", "MANTA")):
    header = 20 + 30 * n
    size = 2 * int.from_bytes(mod[header + 22:header + 24], "big")
    pcm = mod[offset:offset + size]
    assert len(pcm) == size == 16384
    models[name] = [
        tuple(coord(pcm, i + axis) for axis in (0, 4, 8, 12))
        for i in range(0, size, 16)
    ]
    print(name, len(models[name]), models[name][0])
    offset += size
```

The original module gives these point counts and first vertices.

```text
MEDUSA 1024 (-51, -34, 42, -4)
MANTA 1024 (-39, 10, -2, 14)
```

You can check Medusa’s first X coordinate by hand. Its first four audio bytes are `FF 00 FF 01` in hex. Their low pairs are `11 00 11 01`, which form `11001101`, or −51 as a signed byte. [lights.s](lights.s) performs the same decoding on the Amiga.

Use the original sample bytes. Normalizing, dithering or lossy audio encoding can destroy the geometry. The illustrated close-up, skyline and sea floor have their own planar artwork.

## Raster scenes

Five interleaved colour bits form one 32-entry palette. Odd planes 1, 3 and 5 supply an eight-level material. Even planes 2 and 4 supply a four-level material. The palette implements the 8 × 4 interaction table. This uses single-playfield colour selection while retaining the separate odd and even scroll nibbles and modulos.

The CPU advances two independent 8.8 phases through 256-entry curves for every line. Each curve supplies a signed byte offset and a sub-word pixel delay. Given successive line addresses P and Q, the modulo for the line at P is `Q − P − 42` because a fetch includes the extra guard word. The two delays share `BPLCON1`. A second Copper list is patched while the first is on screen. Each of the 192 row groups has a beam wait, scroll write, two modulo writes and four locations for palette changes or blanks.

- At the coast the signed modulos reverse the cliffs below the waterline. The fifth plane carries the lettering and then the ascending apparition. A new initial pointer moves that plane through the sky and its reflection together.
- At the observatory a moving two-bit light field crosses three independent planes of ruins. Six sprite channels each reuse eight separated bands for the shoal. The same channels carry small lights over the illustrated bell.
- For the glass forms the source is a strip of 128 angular cross-sections of a five-lobed extrusion. Each scanline sees a separate angle on each strand. At an overlap the five bits select a third, brighter material.
- The tunnel splits corrugated log-radius and azimuth into different groups. Independent displacements, lighting and palette phase carry the motion.

## Cue sheet

The clock is five PAL fields per row and 64 rows per order. Times use nominal 50 Hz. The physical refresh rate determines wall time on a machine. The 16 patterns play once before order zero returns. The palette and camera cues are precomputed parameters. The 68000 computes scanline addresses and transformed points during playback.

| Start | Orders, decimal | Action |
|---|---|---|
| 0.0 s | 0–1 | The coast opens from a slit. Wordmark and tides share the reflection. |
| 12.8 s | 2–3 | Descend past the shoal and observatory. |
| 25.6 s | 4–5 | Twin glass strands change direction on the break. |
| 38.4 s | 6 | Watch instrument 01 decay with increasing scope gain. |
| 44.8 s | 7–8 | The low bits become Medusa. |
| 57.6 s | 9 | The living bell fills the picture. |
| 64.0 s | 10 | Dive through the corrugated polar field. |
| 70.4 s | 11 | The two strips return in violet. |
| 76.8 s | 12 | The point scene returns. Listen for instrument 02 at 78.4 s as the change to Manta begins. |
| 83.2 s | 13 | The bell returns in amber. |
| 89.6 s | 14–15 | Night tide, ascent, title and return to the opening. |

## Limits and hardware checks

The player decodes this composition's one-shot sample triggers, zero finetune, period slides 1xx and 2xx, Cxx volume and F05 speed. It does not implement every ProTracker command or support arbitrary replacement modules. It takes over the machine, uses PAL timing, and exits by reset. The browser reference has no emulated DMA contention. It uses a stereo mix of the score at 44.1 kHz.

The build map in `research/artifacts/tmp/fathom/map.json` records byte addresses and sizes. The display buffers have a separate allocation from the heap used by the boot loader. The loader turns off the floppy motor before reclaiming memory. It stages the packed streams below `$C7C000`, unpacks Chip RAM first and checks for destructive overlap at build time. Kickstart 1.3 reserved part of the upper end of trapdoor RAM in the recorded run. The loader queries Exec at the last longword of the staging area, `$C7BFFC`. Testing the last physical longword instead made a working expansion appear absent. The top 4 KiB of Chip RAM is reserved for the demo's stack.

| Bank | Contents |
|---|---|
| Chip, beginning at $001000 | Original module, hardware sprite chains, two Copper lists, cross-sections, light maps, pixel art and five exposure buffers |
| Trapdoor, beginning at $C00000 | 68000 program, the cue table, colour and address curves, projection columns and two generated plotters |

`frame` is the current field index, `misses` counts already-pending VERTB requests when the next picture is ready and `loops` counts complete turns. Read these through a local emulator monitor together with video, Paula activity and frame timing. A software-rendered MP4 alone cannot confirm hardware replay.

### WinUAE results

The corrected disk booted twice in the bridge build using the cycle-exact PAL A500 profile, OCS, 68000, Kickstart 1.3, 512 KiB Chip and 512 KiB trapdoor RAM. Each pass reached order zero again with `loops = 1` and `misses = 0`. This verifies the emulator profile. A physical A500 remains untested.

In the lossless pass, the bridge recorded 5,120 consecutive fields from the first display list through the end of order 15. The trace reported 800 blitter starts across the scope and point sequences. Each completed scope draw advances the history by one field. A new point image takes two fields. The last scope traces remain in the older planes for the first three point images.

All 5,120 active 320 × 192 images matched the disk-data decoder pixel for pixel before movie compression. The comparison accounts for WinUAE centring its output after the first field, the sprite origin, COLOR00 outside the open display and the retained history. The movie uses the bridge's display PNGs and mixed stereo Paula samples. Matching the opening chord across the loop measured 4,537,538 stereo samples. The movie maps that interval to 102.4 seconds at 50 fps.

## Technical reference points

The production uses original art, mathematical models, code and synthesis. The following references informed the design. No demo binaries, images or music were imported.

- [The Black Lotus, Making Eon](https://tbl.nu/2019/09/23/DemoIntroduction/) is an author account of A500 production targets. The separation between full-rate scene timing and two-field renders was useful for setting a budget here.
- [Hologon by The Electronic Knights](https://www.pouet.net/prod.php?which=88025) and [Batman Rises by Batman Group](https://www.pouet.net/prod.php?which=93011) were consulted through the project's existing local WinUAE bridge contact sheets and chip-summary reviews for the Amiga OCS/ECS profile. The former moves from luminous forms to tunnel and interior imagery. The latter alternates silhouettes, dense artwork and striking palette changes. The reports show Copper, blitter and sprite activity changing between phrases. These are observations about pacing and presentation. Register totals alone do not identify a particular algorithm.
- The [Amiga Hardware Reference Manual, Copper](https://www.theflatnet.de/pub/cbm/amiga/AmigaDevDocs/hard_2.html) and [playfields](https://www.theflatnet.de/pub/cbm/amiga/AmigaDevDocs/hard_3.html) describe the hardware. [Modulo Tricks](https://powerprograms.nl/amiga/amiga_tech_part_7.html) discusses the established use of separate odd and even modulos.

For the browser sandbox the three useful API requirements are an exact order/row/tick clock, read-only sample bytes before resampling, and per-scanline addressing of two independently transformed sources feeding one palette. The standalone reference demonstrates all three locally without a bridge dependency.
