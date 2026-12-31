/* shell.cpp - the app's dealings with the unit's HMI: where on the screen it may draw, and when. Also what goes
 * between the QML and the game: pad bits, commands, the game list, the place of the picture, and texts.
 *
 * From Homebrew (SPAppstore), view/shell.cpp, where it runs on a car. The sequence follows sls13n's sensus-sdk.
 *
 * Built with ihu/toolchain.py and no Qt headers, so the object that receives Qt signals has its
 * meta-object written out by hand below (what moc would generate for a class with nine slots). */
#include "view.h"
#include "padlink.h"
#include "ihupad.h"

/* ---- meta-object of NesShell ------------------------------------------------ */

static const struct {
  QByteArrayData data[11];
  char chars[74];                                          /* the strings above, plus the implicit terminator */
} shell_strings = {
  { /* offset = where the text starts, counted from its own entry */
    { -1, 8, 0, 11 * 16 - 0 * 16 + 0 },      /* 0 "NesShell" */
    { -1, 6, 0, 11 * 16 - 1 * 16 + 9 },      /* 1 "onWill" */
    { -1, 0, 0, 11 * 16 - 2 * 16 + 16 },      /* 2 "" */
    { -1, 5, 0, 11 * 16 - 3 * 16 + 17 },      /* 3 "onDid" */
    { -1, 7, 0, 11 * 16 - 4 * 16 + 23 },      /* 4 "onFrame" */
    { -1, 6, 0, 11 * 16 - 5 * 16 + 31 },      /* 5 "onFull" */
    { -1, 5, 0, 11 * 16 - 6 * 16 + 38 },      /* 6 "onKey" */
    { -1, 6, 0, 11 * 16 - 7 * 16 + 44 },      /* 7 "onBoot" */
    { -1, 5, 0, 11 * 16 - 8 * 16 + 51 },      /* 8 "onCmd" */
    { -1, 8, 0, 11 * 16 - 9 * 16 + 57 },      /* 9 "onRescan" */
    { -1, 6, 0, 11 * 16 - 10 * 16 + 66 },      /* 10 "onDraw" */
  },
  "NesShell\0onWill\0\0onDid\0onFrame\0onFull\0onKey\0onBoot\0onCmd\0onRescan\0onDraw\0"
};

static const unsigned shell_data[] = {
  7,        /* revision */
  0,        /* class name */
  0, 0,     /* class info */
  9, 14,    /* methods: count, offset */
  0, 0,     /* properties */
  0, 0,     /* enums */
  0, 0,     /* constructors */
  0,        /* flags */
  0,        /* signal count */
  /* slots: name, argc, parameters, tag, flags (public slot) */
  1, 0, 59, 2, 0x0a,
  3, 0, 60, 2, 0x0a,
  4, 0, 61, 2, 0x0a,
  5, 0, 62, 2, 0x0a,
  6, 0, 63, 2, 0x0a,
  7, 0, 64, 2, 0x0a,
  8, 0, 65, 2, 0x0a,
  9, 0, 66, 2, 0x0a,
  10, 0, 67, 2, 0x0a,
  /* parameters: return type only (QMetaType::Void) */
  43, 43, 43, 43, 43, 43, 43, 43, 43,
  0
};

class NesShell;
static void shell_static_metacall(QObject *o, QMetaObject::Call c, int id, void **a);
static QMetaObject shell_meta = { { 0 /* QObject's, set at start */, &shell_strings, shell_data, shell_static_metacall, 0, 0 } };

/* ---- the collapsed tile ----------------------------------------------------------- */

/* What the home screen shows while the app's tile is collapsed, or another app is in it, is what the app itself
 * registers: a name and a picture (QIVIBuiltInSystemUI::registerAppDescriptions). The manifest's icons are for the
 * menu. The unit draws the last description over the open app too, so there it has to be empty. (As in sls13n's
 * sensus-capture, MIT licence, whose tile shows both on a car.)
 * The three strings are passed as addresses, and the function called destroys them. Each text has room for 63 bytes. */
