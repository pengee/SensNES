#!/usr/bin/env python3
"""Build SensNES: NES on the head unit, with fceumm (libretro core, pure C).

  python build.py engine     compile the engine objects only - for bringing the core up on the toolchain
  python build.py package    build/pkg: the app folder as it sits on the unit
  python build.py repo       the same, then packages/ and spappstore.json: what Homebrew installs from
  python build.py car <XX>   the same as package, then build/car: a VBF for a USB stick. XX = version letters,
                             higher than those of any VBF installed this way before, Homebrew's included

Needs Python 3.9 or later and `pip install ziglang`. The engine is engine/fceumm (libretro-fceumm, GPL-2.0);
its file set follows Makefile.common there, without the NTSC filter and the HD pack. No ROMs are shipped."""
import glob
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "ihu"))
import manifest  # noqa: E402
import toolchain  # noqa: E402

SDK, OUT, SRC = (os.path.join(HERE, *p) for p in (("ihu", "openihu"), ("build",), ("src",)))
CONF = manifest.read_conf(os.path.join(HERE, "app.conf"))
SUMMARY = "Nintendo Entertainment System for the head unit"
CORE = os.path.join(HERE, "engine", "fceumm", "src")
LCOMM = os.path.join(CORE, "drivers", "libretro", "libretro-common")

# the list of Makefile.common, minus the NTSC filter (HAVE_NTSC=0) and the HD pack (HAVE_HDPACK=0)
ENGINE_CORE = ("cart.c", "cheat.c", "crc32.c", "fceu-endian.c", "fceu-memory.c", "fceu.c", "fds.c", "fds_apu.c",
               "file.c", "filter.c", "general.c", "input.c", "md5.c", "nsf.c", "palette.c", "ppu.c", "sound.c",
               "state.c", "video.c", "vsuni.c", "ines.c", "unif.c", "x6502.c",
               "drivers/libretro/libretro.c", "drivers/libretro/libretro_dipswitch.c")
ENGINE_LCOMMON = ("compat/compat_posix_string.c", "compat/compat_snprintf.c", "compat/compat_strcasestr.c",
                  "compat/compat_strl.c", "compat/fopen_utf8.c", "encodings/encoding_crc32.c",
                  "encodings/encoding_utf.c", "features/features_cpu.c", "file/file_path.c", "file/file_path_io.c",
                  "streams/file_stream.c", "string/rstrtod.c", "string/stdstring.c", "time/rtime.c",
                  "vfs/vfs_implementation.c")


def engine_files():
    files = glob.glob(os.path.join(CORE, "boards", "*.c")) + glob.glob(os.path.join(CORE, "input", "*.c"))
    files += [os.path.join(CORE, f.replace("/", os.sep)) for f in ENGINE_CORE]
    files += [os.path.join(LCOMM, f.replace("/", os.sep)) for f in ENGINE_LCOMMON]
    return sorted(files)


def engine_object(f):
    rel = os.path.relpath(f, HERE)                       # the tree mirrored, so names cannot collide
    obj = os.path.join(OUT, "ihu", "engine", rel[:-2] + ".o")
    os.makedirs(os.path.dirname(obj), exist_ok=True)
    return obj


def compile_all(jobs):
    """[(command, source, object)]: all of them, several at a time, if older than any source"""
    newest = max(os.path.getmtime(f) for d in ("src", "ihu") for f in glob.glob(os.path.join(HERE, d, "**", "*.*"), recursive=True)
                 if f.endswith((".h", ".py", ".spec", ".imports")))
    newest = max(newest, os.path.getmtime(os.path.join(HERE, "app.conf")), os.path.getmtime(__file__))
    todo = [j for j in jobs if not os.path.isfile(j[2]) or os.path.getmtime(j[2]) < max(newest, os.path.getmtime(j[1]))]
    print("compiling %d of %d files" % (len(todo), len(jobs)))

    def one(j):
        r = subprocess.run(j[0] + ["-c", "-o", j[2], j[1]], capture_output=True, text=True)
        return r.returncode, os.path.relpath(j[1], HERE) + "\n" + r.stderr.strip() if r.stderr.strip() else ""
    with ThreadPoolExecutor(min(8, os.cpu_count() or 4)) as pool:
        results = list(pool.map(one, todo))
    for code, text in results:
        if text:
            print(text)
    if any(code for code, _ in results):
        sys.exit("FAILED")


def engine_flags(tc):
    # the engine is compiled as for a small Unix: that is the path through it with the fewest assumptions
    return (tc.cflags + ["-I", os.path.join(HERE, "ihu", "libc"), "-I", CORE, "-I", SRC,
                         "-I", os.path.join(CORE, "drivers", "libretro"), "-I", os.path.join(LCOMM, "include"),
                         "-U_WIN32", "-U_MSC_VER", "-D__GNUC__=4", "-fsigned-char", "-fwrapv", "-fno-strict-aliasing",
                         "-D__LIBRETRO__", "-DPATH_MAX=1024", "-DFCEU_VERSION_NUMERIC=9901",
                         "-DFRONTEND_SUPPORTS_RGB565", "-D_POSIX_MONOTONIC_CLOCK"])


