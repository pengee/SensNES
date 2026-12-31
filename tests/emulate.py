#!/usr/bin/env python3
"""Runs build/pkg/SensNES.exe, the very file for the unit, in an ARM emulator and plays a little.

  python tests/emulate.py [folder for pictures]      needs: pip install unicorn pillow

On the processor of an IHU 3.0; with CPU=A15 in the environment on that of a 3.2.

Windows CE, Qt, OpenGL ES and the HMI are stand-ins written here, so this shows that the program and the engine in it
work, not that the unit accepts them. Time is made up: Sleep moves the clock.
The game is roms/sensustest.nes (make it first with tools/make-testrom.py), staged on a fake stick at \\UH1."""
import fnmatch
import json
import os
import shutil
import struct
import sys
import time
import wave

from PIL import Image
from unicorn import Uc, UcError, UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_THUMB
from unicorn.arm_const import *

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(HERE, "build", "pkg")
CPU = os.environ.get("CPU", "A9")                        # A9: the processor of an IHU 3.0; A15: of a 3.2
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "build", "emulate-" + CPU)
UNIT = os.path.join(OUT, "unit")
APP = "\\HDD3\\Qt\\0x000000d1\\app\\"
STUBS, HEAP, HEAP_SIZE, STACKS, BACK = 0x70000000, 0x20000000, 0x04000000, 0x60000000, 0x700FFF00
R = [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3]

shutil.rmtree(UNIT, ignore_errors=True)
os.makedirs(os.path.join(UNIT, "HDD3", "Qt", "0x000000d1", "data"))
shutil.copytree(PKG, os.path.join(UNIT, "HDD3", "Qt", "0x000000d1", "app"))
os.makedirs(os.path.join(UNIT, "UH1"))
shutil.copy(os.path.join(HERE, "roms", "sensustest.nes"), os.path.join(UNIT, "UH1", "sensustest.nes"))

uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
uc.ctl_set_cpu_model({"A9": UC_CPU_ARM_CORTEX_A9, "A15": UC_CPU_ARM_CORTEX_A15}[CPU])
uc.reg_write(UC_ARM_REG_C1_C0_2, uc.reg_read(UC_ARM_REG_C1_C0_2) | (0xF << 20))
uc.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
u32 = lambda a: struct.unpack("<I", uc.mem_read(a, 4))[0]
i32 = lambda a: struct.unpack("<i", uc.mem_read(a, 4))[0]
w32 = lambda a, *v: uc.mem_write(a, struct.pack("<%dI" % len(v), *[x & 0xFFFFFFFF for x in v]))


def cstr(a):
    b = b""
    while b"\0" not in b:
        b += bytes(uc.mem_read(a + len(b), 16))
    return b[:b.index(b"\0")].decode("latin-1")


def wstr(a, n=None):
    out = ""
    while n is None or len(out) < n:
        c = struct.unpack("<H", uc.mem_read(a + 2 * len(out), 2))[0]
        if n is None and not c:
            break
        out += chr(c)
    return out


# ---- memory ----
uc.mem_map(HEAP, HEAP_SIZE)
uc.mem_map(STUBS, 0x100000)
uc.mem_map(STACKS, 0x1000000)
heap_at, sizes, spare, heap_top = HEAP, {}, {}, 0


def alloc(n):
    global heap_at
    n = max(8, (n + 7) & ~7)
    if spare.get(n):
        a = spare[n].pop()
        uc.mem_write(a, b"\0" * n)
    else:
        a, heap_at = heap_at, heap_at + n
        assert heap_at < HEAP + HEAP_SIZE, "out of memory"
    sizes[a] = n
    return a


# ---- the program ----
exe = open(os.path.join(PKG, "SensNES.exe"), "rb").read()
pe = struct.unpack_from("<I", exe, 0x3C)[0]
opt = pe + 24
entry, base = struct.unpack_from("<I", exe, opt + 16)[0], struct.unpack_from("<I", exe, opt + 28)[0]
size = (struct.unpack_from("<I", exe, opt + 56)[0] + 0xFFF) & ~0xFFF
uc.mem_map(base, size)
for i in range(struct.unpack_from("<H", exe, pe + 6)[0]):
    vs, va, rs, ro = struct.unpack_from("<4I", exe, opt + struct.unpack_from("<H", exe, pe + 20)[0] + 40 * i + 8)
    uc.mem_write(base + va, exe[ro:ro + min(rs, vs)])