typedef void (*register_fn)(void *ui, void *name, void *spoken, void *picture, int slider, unsigned, unsigned, unsigned, int);
static register_fn register_app;
static wchar_t tile_picture[320];

static void put_text(void *at, const wchar_t *s) { new (at) QString(QString::fromWCharArray((const ushort_t *)s, (int)ihu_wcslen(s))); }

static void describe(QIVIBuiltInSystemUI *ui, bool collapsed)
{
  void *text[3];
  if (!register_app) return;
  put_text(&text[0], collapsed ? L"NES" : L"");
  put_text(&text[1], L"");
  put_text(&text[2], collapsed ? tile_picture : L"");
  register_app(ui, &text[0], &text[1], &text[2], 0, 0, 0, 0, 0);
  ihu_log(L"[view] tile: %s", collapsed ? L"name and picture given" : L"cleared, the app is open");
}

/* ---- the handshake --------------------------------------------------------------- */

class NesShell : public QObject {
public:
  QQuickView *const view;

  NesShell(QQuickView *v, QIVIBuiltInSystemUI *ui)
    : QObject(0), view(v), sysui(ui), timer(0), ticks(0), changing(false), allowed(false), loaded(false), frames(0), blank(0), beat(0), beats(0), seen(0), told(false), asked(false), described(0), notices(0), playing(-1), padwas(-1), gpadwas(-1), padcomb(-1), gpheld(0), last() {}

  const QMetaObject *metaObject() const override { return &shell_meta; }
  void *qt_metacast(const char *name) override
  {
    const char *mine = "NesShell";
    int i = 0;
    while (name && name[i] && name[i] == mine[i]) i++;
    if (name && name[i] == 0 && mine[i] == 0) return this;
    return QObject::qt_metacast(name);
  }
  int qt_metacall(QMetaObject::Call c, int id, void **a) override
  {
    id = QObject::qt_metacall(c, id, a);
    if (id < 0) return id;
    if (c == QMetaObject::InvokeMetaMethod) {
      if (id < 9) shell_static_metacall(this, c, id, a);
      id -= 9;
    }
    return id;
  }

  /* The HMI is about to change this app's place, or the user has begun to swipe to another pane: say "go
   * ahead" and stay on the screen, as Volvo's own apps do. Hidden here, the pane would be black until the
   * finger is lifted. onDid says how it ended. */
  void onWill()
  {
    ihu_log(L"[view] notifyWillSetWidgetState");
    changing = true;
    described = 0;                                     /* given anew after every change, as the unit may have shown another app */
    watch();
    sysui->reportWillSetWidgetStateCompleted(QIVIBuiltInSystemUI::PausingResultNoCapture);
  }

  /* the change is done: take the new place and report at once */
  void onDid()
  {
    ihu_log(L"[view] notifyDidSetWidgetState");
    changing = false;
    applyLayout();
    sysui->reportDidSetWidgetStateCompleted(QIVIBuiltInSystemUI::DrawingResultFirstDrawCompleted);
    watch();
  }

  void onFrame()
  {
    if (!frames++) ihu_log(L"[view] first frame drawn");
  }

  /* gameKey(int bit, int down) of main.qml */
  void onKey(void **a)
  {
    if (a && a[1] && a[2]) game_pad(*(int *)a[1], *(int *)a[2]);
  }

  /* boot(int index) of main.qml: the list lives here, the path goes to the engine thread as the libc sees it */
  void onBoot(void **a)
  {
    if (!a || !a[1]) return;
    const wchar_t *path = romdb_path(*(int *)a[1]);
    if (!path) { ihu_log(L"[view] boot asked for a game that is not in the list"); return; }
    char narrow[300];
    int i = 0;
    for (; path[i] && i < 299; i++) narrow[i] = (char)path[i];
    narrow[i] = 0;
    game_boot(narrow);
  }

  /* cmd(int) of main.qml: CMD_..., slot already folded in */
  void onCmd(void **a)
  {
    if (a && a[1]) game_command(*(int *)a[1]);
  }

