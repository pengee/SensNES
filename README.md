# SensNES

A Nintendo Entertainment System emulator for Volvo Sensus head units: Windows CE 7, ARM, Qt 5.1. The engine is
[fceumm](https://github.com/libretro/libretro-fceumm) (libretro core), chosen because it is plain C and compiles
cleanly on this toolchain. No game files are included: the app plays `.nes` files you put on a USB stick.

> [!CAUTION]
> **Only play while parked.** Unofficial software can damage the head unit; you use this at your own risk.
> Only play games you have a right to own.

**For IHU 3.0 and 3.2.** It works on a car with 3.2. On a 3.0 nobody has tried it: it is built for that processor
too, and runs on an emulated one.

![A game running on the head unit of a Volvo](docs/img/running.gif)

| | |
|---|---|
| ![Little Nemo: Dream Master, with the pad below it](docs/img/lndm.jpg) | ![Super Mario Bros. 3 full screen on the dash](docs/img/smb3.jpg) |

## Install

> [!NOTE]
> Not on [Homebrew](https://github.com/aaayd/SPAppstore) yet - a Homebrew repository for SensNES is planned. Until then, this is a
> USB stick install.

You need a USB stick formatted as **FAT32**.

1. Download the `.vbf` file from the [latest release](../../releases/latest).
2. Copy it to the **root** of the USB stick, not into a folder. Remove any other `.vbf` files from the stick.
3. Plug the stick into the car.
4. The car offers a **Gracenote** update. That is this app: install it.
5. When it has finished installing, leave the USB stick in, lock the car and leave it for **4-5 minutes**.
6. Unlock the car and turn it back on. Check that **SensNES** is among your apps.
7. Once you see it there, you can take out the USB stick.

If the car says *"a newer version is installed"*, [build it yourself](#build) with higher letters.

## Play

Put `.nes` files on a USB stick, plug it in, and open SensNES: it lists the games it found. Tap one; the game goes to full
screen by itself a second later. Made small, it stays small and the game waits; tap it to go on.

| | |
|---|---|
| stick | the D-pad |
| A, B | A and B |
| SELECT, START | as on a pad |
| S1 S2 S3 / L1 L2 L3 | save and load a state, three slots |
| RESET | start the game over (the battery save is kept) |
| MENU | battery saved, back to the list |

**A phone makes a real controller.** A Bluetooth pad cannot pair with the unit itself, but it pairs
to any Android phone: install the [PadLink](https://github.com/pengee/Sensus-PadLink) app there, turn the
phone's hotspot on and join it from the car's Settings. SensNES calls the phone, draws the NES pad
on its screen (touch it; a pad paired to the phone will ride along in a later PadLink release), and
the unit's own touch pad steps back — the
saves and MENU stay on the dash. One phone app for every app on the unit: the buttons on the wire are the
libretro ids. Details: [docs/controller-support.md](docs/controller-support.md).

A game's battery save (progress in games like Zelda) is kept automatically when you leave the game or turn the car
off. SensNES keeps its own files (saves, states, the palette) in its data folder, not on the USB stick.

While a game runs, SensNES asks the unit for its speakers; the radio gives way and comes back when you leave the game,
make the tile small, or pull the stick out.

## Build

Python 3.9 or later and `pip install ziglang`.

```sh
python build.py package     # build/pkg: the app folder as it sits on the unit
python build.py repo        # packages/ and spappstore.json, for Homebrew
python build.py car <XX>    # the VBF for a USB stick
```

The tests run the real `SensNES.exe` on an emulated head unit and the real `qml/` on your PC:

```sh
pip install pillow unicorn PySide6_Essentials
python tools/make-testrom.py    # makes roms/sensustest.nes, our own test program
python tests/emulate.py         # CPU=A9; also CPU=A15 python tests/emulate.py
python tests/controls.py        # pictures of every screen in build/controls
```

## How it is put together

`src/game.c` runs the core on its own thread and hands the 256x240 picture over in three buffers; `src/screen.c`
draws it over Qt's own with OpenGL ES; `src/sound.c` and `src/wave.c` move the audio (including the car's leave to
make any); `src/romdb.c` scans the USB sticks; `src/shell.cpp` and `qml/` are the screen and the HMI handshake.
`ihu/` is the toolchain and the Sensus SDK, shared with [SensusDoom](https://github.com/aaayd/SensusDoom). Whose
work each part is: [THIRD-PARTY.md](THIRD-PARTY.md).

**A second core.** This app is meant to be copied the way it was copied from SensusDoom. Take the whole folder; swap
`engine/` for another libretro core and point `engine_files()` in `build.py` at its files; rewrite the core's host,
which is small (`src/libretro_host.c`: the six `retro_*` callbacks and the environment answers - mind
`fceumm_sndrate_hint`'s lesson, the rate you answer is the rate you must fold), its pacing and saves in `src/game.c`,
and the pad in `qml/`. `app.conf` needs its own PackageID, PartNumber and name. Everything else - `ihu/`, the wave
output with the car's leave, the screen, the shell, `tools/deploy-vbf.py`, the harness in `tests/`, and the phone
controller `src/padlink.c` - stays as it is: the new port only points `padlink_set_layout` at its own skin (a PNG
and a zone manifest, see [PadLink](https://github.com/pengee/Sensus-PadLink)) and reads `padlink_axis()` if its core has
analog sticks.

Why a Bluetooth pad cannot pair with the unit, and how the phone relay works instead:
[docs/controller-support.md](docs/controller-support.md).