def program():
    out = os.path.join(OUT, "ihu")
    os.makedirs(os.path.join(out, "engine"), exist_ok=True)
    tc = toolchain.Ihu(SDK, out)
    tc.imports("coredll", [os.path.join(SDK, "spec", "coredll.spec"), os.path.join(HERE, "ihu", "coredll.spec")])
    tc.cxx_imports("qt", os.path.join(SRC, "qt.imports"))
    tc.cflags.append("-ffile-prefix-map=%s=." % HERE)      # no path of this PC in the program
    engine = engine_flags(tc)
    jobs = [(tc.cc + engine + ["-w"], f, engine_object(f)) for f in engine_files()]
    for f in ("game.c", "sound.c", "libretro_host.c"):      # the libretro world: same flags as the engine
        jobs.append((tc.cc + engine + ["-Wall"], os.path.join(SRC, f), os.path.join(out, f[:-2] + ".o")))
    for f in ("libc.c", "plat.c", "wave.c", "screen.c", "romdb.c", "padlink.c", "ihupad.c"):
        jobs.append((tc.cc + tc.cflags + ["-Wall"], os.path.join(SRC, f), os.path.join(out, f[:-2] + ".o")))
    compile_all(jobs)
    names = ['-DNES_VERSION=L"%s"' % CONF["VersionName"]]
    for f in ("main.cpp", "shell.cpp"):
        jobs.append((tc.cxx + tc.cflags + tc.cxxflags + names + ["-Wall"], os.path.join(SRC, f), os.path.join(out, f[:-4] + ".o")))
    compile_all(jobs)                                    # the two C++ files after the C ones only by habit
    return tc.link(CONF["ViewProcess"], [j[2] for j in jobs], ["coredll", "qt"])


def package():
    exe = program()
    pkg = os.path.join(OUT, "pkg")
    shutil.rmtree(pkg, ignore_errors=True)
    shutil.copytree(os.path.join(HERE, "qml"), os.path.join(pkg, "qml"))
    if os.path.isdir(os.path.join(HERE, "assets", "padlink")):     # the skin the phone draws (PadLink)
        shutil.copytree(os.path.join(HERE, "assets", "padlink"), os.path.join(pkg, "padlink"))
    shutil.copy(os.path.join(HERE, "third-party", "gamepad", "gamepad.dll"), pkg)   # the Xbox pad driver, undeclared: the unit never starts it (ihupad.c registers it)
    for f in glob.glob(os.path.join(HERE, "assets", "*.png")) + [exe, os.path.join(HERE, "LICENSE"), os.path.join(HERE, "THIRD-PARTY.md")]:
        shutil.copy(f, pkg)
    manifest.write_manifest(CONF, os.path.join(pkg, "ManifestFile.ini"))
    print("package folder %s (%d kB)" % (pkg, sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(pkg) for f in fs) // 1024))
    return pkg


def repo():
    pkg, tool = package(), [sys.executable, os.path.join(HERE, "repo-tool.py")]
    if not os.path.isfile(os.path.join(HERE, "spappstore.json")):
        subprocess.check_call(tool + ["init", HERE, "--name", "NES for Sensus"])
    subprocess.check_call(tool + ["add", HERE, pkg, "--version", CONF["VersionName"], "--summary", SUMMARY,
                                  "--author", "fceumm (libretro) / shell: Sensus homebrew", "--ihu", "3.0,3.2"])
    subprocess.check_call(tool + ["check", HERE])


def car(letters):
    pkg, out = package(), os.path.join(OUT, "car")
    lzss = os.path.join(OUT, "lzss.exe" if os.name == "nt" else "lzss")
    subprocess.check_call(toolchain.zig("cc") + ["-O2", "-w", "-o", lzss, os.path.join(HERE, "tools", "lzss.c")])
    shutil.rmtree(out, ignore_errors=True)
    subprocess.check_call([sys.executable, os.path.join(HERE, "tools", "deploy-vbf.py"), "pack", pkg, out, "--lzss", lzss,
                           "--sw-version", letters, "--app-version", CONF["VersionName"]])


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["engine"]:                                   # bring-up: objects only, no link
        out = os.path.join(OUT, "ihu")
        os.makedirs(os.path.join(out, "engine"), exist_ok=True)
        tc = toolchain.Ihu(SDK, out)
        compile_all([(tc.cc + engine_flags(tc) + ["-w"], f, engine_object(f)) for f in engine_files()])
    elif a == ["package"]: package()
    elif a == ["repo"]: repo()
    elif len(a) == 2 and a[0] == "car": car(a[1])
    else: sys.exit(__doc__)