  void onRescan()
  {
    ihu_log(L"[view] looking for games on the sticks");
    push_list(romdb_scan());
  }

  void onFull()
  {
    ihu_log(L"[view] full screen asked for");
    if (sysui) sysui->requestFullScreenView();
  }

  /* the QML is there: show the window if the unit already gave the app its place */
  void start()
  {
    loaded = true;
    push_list(romdb_scan());                           /* what is on the sticks when the app opens */
    if (!sysui) {                                      /* no way to ask the unit: just show it */
      last.width = 768; last.height = 1024; last.layoutState = 4;
      place(reinterpret_cast<QObject *>(view->rootObject()), last);
      beat = startTimer(20, Qt::CoarseTimer);
      render(true);
      return;
    }
    applyLayout();
    watch();
    beat = startTimer(20, Qt::CoarseTimer);
  }

  /* The window covers the whole screen and stays there; the app moves inside it (qml/main.qml). */
  void applyLayout()
  {
    if (!sysui) return;
    SystemUI_LayoutInfo l = sysui->getWidgetAttribute();
    int now = l.layoutState == 2 ? 1 : 2;
    if (described != now) { described = now; describe(sysui, now == 1); }
    if (changing && l.layoutState != 3 && l.layoutState != 4) return;      /* on its way out: as it is until onDid */
    if (l.x != last.x || l.y != last.y || l.width != last.width || l.height != last.height || l.secondaryY != last.secondaryY || l.layoutState != last.layoutState) {
      last = l;
      ihu_log(L"[view] layout x=%d y=%d w=%d h=%d touch=%d,%d state=%u", l.x, l.y, l.width, l.height, l.secondaryX, l.secondaryY, l.layoutState);
      QObject *root = reinterpret_cast<QObject *>(view->rootObject());
      place(root, l);
    }
    render(l.layoutState == 3 || l.layoutState == 4);    /* on the home screen, full screen */
  }

  /* The game list, as one string with one game per line; QML splits it. */
  void push_list(int n)
  {
    QObject *root = reinterpret_cast<QObject *>(view->rootObject());
    wchar_t all[ROM_LIMIT * 96];
    int len = 0;
    if (!root) return;
    for (int i = 0; i < n; i++) {
      const wchar_t *p = romdb_path(i);
      if (!p) continue;
      const wchar_t *base = p;
      for (const wchar_t *s = p; *s; s++) if (*s == L'\\') base = s + 1;
      if (len) all[len++] = L'\n';
      while (*base && len < (int)(sizeof all / sizeof all[0]) - 2) all[len++] = *base++;
    }
    all[len] = 0;
    root->setProperty("romList", QVariant(QString::fromWCharArray((const ushort_t *)all, len)));
    ihu_log(L"[view] %d games on the sticks", n);
  }

