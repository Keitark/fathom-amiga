# FATHOM · The Astro demo

**FATHOM is the Astro demo for the Amiga 500.** You can recover both 3D creatures from the music alone. Their coordinates are embedded in two chord samples in *In the bell*, the original four-channel ProTracker MOD.

**[Download Fathom.adf](https://github.com/Keitark/fathom-amiga/releases/download/v1.0.0/Fathom.adf)** · [Release notes](https://github.com/Keitark/fathom-amiga/releases/tag/v1.0.0) · [How the effects work](samples/fathom/TECHNIQUE.md)

## Two chords, two 3D models

| MOD instrument | Chord | Geometry encoded in the audio |
| --- | --- | --- |
| 01 · MEDUSA | Minor ninth | 1,024 points forming a jellyfish |
| 02 · MANTA | Major ninth | 1,024 points forming a manta ray |

Paula plays each chord as 8-bit audio. At startup the 68000 reads the **two lowest bits of every sample byte** and turns them into drawing instructions. Sixteen bytes encode one point’s X, Y and Z coordinates plus a fourth value that bends a tentacle or flexes a wing.

The shapes were designed separately and packed into the waveforms during synthesis. Transposing a chord in the tracker changes its pitch while the stored shape stays the same. Listen for instrument 02 at **1:18.4**. Three PAL fields later, the first three manta points appear among the jellyfish points.

[Recover both models from `Fathom.mod` with a short Python example](samples/fathom/TECHNIQUE.md#recover-both-models-from-the-mod) or [build the offline player](#rebuild) and choose **Inside the instruments** to hear each chord and rotate its model.

## Watch on an Amiga or in WinUAE

Use a PAL Amiga 500 with OCS, a stock 68000, 512 KiB Chip RAM and 512 KiB trapdoor RAM at `$C00000`. The tested emulator profile uses Kickstart 1.3, cycle-exact timing, no Fast RAM and one floppy drive. Supply your own licensed firmware.

Boot the 880 KiB disk in DF0. Allow the cyan loading line and decompression to finish. The demo takes over the machine and repeats after 5,120 fields, about 1 minute 42 seconds. Reset to exit. The raw boot disk has no Workbench filesystem.

Two complete WinUAE runs reached the opening again with zero overruns on the demo's field counter. Testing on a physical Amiga is still outstanding.

## What to look for

- **0:00** · The Copper reads the coast in reverse below the waterline and offsets each scanline to form ripples.
- **0:26** · Two rotating glass strands share a 32-entry palette. Their five colour bits select the highlight at each crossing.
- **0:38** · The scope shows instrument 01. At 0:45 its lowest two bits per sample have become the coordinates of a moving jellyfish.
- **1:18** · The 68000 switches between two generated drawing routines at a moving point boundary. The jellyfish gives way to the ray.

## Rebuild

Use Python 3.11 with the dependencies in `requirements.txt`. Run these commands from the repository root.

```sh
python -m pip install -r requirements.txt
python -B samples/fathom/build.py
python -B samples/fathom/check.py --sheet
```

The included Python assembler handles the 68000 code. The build creates the bootable ADF, the standalone MOD, an offline browser player and a portable ZIP under `research/artifacts/binaries/fathom/`. To inspect the models, open `Fathom.html` locally and select **Inside the instruments**. The browser version is a software reference. The Amiga disk runs its own display and music code.

The release disk contains 901,120 bytes. Its SHA-256 digest is

```text
610ab454f6c49200643ca63647a34ff17d3424c9db292d5b7dc85d02aef56bb1
```

## Source map

| Component | Files |
| --- | --- |
| Boot and unpack | [boot.s](samples/fathom/boot.s), [disk.py](samples/fathom/disk.py) |
| Timing and Copper lists | [player.s](samples/fathom/player.s), [raster.s](samples/fathom/raster.s) |
| Models and generated point code | [medusa.py](samples/fathom/medusa.py), [lights.s](samples/fathom/lights.s) |
| Artwork and direction | [art.py](samples/fathom/art.py), [show.py](samples/fathom/show.py) |
| Instruments, score and replay | [score.py](samples/fathom/score.py), [paula.s](samples/fathom/paula.s) |
| Build and validation | [build.py](samples/fathom/build.py), [asm.py](samples/fathom/asm.py), [check.py](samples/fathom/check.py) |

[Build options and validation](samples/fathom/README.md) include optional local research checks. No bridge or emulator is needed to build the disk or to use the offline player. Firmware, emulator binaries and recordings are excluded.