names, by_name = [], {}


def stub(name):
    if name not in by_name:
        by_name[name] = STUBS + 4 * len(names)
        uc.mem_write(by_name[name], b"\x70\x47\x00\xbf")      # bx lr
        names.append(name)
    return by_name[name] | 1


o = base + struct.unpack_from("<I", exe, opt + 104)[0]
while u32(o + 12):
    ilt, iat, k = base + (u32(o) or u32(o + 16)), base + u32(o + 16), 0
    while u32(ilt + 4 * k):
        n = cstr(base + u32(ilt + 4 * k) + 2)
        w32(iat + 4 * k, alloc(32) if n.startswith("?staticMetaObject") else stub(n))
        k += 1
    o += 20

# ---- threads: one runs until it sleeps ----
now, events, stop = 1000, [], None
threads, current = [], None


next_stack = 0


class Thread:
    def __init__(self, fn, arg, name):
        # every thread, the GUI included, gets its own 2 MB: counting `threads` alone let the GUI's
        # meta-call frames land on a sleeping worker's live one - log_thread once called
        # FindFirstFileW with a place state for its L"\\UH*" pattern
        global next_stack
        next_stack += 1
        self.name, self.wake, self.top = name, now, STACKS + 0x200000 * next_stack - 64
        for r in R:
            uc.reg_write(r, 0)
        uc.reg_write(R[0], arg)
        uc.reg_write(UC_ARM_REG_SP, self.top)
        uc.reg_write(UC_ARM_REG_LR, BACK | 1)
        uc.reg_write(UC_ARM_REG_PC, fn)
        self.ctx, self.pc = uc.context_save(), fn