  /* Where the picture goes, 256:240. In full screen it is at the top and as wide as the place, with the controls
   * below. On the home screen a banner of the unit covers the top of the place; below that, a strip for a button
   * is kept free. */
  void place(QObject *root, const SystemUI_LayoutInfo &l)
  {
    int x = l.x, y = l.y, w = 0, h = 0;
    bool full = l.layoutState == 4, tile = l.layoutState == 3;
    if (full) {
      w = l.width; h = w * 15 / 16;
      if (h > l.height - 260) { h = l.height - 260; w = h * 16 / 15; x += (l.width - w) / 2; }
    } else if (tile) {
      if (l.secondaryY > y && l.secondaryY < y + l.height - 100) y = l.secondaryY;
      h = l.y + l.height - y - 64; w = h * 16 / 15;
      if (w > l.width) { w = l.width; h = w * 15 / 16; }
      x += (l.width - w) / 2;
    }
    if (w < 0 || h < 0) w = h = 0;
    screen_place(x, y, w, h);
    game_place(full ? GAME_FULL : tile ? GAME_TILE : GAME_HIDDEN);
    if (!root) return;
    const struct { const char *name; int value; } set[] = {
      { "safeX", l.x }, { "safeY", l.y }, { "safeWidth", l.width }, { "safeHeight", l.height },
      { "gameX", x }, { "gameY", y }, { "gameWidth", w }, { "gameHeight", h }, { "layoutState", (int)l.layoutState } };
    for (unsigned i = 0; i < sizeof set / sizeof *set; i++) root->setProperty(set[i].name, QVariant(set[i].value));
  }

protected:
  /* right after a change the unit may not have settled the place yet: ask again for six seconds */
  void timerEvent(QTimerEvent *e) override
  {
    if (e->timerId() == beat) { onBeat(); return; }
    applyLayout();                                       /* full screen is asked for by the user, and once by onBeat */
    /* shown for two seconds and nothing drawn: the window is hidden and shown again, which up to 0.1.9 every
     * start did and which brought the first frame */
    if (allowed && !frames && ++blank % 8 == 0) {
      ihu_log(L"[view] no frame drawn yet: the window is shown again");
      view->window()->hide();
      view->window()->show();
      view->window()->requestActivate();
      if (blank < 40) ticks = 24;
    }
    if (--ticks <= 0 && timer) { killTimer(timer); timer = 0; ihu_log(L"[view] settled: state %u, %u frames drawn", last.layoutState, frames); }
  }

private:
  /* fifty times a second: a new picture of the game is reason to draw the window again */
  void onBeat()
  {
    QObject *root = reinterpret_cast<QObject *>(view->rootObject());
    if (plat_has_failed && !told) {
      told = true;
      screen_place(0, 0, 0, 0);
      wchar_t w[256];
      int n = 0;
      for (; plat_last_error[n] && n < 255; n++) w[n] = (wchar_t)(unsigned char)plat_last_error[n];
      w[n] = 0;
      if (root) root->setProperty("problem", QVariant(QString::fromWCharArray((const ushort_t *)w, n)));
    }
    if (root) {                                          /* whatever the game thread has to tell the screen */
      if (game_notices != notices) {
        notices = game_notices;
        wchar_t w[128];
        int n = 0;
        for (; game_notice[n] && n < 127; n++) w[n] = (wchar_t)(unsigned char)game_notice[n];
        w[n] = 0;
        root->setProperty("notice", QVariant(QString::fromWCharArray((const ushort_t *)w, n)));
      }
      if (game_playing != playing) {
        playing = game_playing;
        root->setProperty("playing", QVariant(playing));
        wchar_t w[128];
        int n = 0;
        for (; game_rom_name[n] && n < 127; n++) w[n] = (wchar_t)(unsigned char)game_rom_name[n];
        w[n] = 0;
        root->setProperty("romName", QVariant(QString::fromWCharArray((const ushort_t *)w, n)));
        padlink_set_game(playing ? game_rom_name : "");        /* the phone shows what is playing */
      }
      int pad = padlink_active();                              /* the phone controller, in and out */
      if (pad != padwas) {
        if (padwas >= 0) {
          const char *msg = pad ? "phone controller connected" : "phone controller gone";
          wchar_t w[64];
          int n = 0;
          for (; msg[n] && n < 63; n++) w[n] = (wchar_t)(unsigned char)msg[n];
          w[n] = 0;
          root->setProperty("notice", QVariant(QString::fromWCharArray((const ushort_t *)w, n)));
        }
        padwas = pad;
      }
      PadState gp;                                             /* the Xbox pad on the USB socket (ihupad.c) */
      int gpon = pad_read(&gp);
      unsigned want = 0;
      if (gpon) {                                              /* by position, as RetroArch maps: SOUTH->B ... Menu->START */
        if (gp.buttons & PAD_A) want |= 1u << 0;    if (gp.buttons & PAD_B) want |= 1u << 8;
        if (gp.buttons & PAD_X) want |= 1u << 1;    if (gp.buttons & PAD_Y) want |= 1u << 9;
        if (gp.buttons & PAD_VIEW) want |= 1u << 2; if (gp.buttons & PAD_MENU) want |= 1u << 3;
        if (gp.buttons & PAD_UP) want |= 1u << 4;   if (gp.buttons & PAD_DOWN) want |= 1u << 5;
        if (gp.buttons & PAD_LEFT) want |= 1u << 6; if (gp.buttons & PAD_RIGHT) want |= 1u << 7;
        if (gp.buttons & PAD_LB) want |= 1u << 10;  if (gp.buttons & PAD_RB) want |= 1u << 11;
        if (gp.lt > 512) want |= 1u << 12;          if (gp.rt > 512) want |= 1u << 13;
        if (gp.buttons & PAD_LS) want |= 1u << 14;  if (gp.buttons & PAD_RS) want |= 1u << 15;
      }
      if (want != gpheld) {
        for (int bit = 0; bit < 16; bit++)
          if ((want ^ gpheld) >> bit & 1) game_pad(bit, want >> bit & 1);   /* detach mid-press lifts too: want is 0 then */
        gpheld = want;
      }
      if (gpon != gpadwas) {
        if (gpadwas >= 0) {
          const char *msg = gpon ? "gamepad attached" : "gamepad gone";
          wchar_t w[64];
          int n = 0;
          for (; msg[n] && n < 63; n++) w[n] = (wchar_t)(unsigned char)msg[n];
          w[n] = 0;
          root->setProperty("notice", QVariant(QString::fromWCharArray((const ushort_t *)w, n)));
        }
        gpadwas = gpon;
      }
      if (pad || gpon ? padcomb != 1 : padcomb != 0) {         /* either controller hides the screen's own pad */
        padcomb = pad || gpon;
        root->setProperty("padActive", QVariant(padcomb));
      }
    }
    if (allowed && seen != game_pictures) { seen = game_pictures; view->quickWindow()->update(); }
    /* Full screen by itself, a second after the start. Once only: asked for again, the app could not be made small. */
    if (!asked && sysui && allowed && !changing && beats >= 50) {
      asked = true;
      if (last.layoutState == 3) onFull();
    }
    if (++beats % 1500 == 0 && beats <= 15000)
      ihu_log(L"[view] so far %u pictures by the game, %u drawn, %u ms", game_pictures, frames, GetTickCount());
  }

