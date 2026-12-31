# FATHOM · The Astro demo

An original PAL demo for an Amiga 500 with OCS, Motorola 68000, 512 KiB Chip RAM and the 512 KiB trapdoor expansion at `$C00000`. One bootable 880 KiB floppy, one four-channel ProTracker module. The demo loops. Reset the Amiga to leave it.

The music is **In the bell**. Instrument 01 carries a jellyfish and 02 carries a manta ray. Both models are recoverable from the standalone MOD. Open the offline player and choose **Inside the instruments** to hear each note and rotate the points.

## Build

Use Python 3.11 or later with NumPy and Pillow. From the repository root run

```sh
python -B samples/fathom/build.py
```

Find the result under `research/artifacts/binaries/fathom/`. The map and unpacked banks go to `research/artifacts/tmp/fathom/`. Add `--rom "path/to/your-local-kickstart-1.3.rom"` to write a local WinUAE profile alongside the disk. Firmware is never embedded. No cross-compiler is needed.

| File | Use |
|---|---|
| Fathom.adf | Boot in DF0 on the target configuration. This is a raw boot disk with no Workbench filesystem. |
| Fathom.mod | Play or inspect the original 20-instrument song in a tracker. Preserve the exact sample bytes if you want to recover the models. |
| Fathom.html | Open locally in a current browser. Press Space to play, M to mute and F for fullscreen. The arrow keys seek by five seconds. |
| Fathom.zip | The portable disk, song, player, source and notes. The local profile, firmware, build products other than the three deliverables, and captures stay outside the archive. |

The browser reference interprets the control tables and the MOD in JavaScript. It uses software mixing and a 320 × 192 canvas. Only the Amiga build uses the actual Copper, blitter, Paula and generated 68000 code.

## Validation

Run from the repository root after building. The first command checks the boot block, both compressed streams, the module structure, both meshes and the addressing of the whole show. Add `--preview` for an MP4 if FFmpeg with libopenmpt is available. The second command uses an existing Playwright and Edge installation to check controls, sound, the saved MOD and pixel agreement over all 5,120 frames. Use `--channel chrome` for Chrome.

```sh
python -B samples/fathom/check.py --sheet
python -B samples/fathom/test_viewer.py --full
```

The proof sheet and `Fathom-reference.mp4` come from the software reference. The separate WinUAE recording uses the emulated display and stereo Paula output. See [the technical notes](TECHNIQUE.md) for the memory layout, cue sheet, emulator results and replay limits.

## Local run plan

1. Use the locally installed 68000 emulator for instruction tests. Keep the generated Amiga program inside emulation.
2. In the existing WinUAE bridge build, load only the generated disk, write-protected in DF0. Use the generated PAL OCS 68000 profile with real CPU speed and cycle-exact DMA, one drive, no Fast RAM, no shared drives, and a licensed local Kickstart 1.3 ROM.
3. Check the live chipset, memory map and floppy state via the local named pipe. Allow time for the cyan loader line and decompression. A solid amber screen indicates unavailable RAM. Red indicates a disk read failure.
4. Record only the internal display, mixed Paula audio and register trace. Keep all media under `research/artifacts/captures/fathom/`. Verify the music, the history planes and the return to the opening. Check the frame, overrun and loop counters in the linker map. Stop the test emulator after recording.
5. Keep the bridge, media and firmware out of the browser runtime. Rebuild from source after any changes. Do not track the generated disk or captures.
