/* SPDX-License-Identifier: MIT
 * An Xbox pad for an app: the app includes ihupad.h and ihupad.c, and needs nothing else of Gamepad.
 * Vendored 2026-12-30 from AYastrebov/sensus-gamepad@384b8f0, one deviation: the driver rides inside this
 * very package (see ihupad.c); without the file there, pad_read answers 0 and the app goes on as it would. */
#pragma once
#include <ihu/ihu.h>
/* deviation: zig-windows pre-defines six of the names below as XInput constants; this enum's values are ours */
#undef PAD_A
#undef PAD_B
#undef PAD_UP
#undef PAD_DOWN
#undef PAD_LEFT
#undef PAD_RIGHT
#ifdef __cplusplus
extern "C" {
#endif
enum {
  PAD_MENU = 0x4, PAD_VIEW = 0x8, PAD_A = 0x10, PAD_B = 0x20, PAD_X = 0x40, PAD_Y = 0x80,
  PAD_UP = 0x100, PAD_DOWN = 0x200, PAD_LEFT = 0x400, PAD_RIGHT = 0x800, PAD_LB = 0x1000, PAD_RB = 0x2000, PAD_LS = 0x4000, PAD_RS = 0x8000,
  PAD_XBOX = 0x10000
};
typedef struct {
  DWORD buttons;
  short lt, rt;                 /* 0 to 1023 */
  short lx, ly, rx, ry;         /* -32768 to 32767, right and up are positive; at rest they are not quite 0 */
} PadState;

enum { PAD_SET_UP = 0, PAD_NOT_INSTALLED = 1, PAD_REFUSED = 2, PAD_STOPPED = 3 };
/* Once, at the start. base: the app's folder on the unit, "\HDD3\Qt\0x000000BB\" (tile_base() of the kit). Tells the unit of the driver
 * and gives it a pad that is in already. May take some milliseconds.
 *
 * The driver runs in the unit's kernel. Should it ever take the unit down, the unit starts again, opens its last apps, and with the pad still
 * in that could go round for ever. So each try is counted on the disk first (data\pad-tries of Gamepad, one count for all apps), and
 * pad_read takes the count away once 10 s have passed well: call it regularly. After three tries that did not get there the answer is
 * PAD_STOPPED, and nothing is touched until the person asks for it in Gamepad ("Try again": pad_forgive). */
int pad_open(const wchar_t *base);
void pad_forgive(const wchar_t *base);    /* only for a person's own tap */
/* As often as you like: 1 and the state, or 0 and all zero (no driver, no pad). */
int pad_read(PadState *state);
DWORD pad_error(void);          /* the unit's error code after PAD_REFUSED */

/* The page of shared memory that the driver writes (driver/src/shared.rs has the same). Only for ihupad.c and tests. */
#define PAD_SHARED_NAME L"IhuPad"
#define PAD_SHARED_MAGIC 0x32444150u       /* "PAD2": another layout gets another number, and an old app then sees no pad */
typedef struct {
  volatile DWORD magic, seq;               /* seq is odd while the driver writes */
  volatile DWORD attached, packets, errors, last_error;
  PadState state;
} PadShared;
#ifdef __cplusplus
}
#endif