  void watch()
  {
    ticks = 24;
    if (!timer) timer = startTimer(250, Qt::CoarseTimer);
  }

  void render(bool on)
  {
    if (on == allowed || (on && !loaded)) return;
    allowed = on;
    ihu_log(on ? L"[view] window shown" : L"[view] window hidden");
    if (!on) { view->window()->hide(); return; }
    view->window()->show();
    view->window()->requestActivate();
  }

  QIVIBuiltInSystemUI *sysui;
  int timer, ticks;
  bool changing, allowed, loaded;
  unsigned frames, blank;
  int beat;                                            /* the timer of onBeat */
  unsigned beats, seen;
  bool told, asked;
  int described;                                       /* the tile: 0 to be given, 1 name and picture, 2 empty */
  unsigned notices;                                    /* what of the game thread the screen already knows */
  int playing;
  int padwas;                                          /* padlink_active() as the screen last knew it */
  int gpadwas;                                         /* pad_read() as the screen last knew it */
  int padcomb;                                         /* either controller: padActive as the screen last knew it */
  unsigned gpheld;                                     /* libretro bits the gamepad holds now */
  SystemUI_LayoutInfo last;
};

static void shell_static_metacall(QObject *o, QMetaObject::Call c, int id, void **a)
{
  NesShell *s = static_cast<NesShell *>(o);
  if (c != QMetaObject::InvokeMetaMethod) return;
  if (id == 0) s->onWill();
  else if (id == 1) s->onDid();
  else if (id == 2) s->onFrame();
  else if (id == 3) s->onFull();
  else if (id == 4) s->onKey(a);
  else if (id == 5) s->onBoot(a);
  else if (id == 6) s->onCmd(a);
  else if (id == 7) s->onRescan();
  else if (id == 8) screen_draw();                     /* on Qt's drawing thread: touches nothing of the object */
}

