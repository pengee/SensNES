#!/usr/bin/env python3
"""The touch controls of qml/, on a PC with Qt 6 (the unit has 5.1): which keys, boots and commands do fingers and a mouse give?

  python tests/controls.py [folder for pictures]     needs: pip install PySide6_Essentials"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
if os.name == "nt":
    os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ["WINDIR"], "Fonts"))
from PySide6.QtCore import QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtQuick import QQuickView
from PySide6.QtTest import QTest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "build", "controls")
os.makedirs(OUT, exist_ok=True)
app = QGuiApplication([])
view = QQuickView()
view.setResizeMode(QQuickView.SizeRootObjectToView)
view.resize(768, 1024)
view.setSource(QUrl.fromLocalFile(os.path.join(HERE, "qml", "main.qml")))
root = view.rootObject()
if not root:
    sys.exit("main.qml does not load: %s" % view.errors())
view.show()
got, asked, boots, cmds, rescans, fails = [], [], [], [], [], []
root.gameKey.connect(lambda bit, down: got.append((bit, down)))
root.fullScreenAsked.connect(lambda: asked.append(1))
root.boot.connect(lambda i: boots.append(i))
root.cmd.connect(lambda c: cmds.append(c))
root.rescan.connect(lambda: rescans.append(1))
B, SELECT, START, UP, DOWN, LEFT, RIGHT, A = 0, 2, 3, 4, 5, 6, 7, 8    # plat.h PAD_* = libretro ids


def place(**p):
    for k, v in p.items():
        root.setProperty(k, v)
    app.processEvents()
    QTest.qWait(40)                                # let the list settle, and Qt 6 keep no move back until the next frame


def full():
    place(safeX=10, safeY=56, safeWidth=748, safeHeight=856, gameX=66, gameY=56, gameWidth=635, gameHeight=596,
          layoutState=4, playing=1)


def expect(what, have, want):
    QTest.qWait(40)
    ok = have == want
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok else ": %s, not %s" % (have, want)))
    if not ok:
        fails.append(what)
    del have[:]


def picture(name, game=""):
    im = view.grabWindow()
    if game and os.path.isfile(game):
        p = QPainter(im)
        x, y, w, h = (root.property("game" + k) for k in ("X", "Y", "Width", "Height"))
        p.drawImage(x, y, QImage(game).scaled(w, h))
        p.end()
    im.save(os.path.join(OUT, name + ".png"))


# Where everything ends up with the full-screen place() above - the QML's own maths, worked out once, in window pixels:
# the stick takes the left of the 260 px control strip, its centre at (146, 782); its buttons go to the right of it.
stick = QPoint(146, 782)
btnA, btnB = QPoint(705, 697), QPoint(615, 782)
btnSel, btnStart = QPoint(351, 865), QPoint(493, 865)
btnS1, btnS2, btnL3 = QPoint(307, 695), QPoint(354, 695), QPoint(543, 695)
btnReset, btnMenu = QPoint(351, 780), QPoint(493, 780)

finger = QTest.createTouchDevice()
touch = lambda: QTest.touchEvent(view, finger)

# ---- the list, on the home screen: taps pick games, Rescan rescans, the red bar opens full screen ----
place(safeX=8, safeY=320, safeWidth=748, safeHeight=576, gameX=160, gameY=499, gameWidth=444, gameHeight=333,
      layoutState=3, playing=0, romList="sensustest.nes\nSecond Game")
picture("list")
QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, QPoint(649, 362))
expect("a tap on Rescan rescans", rescans, [1])
QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, QPoint(382, 429))
expect("a tap on the first game boots it", boots, [0])
QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, QPoint(382, 503))
expect("a tap on the second boots that one", boots, [1])
expect("the list never asks for full screen", asked, [])
QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, QPoint(384, 863))
expect("a tap on the red bar asks for full screen", asked, [1])

# ---- a game running on the home screen: a tap anywhere opens it ----
place(playing=1)
picture("tile")
QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, QPoint(382, 665))
expect("a tap on the game there asks too", asked, [1])

# ---- full screen, playing: the pad ----
full()
for name, at, code in (("A", btnA, A), ("B", btnB, B), ("SELECT", btnSel, SELECT), ("START", btnStart, START),
                       ("the picture", QPoint(300, 300), None)):
    touch().press(1, at).commit()
    touch().release(1, at).commit()
    expect("a finger on " + name, got, ([] if code is None else [(code, 1), (code, 0)]))
touch().press(1, stick).commit()
expect("a finger at rest on the stick", got, [])
touch().move(1, stick + QPoint(0, -80)).commit()
expect("pushed up", got, [(UP, 1)])
touch().move(1, stick + QPoint(0, -80)).press(2, btnA).commit()
expect("and a second finger presses A while walking", got, [(A, 1)])
picture("full")
touch().move(1, stick + QPoint(70, -70)).move(2, btnA).commit()
expect("up and right", got, [(RIGHT, 1)])
touch().move(1, stick + QPoint(70, -70)).release(2, btnA).commit()
expect("the second is lifted", got, [(A, 0)])
touch().move(1, stick + QPoint(300, -20)).commit()
expect("sliding off the stick onto the buttons is still the stick", got, [(UP, 0)])
touch().release(1, stick + QPoint(300, -20)).commit()
expect("lifted there", got, [(RIGHT, 0)])
for name, at, want in (("S1", btnS1, [3]), ("S2", btnS2, [259]), ("L3", btnL3, [516]),
                       ("RESET", btnReset, [2]), ("MENU", btnMenu, [1])):
    touch().press(1, at).commit()
    touch().release(1, at).commit()
    expect("a tap on " + name + " is one momentary command", cmds, want)
    expect("and no pad key with it", got, [])
# ---- a pad drives (the phone or the Xbox one): the pad and stick step back, the compact shelf stays live ----
# the padKeys row: x 14, eight keys of (748-28-56)/8 = 83 px with 8 between, centred in the 260 px strip
padS1, padReset, padMenu = QPoint(66, 782), QPoint(612, 782), QPoint(703, 782)
place(padActive=True)
picture("padactive")
touch().press(1, btnA).commit()
touch().release(1, btnA).commit()
expect("with a pad on, a finger on A does nothing", got, [])
touch().press(1, stick + QPoint(-86, -102)).commit()
touch().move(1, stick + QPoint(-86, -112)).commit()
expect("with a pad on, the stick is mute", got, [])
touch().release(1, stick + QPoint(-86, -112)).commit()
expect("and lifting there gives nothing either", got, [])
for name, at, want in (("S1", padS1, [3]), ("RESET", padReset, [2]), ("MENU", padMenu, [1])):
    touch().press(1, at).commit()
    touch().release(1, at).commit()
    expect("with a pad on, a tap on " + name + " is still a command", cmds, want)
QTest.qWait(40)
place(padActive=False)
touch().press(1, btnA).commit()
touch().release(1, btnA).commit()
expect("without the pad, A answers again", got, [(A, 1), (A, 0)])
QTest.mousePress(view, Qt.LeftButton, Qt.NoModifier, stick + QPoint(-90, 0))
QTest.mouseRelease(view, Qt.LeftButton, Qt.NoModifier, stick + QPoint(-90, 0))
expect("a mouse left on the stick", got, [(LEFT, 1), (LEFT, 0)])
touch().press(1, btnA).commit()
del got[:]
place(layoutState=3)
expect("leaving full screen lets go of everything", got, [(A, 0)])
touch().release(1, btnA).commit()
place(problem="fceumm could not read the ROM", layoutState=4, playing=1)
picture("problem")
sys.exit("FAILED: %s" % fails if fails else 0)
