# Whose work this is

| Part | By | Licence |
|---|---|---|
| `engine/fceumm/` | The FCEUX team (Brad Taylor, feos and others) and the [libretro-fceumm](https://github.com/libretro/libretro-fceumm) port (firewave and others), commit `f88ed7e8a2d59276add9d36e7d9b67874810d66f`, unmodified, together with the `libretro-common` it vendors. | GPL 2.0, see `engine/fceumm/Copying` and `LICENSE` |
| `roms/sensustest.nes` | our own, made for the tests by `tools/make-testrom.py` | ours, free to pass on |
| `assets/` | the tile drawn here by `tools/make-icons.py` | ours |
| `ihu/openihu/` | [OpenIHU](https://github.com/x119/OpenIHU) (X119) | MIT, see `ihu/openihu/LICENSE` |
| start-up, HMI and toolchain code in `src/` and `ihu/`, `tools/deploy-vbf.py` | [Homebrew / SPAppstore](https://github.com/aaayd/SPAppstore); the HMI sequence follows sls13n's [sensus-sdk](https://github.com/sls13n/sensus-sdk) | GPL 2.0, see below |
| `repo-tool.py` | SPAppstore | PolyForm Noncommercial 1.0.0 |
| asking the car for leave to make sound, in `src/wave.c` | our own, music-only use of the unit's own `QtVictoriaIF.dll`; the interface - the exported names, the answers and the fact that the leave must be asked again every second - was first mapped for the community by [SensusAndroidAutoPlus](https://github.com/aaayd/SensusAndroidAutoPlus), of whose GPL-3 code nothing is used here | ours, GPL 2.0 |
| the Xbox One pad: `src/ihupad.c`, `src/ihupad.h` (two marked deviations) and `gamepad.dll` in the package | [sensus-gamepad](https://github.com/AYastrebov/sensus-gamepad) (AYastrebov), v0.1.0-alpha `384b8f0`; the driver parses the pad's Gaming Input Protocol in Rust without unsafe code | MIT, see `third-party/gamepad/LICENSE` |

`SensNES.exe` contains GPL code, so its source is offered under the GPL 2.0 with every release of it; build it with
`python build.py package` after `pip install ziglang`. No ROMs other than our own test program are shipped.
Nintendo, NES and the NES controller shape are trademarks of Nintendo; this program is not affiliated with them.

The files taken from [SPAppstore](https://github.com/aaayd/SPAppstore) are under the PolyForm Noncommercial License there. Their author,
aaayd, allows the copies in `src/`, `ihu/`, `qml/`, `tools/` and `build.py` here to be used under the GPL 2.0 as well. SPAppstore itself keeps
its licence, and so does `repo-tool.py`, a separate program that is not part of the app.