static bool link_signal(QObject *sender, const char *signal, QObject *receiver, const char *slot, const wchar_t *what, Qt::ConnectionType how = Qt::AutoConnection)
{
  /* "2" and "1" are what Qt's SIGNAL() and SLOT() macros put in front */
  QMetaObject::Connection c = QObject::connect(sender, signal, receiver, slot, how);
  ihu_log(L"[view] connect %s: %s", what, c.d_ptr ? L"ok" : L"FAILED");
  return c.d_ptr != 0;
}

/* ---- IVIExtension.dll, loaded while running ------------------------------------------ */

struct LateImport { void **slot; const char *name; };
extern "C" LateImport late_IVIExtension[];                /* made by ihu/toolchain.py from qt.imports */

static bool load_ivi()
{
  HANDLE m = LoadLibraryW(L"IVIExtension.dll");
  if (!m) { ihu_log(L"[view] IVIExtension.dll cannot be loaded, error %u", GetLastError()); return false; }
  for (LateImport *f = late_IVIExtension; f->slot; f++) {
    wchar_t w[200];
    int i = 0;
    for (; f->name[i] && i < 199; i++) w[i] = (wchar_t)f->name[i];
    w[i] = 0;
    *f->slot = GetProcAddressW(m, w);
    if (!*f->slot) { ihu_log(L"[view] IVIExtension.dll has no %s", w); return false; }
  }
  register_app = (register_fn)GetProcAddressW(m, L"?registerAppDescriptions@QIVIBuiltInSystemUI@@QAAXVQString@@00W4SliderType@1@III_N@Z");
  if (!register_app) ihu_log(L"[view] IVIExtension.dll cannot register a name for the tile");
  wsprintfW(tile_picture, L"%sapp\\tile_icon.png", g_base);
  ihu_log(L"[view] IVIExtension.dll loaded");
  return true;
}

/* ---- setting it up ------------------------------------------------------------------- */

NesShell *shell_start(QQuickView *view)
{
  QIVIBuiltInSystemUI *sysui = load_ivi() ? new (ihu_alloc(1024)) QIVIBuiltInSystemUI() : 0;
  shell_meta.d.superdata = qobject_meta_import;
  NesShell *shell = new (ihu_alloc(sizeof(NesShell) + 64)) NesShell(view, sysui);
  link_signal(view->object(), "2frameSwapped()", shell, "1onFrame()", L"frameSwapped");
  if (screen_start()) link_signal(view->object(), "2afterRendering()", shell, "1onDraw()", L"afterRendering", Qt::DirectConnection);
  if (sysui) {
    link_signal(sysui->object(), "2notifyWillSetWidgetState()", shell, "1onWill()", L"notifyWillSetWidgetState");
    link_signal(sysui->object(), "2notifyDidSetWidgetState()", shell, "1onDid()", L"notifyDidSetWidgetState");
    SystemUI_StartUpInfo st = sysui->requestGetStartUpInformation();
    ihu_log(L"[view] start-up info: resume=%u category=%u audio=%u", st.isResume, st.appCategory, st.audioPriority);
    sysui->requestSwitchImageOperationOnTile(true);
  }
  return shell;
}

void shell_qml_loaded(NesShell *shell)
{
  QObject *root = reinterpret_cast<QObject *>(shell->view->rootObject());
  if (root) {
    link_signal(root, "2fullScreenAsked()", shell, "1onFull()", L"fullScreenAsked");
    link_signal(root, "2gameKey(int,int)", shell, "1onKey()", L"gameKey");
    link_signal(root, "2boot(int)", shell, "1onBoot()", L"boot");
    link_signal(root, "2cmd(int)", shell, "1onCmd()", L"cmd");
    link_signal(root, "2rescan()", shell, "1onRescan()", L"rescan");
  }
  else ihu_log(L"[view] the QML did not load");
  shell->start();
}