def run(t):
    global current, stop
    current, stop = t, None
    uc.context_restore(t.ctx)
    try:
        uc.emu_start(t.pc, BACK)
    except UcError as e:
        pc, lr, sp = (uc.reg_read(r) for r in (UC_ARM_REG_PC, UC_ARM_REG_LR, UC_ARM_REG_SP))
        print("CRASH in", t.name, e, "pc %x lr %x sp %x" % (pc, lr, sp),
              ("stub " + names[(pc - STUBS) // 4]) if STUBS <= pc < STUBS + 0xEFFF else "")
        raise
    if stop is None:
        t.wake = float("inf")                                 # it returned
        return "ended"
    t.pc = uc.reg_read(UC_ARM_REG_LR)
    t.ctx = uc.context_save()
    return stop


def pause(why, until):
    global stop
    stop = why
    current.wake = until
    uc.emu_stop()


def call(fn, *args):
    """calls a function of the program on the GUI thread, which waits in exec()"""
    global stop
    uc.context_restore(gui.ctx)
    for r, v in zip(R, args):
        uc.reg_write(r, v & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_LR, BACK | 1)
    uc.emu_start(fn, BACK)
    return uc.reg_read(R[0])


# ---- the stand-ins ----
files, next_handle = {}, 100
props, links, timers, full_asked, drawn, updates = {}, {}, {}, [], {}, 0
stick_gone = [False]                                       # flip it to pull the USB stick while the app runs
layout = (0, 0, 0, 0, 0, 0, 0)
sound, sound_end = bytearray(), 0
gl_calls, log = {}, []

# ---- the network: ws2.dll and fwpuclnt.dll for padlink.c (PadLink), the phone as a scripted queue ----
Net = {"adapters": False, "accept": False, "q": bytearray(), "sent": bytearray(), "error": 0, "dial": ""}

# the gamepad's shared page (ihupad.c): one 4k block the driver writes and every app reads
Pad = {"mem": 0, "seq": 0}


def gp_state(attached, buttons):
    m = Pad["mem"]
    assert m, "the app never made the shared page: pad_open did not get far"
    Pad["seq"] += 2                                          # even when still: pad_read trusts a stable even seq
    uc.mem_write(m, struct.pack("<6I", 0x32444150, Pad["seq"], attached, 0, 0, 0) +
                 struct.pack("<I6h", buttons, 0, 0, 0, 0, 0, 0))


def net_frame(mt, payload=b""):
    Net["q"] += struct.pack("<HH", mt, len(payload)) + payload


def net_input(buttons=0, seq=0, pad=True):
    net_frame(34, struct.pack("<I4hHBB", buttons, 0, 0, 0, 0, seq & 0xFFFF, 1 if pad else 0, 0))


def frames_of(b):
    out, at = [], 0
    while at + 4 <= len(b):
        mt, ln = struct.unpack_from("<HH", b, at)
        if len(b) < at + 4 + ln:
            break
        out.append((mt, b[at + 4:at + 4 + ln]))
        at += 4 + ln
    return out


def real(path):
    return os.path.join(UNIT, *[p for p in path.split("\\") if p])


def arg(i):
    return uc.reg_read(R[i]) if i < 4 else u32(uc.reg_read(UC_ARM_REG_SP) + 4 * (i - 4))


def handle(v):
    global next_handle
    next_handle += 4
    files[next_handle] = v
    return next_handle


def variant(a):
    kind, v = u32(a), u32(a + 4)
    return v - (1 << 32) if kind == 1 and v >> 31 else v if kind == 1 else wstr(u32(v))


def fill_find(h, dst):
    """WIN32_FIND_DATAW of ce.h: attrs, three filetimes, two size words, an OID, a name of 260"""
    folder, found, idx = files[h]
    if idx >= len(found): return 0
    files[h][2] = idx + 1
    name = found[idx]
    path = os.path.join(folder, name)
    d = os.path.isdir(path)
    size = 0 if d else os.path.getsize(path)
    w32(dst, 0x10 if d else 0x80, 0, 0, 0, 0, 0, 0, size >> 16, size & 0xFFFF, 0)
    uc.mem_write(dst + 40, name.encode("utf-16le") + b"\0\0")
    return 1


def on_call(_uc, at, _size, _):
    global sound_end, updates
    n = names[(at - STUBS) // 4]
    r = 0
    if n == "LocalAlloc": r = alloc(arg(1))
    elif n == "LocalFree":
        spare.setdefault(sizes.pop(arg(0)), []).append(arg(0))
    elif n == "GetTickCount": r = int(now)
    elif n == "Sleep": return pause("sleep", now + max(1, arg(0)))
    elif n == "OutputDebugStringW": log.append((now, wstr(arg(0)).rstrip()))
    elif n == "GetModuleFileNameW":
        t = APP + "SensNES.exe"
        uc.mem_write(arg(1), t.encode("utf-16le") + b"\0\0"); r = len(t)
    elif n == "CreateFileW":
        raw = wstr(arg(0))
        if stick_gone[0] and raw.upper().startswith("\\UH"): r = 0xFFFFFFFF   # the stick is out
        else:
            path, w = real(raw), arg(1) & 0x40000000
            how = arg(4)
            try: r = handle(open(path, ("ab" if how == 4 else "r+b" if how == 3 else "wb") if w else "rb"))
            except OSError: r = 0xFFFFFFFF
    elif n == "ReadFile":
        d = files[arg(0)].read(arg(2)); uc.mem_write(arg(1), d); w32(arg(3), len(d)); r = 1
    elif n == "WriteFile": files[arg(0)].write(bytes(uc.mem_read(arg(1), arg(2)))); w32(arg(3), arg(2)); r = 1
    elif n == "SetFilePointer":
        d = arg(1) - (1 << 32) if arg(1) >> 31 else arg(1)
        files[arg(0)].seek(d, arg(3)); r = files[arg(0)].tell()
    elif n == "GetFileSize": r = os.fstat(files[arg(0)].fileno()).st_size
    elif n == "FlushFileBuffers": files[arg(0)].flush(); r = 1
    elif n == "CloseHandle":
        f = files.pop(arg(0), None); r = 1
        if hasattr(f, "close"): f.close()
    elif n == "DeleteFileW":
        try: os.remove(real(wstr(arg(0)))); r = 1
        except OSError: pass
    elif n == "MoveFileW":
        a, b = real(wstr(arg(0))), real(wstr(arg(1)))
        if os.path.exists(a) and not os.path.exists(b): os.rename(a, b); r = 1
    elif n == "CreateDirectoryW":
        try: os.mkdir(real(wstr(arg(0)))); r = 1
        except OSError: pass
    elif n == "GetFileAttributesW":
        path = real(wstr(arg(0))); r = 0x10 if os.path.isdir(path) else 0x80 if os.path.exists(path) else 0xFFFFFFFF
    elif n == "RegCreateKeyExW": w32(arg(7), 0x51E7); r = 0     # the LoadClients key: accepted; its contents never come back here
    elif n in ("RegSetValueExW", "RegCloseKey"): r = 0
    elif n == "CreateFileMappingW":
        if not Pad["mem"]: Pad["mem"] = alloc(4096)
        r = 0x4AD0
    elif n == "MapViewOfFile": r = Pad["mem"]
    elif n == "FindFirstFileW":
        folder, _, leaf = real(wstr(arg(0))).rpartition(os.sep)
        try: found = [e for e in sorted(os.listdir(folder)) if fnmatch.fnmatch(e.lower(), leaf.lower())]
        except OSError: found = []
        h = handle([folder, found, 0])
        if fill_find(h, arg(1)): r = h                     # returns the handle, not the fill: Win32's odd contract
        else: files.pop(h, None); r = 0xFFFFFFFF
    elif n == "FindNextFileW": r = fill_find(arg(0), arg(1))
    elif n == "FindClose": files.pop(arg(0), None); r = 1
    elif n == "GetSystemTime": uc.mem_write(arg(0), struct.pack("<8H", 2026, 12, 6, 26, 9, 5, 7, 0))
    elif n == "CreateMutexW": r = handle(None)
    elif n == "WaitForSingleObject": r = 0                 # only for mutexes, which a thread here never has to wait for
    elif n == "ReleaseMutex": r = 1
    elif n == "wsprintfW":
        f, k, out = wstr(arg(1)), 2, ""
        parts = f.split("%s"); out = parts[0]
        for p in parts[1:]: out += wstr(arg(k)) + p; k += 1
        uc.mem_write(arg(0), out.encode("utf-16le") + b"\0\0"); r = len(out)
    elif n == "CreateThread":
        events.append((now, "thread", arg(2), arg(3), arg(1))); r = handle(None)
    elif n == "LoadLibraryW": r = handle(wstr(arg(0)))
    elif n == "GetProcAddressW": r = stub(wstr(arg(1)))
    # ws2.dll + fwpuclnt.dll for padlink.c: the phone is the scripted queue Net["q"]
    elif n == "WSAStartup": r = 0
    elif n == "WSAGetLastError": r = Net["error"]
    elif n == "socket": r = 0x900
    elif n == "closesocket": r = 0
    elif n == "ioctlsocket": r = 0
    elif n == "setsockopt": r = 0
    elif n == "connect":
        Net["dial"] = ".".join(str(b) for b in bytes(uc.mem_read(arg(1) + 4, 4)))   # who it reaches for
        if Net["accept"]: Net["error"] = 10035; r = -1          # under way: the connect then asks getsockopt
        else: Net["error"] = 10061; r = -1                      # refused: nothing waits on 47388
    elif n == "getsockopt": w32(arg(3), 0); r = 0               # SO_ERROR: it came off well
    elif n == "select":                                         # select(nfds, read, write, except, timeout): read is arg 1, write arg 2
        if arg(2): r = 1                                        # a writer always may: the socket buffer here is endless
        elif arg(1):
            if Net["q"]: r = 1                                  # only the script can hand bytes
            elif arg(4) and (u32(arg(4)) or u32(arg(4) + 4)):
                return pause("sleep", now + u32(arg(4)) * 1000 + u32(arg(4) + 4) // 1000)
            else: r = 0
        else: r = 0
    elif n == "recv":
        if Net["q"]:
            k = min(arg(2), len(Net["q"])); d = bytes(Net["q"][:k]); del Net["q"][:k]
            uc.mem_write(arg(1), d); r = k
        else: Net["error"] = 10035; r = -1
    elif n == "send": Net["sent"] += bytes(uc.mem_read(arg(1), arg(2))); r = arg(2)
    elif n == "GetAdaptersInfo":
        if Net["adapters"]:
            a = arg(0)
            w32(a, 0)                                           # next: none - one network, the hotspot
            uc.mem_write(a + 0x1B0, b"10.42.0.161\0")           # the unit's own address (narrow, as CE hands it here)
            uc.mem_write(a + 0x1D8, b"10.42.0.1\0")             # the gateway: the phone
            r = 0
        else: r = 1
    elif n == "FwpmEngineOpen0": w32(arg(4), 0xF00D); r = 0
    elif n in ("FwpmEngineClose0", "FwpmSubLayerAdd0"): r = 0
    elif n == "FwpmFilterAdd0": w32(arg(3), 1); r = 0
    # QtVictoriaIF: an answering unit, just enough for the leave: the game is told to open on device 5
    elif n.startswith("?GetInstance@QVICIF"): r = 0x03000000
    elif n == "?SetOnEventCallback@QVICIFResourceStat@@QAA_NPAVAbstractQVICIFResourceStatCallBack@@@Z": r = 1
    elif n.startswith("?RequestAudioOutputEntertainment@") or n.startswith("?ReportStoppedOutEntertainment@"): r = 1
    elif n.startswith("?GetWaveDeviceId@"): w32(arg(2), 5); r = 1
    elif n.startswith("?RequestSetMuteStatus@"): r = 1
    # Qt
    elif n == "?fromWCharArray@QString@@SA?AV1@PBGH@Z":
        t = wstr(arg(1), arg(2)); a = alloc(2 * len(t) + 2); uc.mem_write(a, t.encode("utf-16le") + b"\0\0"); w32(arg(0), a); r = arg(0)
    elif n.startswith("?fromLocalFile"): w32(arg(0), u32(arg(1))); r = arg(0)
    elif n.startswith("?setSource"): props["source"] = wstr(u32(arg(1)))
    elif n == "??0QVariant@@QAA@H@Z": w32(arg(0), 1, arg(1)); r = arg(0)
    elif n == "??0QVariant@@QAA@ABVQString@@@Z": s = alloc(4); w32(s, u32(arg(1))); w32(arg(0), 2, s); r = arg(0)
    elif n.startswith("?setProperty"): props[cstr(arg(1))] = variant(arg(2)); r = 1
    elif n.startswith("?rootObject"): r = 0x7000F000
    elif n.startswith("?connect@"): links[cstr(arg(2))[1:]] = (arg(3), cstr(arg(4))[1:], arg(5)); w32(arg(0), 1); r = arg(0)
    elif n.startswith("?startTimer"): timers[len(timers) + 1] = [arg(1), now + arg(1), arg(0)]; r = len(timers)
    elif n.startswith("?killTimer"): timers[arg(1)][1] = float("inf")
    elif n.startswith("?timerId"): r = u32(arg(0))
    elif n.startswith("?update@"): updates += 1
    elif n.startswith("?exec@"): return pause("exec", float("inf"))
    elif n == "?getWidgetAttribute@QIVIBuiltInSystemUI@@QBA?AUSystemUI_LayoutInfo@@XZ": w32(arg(1), *layout); r = arg(1)
    elif n.startswith("?requestFullScreenView"): full_asked.append(now)
    elif n.startswith("?requestGetStartUp"): w32(arg(1), 0, 0, 0, 0); r = arg(1)
    elif n.startswith("??0"): r = arg(0)
    # OpenGL ES
    elif n.startswith("gl"):
        gl_calls[n] = gl_calls.get(n, 0) + 1
        if n in ("glGetShaderiv", "glGetProgramiv"): w32(arg(2), 1)
        elif n == "glGetIntegerv": w32(arg(1), *((0, 0, 768, 1024) if arg(0) == 0x0BA2 else (4,) if arg(0) == 0x0CF5 else (7,)))
        elif n == "glGetVertexAttribiv": w32(arg(2), 0)
        elif n in ("glCreateShader", "glCreateProgram"): r = 5
        elif n == "glTexSubImage2D": drawn["picture"] = arg(8)
        elif n == "glViewport": drawn["last"] = tuple(arg(i) for i in range(4))
        elif n == "glDrawArrays": drawn["at"] = drawn["last"]
        elif n == "glUniform2fv": drawn["scale"] = struct.unpack("<2f", uc.mem_read(arg(2), 8))
    # sound
    elif n == "waveOutWrite":
        a, length = u32(arg(1)), u32(arg(1) + 4)
        sound.extend(uc.mem_read(a, length))
        sound_end = max(sound_end, now) + length / 4 / 22050 * 1000
        events.append((sound_end, "played", arg(1) + 16))
    elif n == "waveOutOpen":                             # the unit is only known to take the rate SensusDoom proved
        w32(arg(0), 77); r = 0 if u32(arg(2) + 4) == 22050 else 4
    uc.reg_write(R[0], r & 0xFFFFFFFF)


uc.hook_add(UC_HOOK_CODE, on_call, begin=STUBS, end=STUBS + 0xEFFF)


# ---- Qt's side of the signals: the slot is found by name in the program's hand-written meta-object, as Qt does it ----
def slot_id(receiver, name):
    meta = call(u32(u32(receiver)), receiver)
    strings, data = u32(meta + 4), u32(meta + 8)
    text = lambda i: bytes(uc.mem_read(strings + 16 * i + i32(strings + 16 * i + 12), i32(strings + 16 * i + 4))).decode()
    count, at = u32(data + 16), u32(data + 20)
    for i in range(count):
        if text(u32(data + 4 * (at + 5 * i))) + "()" == name:
            return i, u32(meta + 12)
    raise SystemExit("no slot " + name + " among " + str([text(i) for i in range(11)]))


ids = {}


def emit(signal, *values):
    receiver, slot, _how = links[signal]
    if signal not in ids:
        ids[signal] = slot_id(receiver, slot)
    a = SCRATCH
    w32(a, 0, *[a + 64 + 4 * i for i in range(len(values))])
    if values:
        w32(a + 64, *values)
    call(ids[signal][1], receiver, 0, ids[signal][0], a)


def frame():
    emit("afterRendering()")
    emit("frameSwapped()")


def advance(ms):
    """lets the unit run for this long"""
    global now, updates
    end = now + ms
    while now < end:
        for e in sorted(e for e in events if e[0] <= now):
            events.remove(e)
            if e[1] == "thread": threads.append(Thread(e[2], e[3], "thread %d (stack %d)" % (len(threads), e[4])))
            else: w32(e[2], u32(e[2]) | 1)
        for t in list(threads):
            if t.wake <= now:
                run(t)
        for i, t in list(timers.items()):
            if t[1] <= now:
                t[1] = now + t[0]
                w32(SCRATCH + 128, i)
                call(u32(u32(t[2]) + 4 * TIMER_EVENT), t[2], SCRATCH + 128)
        if updates:
            updates = 0
            frame()
        now = min([end] + [t.wake for t in threads if t.wake > now] + [t[1] for t in timers.values() if t[1] > now] + [e[0] for e in events if e[0] > now])


def key(code, ms=120):
    emit("gameKey(int,int)", code, 1)
    advance(ms)
    emit("gameKey(int,int)", code, 0)
    advance(120)


pictures = {}


def shot(name):
    b = bytes(uc.mem_read(drawn["picture"], 256 * 240 * 4))
    print("           raw first words: %s" % b[:16].hex())
    im = Image.frombuffer("RGB", (256, 240), b, "raw", "BGRX", 0, 1)
    im.save(os.path.join(OUT, name + ".png"))
    pictures[name] = b
    print("%-12s %3d colours, drawn at %s" % (name, len(im.getcolors(70000)), drawn["at"]))


def colour(b):
    """the mean colour of a picture, as (r, g, b)"""
    return Image.frombuffer("RGB", (256, 240), b, "raw", "BGRX", 0, 1).resize((1, 1)).getpixel((0, 0))


def place(state):
    global layout
    layout = {2: (0, 0, 0, 0, 0, 0, 2), 3: (8, 320, 748, 576, 8, 499, 3), 4: (10, 56, 748, 856, 10, 56, 4)}[state]
    emit("notifyWillSetWidgetState()")
    emit("notifyDidSetWidgetState()")


B, SELECT, START, UP, DOWN, LEFT, RIGHT, A = 0, 2, 3, 4, 5, 6, 7, 8      # plat.h PAD_* = libretro ids
CMD_MENU, CMD_RESET, CMD_SAVE, CMD_LOAD = 1, 2, 3, 4
TIMER_EVENT = 6                                               # its place in QObject's vtable: metaObject, qt_metacast, qt_metacall, destructor, event, eventFilter, this
SCRATCH = alloc(256)
fails = []


def check(what, ok):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        fails.append(what)


started = time.time()
layout = (8, 320, 748, 576, 8, 499, 3)
cmd = alloc(256)
uc.mem_write(cmd, '0x00000004 0x000000d1 "" "" 0:3:1:0:0x0a:2'.encode("utf-16le") + b"\0\0")
gui = Thread(base + entry, 1, "GUI")
uc.context_restore(gui.ctx)
uc.reg_write(R[2], cmd)
gui.ctx = uc.context_save()
check("start-up reaches the event loop", run(gui) == "exec")
try:
    advance(1500)
    check("the stick is read: %s" % props.get("romList"), "sensustest.nes" in (props.get("romList") or ""))
    check("it asks for full screen by itself, once", len(full_asked) == 1)
    emit("fullScreenAsked()")
    check("and again at a tap", len(full_asked) == 2)
    place(4)
    advance(300)
    emit("boot(int)", 0)
    advance(1500)
    check("the game is playing", props.get("playing") == 1)
    check("the 256:240 picture sits at the top with room for the pad",
          drawn["at"] == (66, 1024 - 56 - 596, 635, 596))
    shot("2-red")
    r = colour(pictures["2-red"])
    check("the program's own code is on the screen: red", r[0] > 150 and r[1] < 90)
    s16 = struct.unpack("<%dh" % (len(sound) // 2), bytes(sound))
    peak = max((max(v, -v - 1) for v in s16), default=0)         # the ROM's 440 Hz tone: bytes alone can be silence
    check("the sound path moves sound: peak %d" % peak, len(sound) > 4000 and peak > 1000)
    key(START); advance(600); shot("3-white")
    c = colour(pictures["3-white"])
    check("START brings white", min(c) > 190)
    emit("cmd(int)", CMD_SAVE)                                  # save state, slot 1
    advance(400)
    sss = [os.path.join(r, f) for r, _, fs in os.walk(os.path.join(UNIT, "HDD3")) for f in fs if f.endswith(".ss")]
    check("a save state lands in data: %s" % [os.path.basename(s) for s in sss], len(sss) == 1 and os.path.getsize(sss[0]) > 1000)
    key(START); advance(600); shot("4-red")
    r = colour(pictures["4-red"])
    check("START again brings red", r[0] > 150 and r[1] < 90)
    emit("cmd(int)", CMD_LOAD)
    advance(600); shot("5-loaded")
    c = colour(pictures["5-loaded"])
    check("loading the state brings white back", min(c) > 190)
    place(3)
    advance(200); shot("6-a"); advance(1500); shot("7-b")
    check("a game that is played waits on the home screen", pictures["6-a"] == pictures["7-b"])
    check("made small, it stays small", len(full_asked) == 2)
    advance(3000)                                           # the slow engine takes its time reaching the halt and saving
    svs = [os.path.join(r, f) for r, _, fs in os.walk(os.path.join(UNIT, "HDD3")) for f in fs if f.endswith(".sav")]
    check("the battery is kept: %s" % [os.path.basename(s) for s in svs], len(svs) == 1 and open(svs[0], "rb").read(1) == b"\x01")
    place(4); advance(300)
    key(START); advance(600); shot("8-goes-on")
    r = colour(pictures["8-goes-on"])
    check("and goes on in full screen", pictures["8-goes-on"] != pictures["7-b"] and r[0] > 150 and r[1] < 90)
    # ---- the Xbox pad on the USB socket (sensus-gamepad driver, read through the shared page) ----
    gp_state(1, 0)                                             # a pad is in, nothing held
    advance(400)
    check("the gamepad announces itself: %s" % props.get("notice"),
          "attached" in (props.get("notice") or "") and props.get("padActive") == 1)
    gp_state(1, 0x4)                                           # PAD_MENU -> START, like RetroArch maps
    advance(300)
    gp_state(1, 0)
    advance(500)
    shot("8p-pad-start")
    c = colour(pictures["8p-pad-start"])
    check("the gamepad's Menu starts like START", min(c) > 190)
    gp_state(1, 0x4)
    advance(300)
    gp_state(1, 0)
    advance(500)
    shot("8q-pad-again")
    r = colour(pictures["8q-pad-again"])
    check("and again brings red back, the very wire path as the phone", r[0] > 150 and r[1] < 90)
    gp_state(0, 0)                                             # the pad walks away mid-nothing: clean release
    advance(400)
    check("a gamepad unplugged says so and gives the screen pad back: %s" % props.get("notice"),
          props.get("padActive") == 0 and "gone" in (props.get("notice") or ""))
    # ---- the phone controller (PadLink): handshake, skin, presses over the wire, and going away ----
    # a stated address on the stick wins, for networks where the phone is no gateway (third hotspot box)
    os.makedirs(os.path.join(UNIT, "UH0"), exist_ok=True)
    open(os.path.join(UNIT, "UH0", "PadLink-server.txt"), "w", newline="").write("192.168.9.77\r\n")
    advance(3400)
    check("a server named on the stick is dialed by name: %s" % Net["dial"], Net["dial"] == "192.168.9.77")
    os.remove(os.path.join(UNIT, "UH0", "PadLink-server.txt"))
    png = open(os.path.join(PKG, "padlink", "nes.png"), "rb").read()
    net_frame(32, b'{"proto":1,"phone":"Test Phone"}')           # the phone is there, on its own hotspot
    net_frame(33, b"\0" * 16)                                    # and it has no skin cached yet
    Net["adapters"] = True
    Net["accept"] = True
    advance(3400)                                                # the dial, the welcome, the skin
    check("without the stick the gateway is the phone again: %s" % Net["dial"], Net["dial"] == "10.42.0.1")
    f = frames_of(bytes(Net["sent"]))
    j = json.loads(f[0][1])
    check("it introduces itself: %s" % j, f[0][0] == 1 and j["app"] == "SensNES" and j["console"] == "nes")
    check("it offers the skin", all(t in [x for x, _ in f] for t in (2, 6, 5)))
    chunks = b"".join(p for t, p in f if t == 3)
    check("the whole picture arrives intact: %d bytes" % len(chunks), chunks == png)
    net_input(1 << START, 1)                                     # a thumb presses START on the phone
    advance(300)
    net_input(0, 2)                                              # the first report: now it is the controller
    advance(800)
    check("the phone controller is live: %s" % props.get("notice"),
          props.get("padActive") == 1 and "connected" in (props.get("notice") or ""))
    shot("9-pad-white")
    c = colour(pictures["9-pad-white"])
    check("START over the wire brings white", min(c) > 190)
    net_input(1 << START, 3)
    advance(300)
    net_input(0, 4)
    advance(800)
    shot("10-pad-red")
    r = colour(pictures["10-pad-red"])
    check("and START again brings red back", r[0] > 150 and r[1] < 90)
    Net["accept"] = False                                        # the phone wanders off: silence now
    advance(7000)
    check("six seconds of quiet: the controller is gone and the unit says so: %s" % props.get("notice"),
          props.get("padActive") == 0 and "gone" in (props.get("notice") or ""))
    emit("cmd(int)", CMD_MENU)
    advance(400)
    check("MENU brings the list back", props.get("playing") == 0)
    draws = gl_calls.get("glDrawArrays", 0)
    advance(800)
    check("the last picture does not sit over the list", gl_calls.get("glDrawArrays", 0) == draws)
    emit("boot(int)", 0)
    advance(1500)
    check("the list can start a game once more", props.get("playing") == 1)
    stick_gone[0] = True
    advance(5500)                                          # the watch misses twice, four seconds apart
    check("a stick pulled mid-game says so and brings the list back: %s" % props.get("notice"),
          props.get("playing") == 0 and "removed" in (props.get("notice") or ""))
    check("nothing has failed", not props.get("problem"))
    own, shared = (open(os.path.join(UNIT, "HDD3", *p), newline="").read() for p in (("Qt", "0x000000d1", "data", "view.log"), ("homebrew", "logs", "SensNES", "view.log")))
    check("the log is in the folder all apps share too", shared.startswith("==== SensNES view, 2026-12-26 09:05:07 UTC") and shared.split("\r\n", 1)[1] == own and "core is up" in own)
except (UcError, KeyError, IndexError, ValueError) as e:
    fails.append(repr(e))
for t, s in log:
    print("%7d %s" % (t, s))
with wave.open(os.path.join(OUT, "sound.wav"), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(22050); w.writeframes(bytes(sound))
print("memory %d kB, %d pictures drawn, %d s of the unit in %.0f s" % ((heap_at - HEAP) // 1024, gl_calls.get("glDrawArrays", 0), now // 1000, time.time() - started))
sys.exit("FAILED: %s" % fails if fails else 0)
