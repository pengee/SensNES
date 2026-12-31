/* SPDX-License-Identifier: MIT
 * The app's side of the pad: see ihupad.h. What the unit's calls and codes are was read in its usbd.dll and UsbDummyClient.dll.
 *
 * Vendored 2026-12-30 from AYastrebov/sensus-gamepad@384b8f0 (v0.1.0-alpha). One deviation, marked below:
 * upstream re-anchors every path on Gamepad's own 0x000000BF folder; we ride the driver inside this very
 * package instead, so the caller's base is used as it stands. Nothing else differs. */
#include "ihupad.h"

#define KEY L"Drivers\\USB\\LoadClients\\Default\\255_71_208\\Default\\IhuPad"     /* every device of the Xbox One pads' class */
static const PadShared *shared;
static DWORD error;

DWORD pad_error(void) { return error; }

/* deviates (see the header): "<base>" and a tail -> "<base><tail>" - the driver is ours, beside the exe */
static int gamepad_path(const wchar_t *base, const wchar_t *tail, wchar_t *path, int room)
{
  int n = ihu_wcslen(base), i, k = 0;
  if (n + ihu_wcslen(tail) + 1 > room) return 0;
  for (i = 0; i < n; i++) path[k++] = base[i];
  for (i = 0; tail[i]; i++) path[k++] = tail[i];
  path[k] = 0;
  return 1;
}

/* ---- the count of tries that did not end well: one byte in a file ---- */
enum { MOST = 3, WELL_MS = 10000 };
static wchar_t tries_file[300];
static DWORD opened_ms;
static int counting;

static int tries(void)
{
  BYTE n = 0;
  DWORD got = 0;
  HANDLE f = CreateFileW(tries_file, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (f == INVALID_HANDLE_VALUE) return 0;
  if (!ReadFile(f, &n, 1, &got, 0) || got != 1) n = 1;          /* cut off while it was written: that was a try */
  CloseHandle(f);
  return n;
}
static int count_try(BYTE n)
{
  DWORD put = 0;
  HANDLE f = CreateFileW(tries_file, GENERIC_WRITE, 0, 0, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  if (f == INVALID_HANDLE_VALUE) return 0;
  int good = WriteFile(f, &n, 1, &put, 0) && put == 1 && FlushFileBuffers(f);
  CloseHandle(f);
  return good;
}
void pad_forgive(const wchar_t *base) { if (gamepad_path(base, L"data\\pad-tries", tries_file, 300)) DeleteFileW(tries_file); }

/* A pad that was in before the unit knew of the driver belongs to the unit's dummy driver (DUM0: to DUM9:). Asked to, that lets the
 * device begin anew, and this time the unit finds ours. */
static void renew(void)
{
  static BYTE info[0x352];
  HANDLE dll = LoadLibraryW(L"coredll.dll");
  BOOL (*ioctl)(HANDLE, DWORD, const void *, DWORD, void *, DWORD, DWORD *, void *) = dll ? GetProcAddressW(dll, L"DeviceIoControl") : 0;
  for (int i = 0; ioctl && i < 10; i++) {
    wchar_t name[8];
    DWORD n = 0, yes = 1;
    wsprintfW(name, L"DUM%d:", i);
    HANDLE h = CreateFileW(name, GENERIC_READ | GENERIC_WRITE, 3, 0, OPEN_EXISTING, 0, 0);
    if (h == INVALID_HANDLE_VALUE) continue;
    if (ioctl(h, 0x22200c, 0, 0, info, sizeof info, &n, 0) && info[0x48] == 255 && info[0x49] == 71 && info[0x4a] == 208) ioctl(h, 0x222008, &yes, 4, 0, 0, &n, 0);
    CloseHandle(h);
  }
}

int pad_open(const wchar_t *base)
{
  wchar_t path[300];
  HANDLE key = 0;
  DWORD how = 0;
  error = 0;
  if (!gamepad_path(base, L"app\\gamepad.dll", path, 300) || GetFileAttributesW(path) == 0xFFFFFFFFu) return PAD_NOT_INSTALLED;
  if (!gamepad_path(base, L"data", tries_file, 300)) return PAD_NOT_INSTALLED;
  CreateDirectoryW(tries_file, 0);                         /* it is not there until Gamepad itself has run */
  if (!gamepad_path(base, L"data\\pad-tries", tries_file, 300)) return PAD_NOT_INSTALLED;
  int before = tries();
  if (before >= MOST) return PAD_STOPPED;
  if (!count_try((BYTE)(before + 1))) { error = GetLastError(); return PAD_REFUSED; }      /* no count, no try */
  opened_ms = GetTickCount();
  counting = 1;
  error = (DWORD)RegCreateKeyExW(HKEY_LOCAL_MACHINE, KEY, 0, 0, 0, 0, 0, &key, &how);
  if (error) return PAD_REFUSED;
  error = (DWORD)RegSetValueExW(key, L"Dll", 0, REG_SZ, path, (DWORD)(ihu_wcslen(path) + 1) * 2);
  RegCloseKey(key);
  if (error) return PAD_REFUSED;
  if (!shared) {
    HANDLE map = CreateFileMappingW((HANDLE)-1, 0, 4 /* PAGE_READWRITE */, 0, 4096, PAD_SHARED_NAME);
    if (map) shared = MapViewOfFile(map, 4 /* FILE_MAP_READ */, 0, 0, 4096);
    if (!shared) { error = GetLastError(); if (map) CloseHandle(map); return PAD_REFUSED; }
  }
  renew();
  return PAD_SET_UP;
}

int pad_read(PadState *state)
{
  static const PadState none;
  if (counting && GetTickCount() - opened_ms > WELL_MS) { counting = 0; DeleteFileW(tries_file); }
  for (int tries = 0; shared && tries < 100; tries++) {
    DWORD seq = shared->seq;
    __sync_synchronize();
    int in = shared->magic == PAD_SHARED_MAGIC && shared->attached;
    *state = shared->state;
    __sync_synchronize();
    if (!(seq & 1) && seq == shared->seq) { if (!in) break; return 1; }
  }
  *state = none;
  return 0;
}
