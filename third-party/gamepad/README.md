# The Xbox One pad driver, vendored

`gamepad.dll` from [AYastrebov/sensus-gamepad](https://github.com/AYastrebov/sensus-gamepad), release
`v0.1.0-alpha` (tag `384b8f0`, downloaded 2026-12-30):

| file | bytes | sha256 (16) |
|---|---|---|
| `gamepad.dll` | 16384 | `5c92c5d6299d8d93` |
| `LICENSE` | 1067 | `6b2bf94455162f59` |

`build.py` ships it inside the package, undeclared in the manifest, so the unit never starts it on its
own: `src/ihupad.c` (also vendored, two deviations marked inside) names it to the unit at boot, and the
unit loads it into its USB stack only while a compatible pad is plugged in. A fault in a driver takes
the unit with it, hence the client's three-strikes count before it stops trying; **this driver has not
been tested in a real car** - the same warning its own README carries applies to us.

To raise the driver: build (or download) a new one, replace the bytes, note the new hashes here, and
rebuild; if the shared page ever changes shape, `PAD_SHARED_MAGIC` in `src/ihupad.h` changes with it.
