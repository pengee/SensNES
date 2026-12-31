// SensNES - NES for the Sensus head unit: the whole screen. The game picture is not here: the program draws it over the "game" rectangle
// (src/screen.c). The program sets the properties below from what the unit tells it (src/shell.cpp) and from the
// engine thread. While no game plays, the screen is a list of what sits on the USB sticks.
//
// All touches come to one place, and after each change the set of keys that are held is worked out anew from all
// fingers that are down. So no key can stay stuck, and a thumb may slide from one button to the next.
import QtQuick 2.0

Item {
    id: plane
    width: 768; height: 1024

    property int safeX: 0
    property int safeY: 0
    property int safeWidth: 0
    property int safeHeight: 0
    property int gameX: 0
    property int gameY: 0
    property int gameWidth: 0
    property int gameHeight: 0
    property int layoutState: 0                   // 3: a place on the home screen, 4: full screen
    property int playing: 0                       // 1 while a game runs (set by shell.cpp from the engine thread)
    property string romName: ""
    property string romList: ""
    property string notice: ""
    property string problem: ""
    property bool padActive: false                   // a phone controller is on the line (PadLink): the touch pad steps back
    property bool full: layoutState === 4

    signal fullScreenAsked()
    signal gameKey(int bit, int down)             // plat.h PAD_* bits
    signal boot(int index)                        // an entry of romList
    signal cmd(int command)                       // plat.h CMD_*, slot folded in
    signal rescan()

    // plat.h: pad bits — the libretro ids themselves (no Y button on a NES, so 1 goes unused)
    property int kA: 8
    property int kB: 0
    property int kSelect: 2
    property int kStart: 3
    property int kUp: 4
    property int kDown: 5
    property int kLeft: 6
    property int kRight: 7
    // commands ride through the same held-key machinery, above every pad bit
    property int cMenu: 1000 + 1                  // CMD_MENU
    property int cReset: 1000 + 2                 // CMD_RESET
    property var saveCodes: [1000 + 3, 1000 + 3 + 256, 1000 + 3 + 512]     // CMD_SAVE for slot 1..3
    property var loadCodes: [1000 + 4, 1000 + 4 + 256, 1000 + 4 + 512]     // CMD_LOAD for slot 1..3

    property var held: ({})
    property string toast: ""

    onFullChanged: refresh(null)
    onPadActiveChanged: refresh([t0, t1, t2, t3, t4])    // fingers that were held must lift now
    onNoticeChanged: { toast = notice; toastTimer.restart() }

    function inside(item, x, y) {
        if (!item.visible) return false;           // an item that stepped back (the pad, or the wide shelf) takes no touch
        var p = item.mapFromItem(plane, x, y);
        return p.x >= 0 && p.y >= 0 && p.x < item.width && p.y < item.height;
    }

    function keysAt(p, want) {
        if (!padActive) {                          // the stick only answers while it is the controller
            var dx = p.startX - stick.centreX, dy = p.startY - stick.centreY, reach = stick.width / 2 + 16;
            if (dx * dx + dy * dy < reach * reach) {  // began on the stick: it stays the stick's, wherever it goes
                dx = p.x - stick.centreX; dy = p.y - stick.centreY;
                var far = Math.sqrt(dx * dx + dy * dy), dead = stick.width * 0.16;
                if (far > dead) {
                    if (dy < -0.42 * far) want[kUp] = true;
                    if (dy > 0.42 * far) want[kDown] = true;
                    if (dx < -0.42 * far) want[kLeft] = true;
                    if (dx > 0.42 * far) want[kRight] = true;
                }
                var most = stick.width * 0.32, by = far > most ? most / far : 1;
                stick.knobX = dx * by; stick.knobY = dy * by;
                return true;
            }
        }
        var boxes = [buttons.children, padKeys.children];   // the wide shelf, or its compact stand-in while a pad drives
        for (var c = 0; c < boxes.length; c++)
            for (var i = 0; i < boxes[c].length; i++) {
                var b = boxes[c][i];
                if (b.code !== undefined && inside(b, p.x, p.y)) { want[b.code] = true; return false; }
            }
        return false;
    }

    // gone: the fingers just lifted, which some versions of Qt still call pressed at that moment
    function refresh(gone) {
        var want = {}, onStick = false, k, i, j;
        var all = [t0, t1, t2, t3, t4, single];
        if (full && playing === 1 && problem === "") {   // keysAt skips the stick and the invisible keys when a pad drives
            for (i = 0; i < all.length; i++) {
                var lifted = !all[i].pressed;
                for (j = 0; gone && j < gone.length; j++) if (gone[j] === all[i]) lifted = true;
                if (!lifted && keysAt(all[i], want)) onStick = true;
            }
        }
        if (!onStick) { stick.knobX = 0; stick.knobY = 0; }
        for (k in held) if (!want[k]) {
            if (+k < 1000) gameKey(+k, 0);        // pad bits are lifted; commands are momentary
        }
        for (k in want) if (!held[k]) {
            if (+k < 1000) gameKey(+k, 1);
            else cmd(+k - 1000);
        }
        held = want;
    }

    Rectangle {                                   // everything outside of the app's place stays see-through
        x: plane.safeX; y: plane.safeY; width: plane.safeWidth; height: plane.safeHeight
        color: "#0e0b0a"
    }

    // ---- the game, or the black rectangle the notice board sits on ----
    Rectangle {
        id: game
        visible: plane.playing === 1 || plane.problem !== ""
        x: plane.gameX; y: plane.gameY; width: plane.gameWidth; height: plane.gameHeight
        color: "black"
        Text {
            anchors.centerIn: parent
            width: parent.width - 60
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: plane.problem === "" ? "Starting " + plane.romName : "SensNES has stopped.\n\n" + plane.problem
            color: "#d8c8b8"; font.pixelSize: 28
        }
    }

    Timer {                                       // the engine's short lines, shown for two seconds
        id: toastTimer
        interval: 2000
        onTriggered: plane.toast = ""
    }
    Text {
        visible: plane.playing === 1 && plane.toast !== ""
        x: plane.gameX; y: plane.gameY + 8; width: plane.gameWidth
        horizontalAlignment: Text.AlignHCenter
        text: plane.toast; color: "#ffe9a8"; font.pixelSize: 26; font.bold: true
    }

    // ---- the list of games on the sticks ----
    Item {
        visible: plane.playing === 0 && plane.problem === ""
        x: plane.safeX; y: plane.safeY; width: plane.safeWidth; height: plane.safeHeight
        Text {
            id: pickerTitle
            x: 26; y: 14; width: 260; height: 52; text: "SensNES"
            color: "#f2e6da"; font.pixelSize: 40; font.bold: true
        }
        Rectangle {
            id: rescanButton
            x: plane.safeWidth - 190; y: 16; width: 166; height: 52; radius: 10
            color: "#2a211e"; border.color: "#4a3a32"; border.width: 3
            Text { anchors.centerIn: parent; text: "Rescan"; color: "#f2e6da"; font.pixelSize: 24; font.bold: true }
            MouseArea { anchors.fill: parent; onClicked: plane.rescan() }
        }
        Text {
            visible: plane.romList === ""
            anchors.centerIn: parent
            width: parent.width - 80
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: "No games on a USB stick.\n\nPut .nes files on one, plug it in, and press Rescan."
            color: "#c9b3a3"; font.pixelSize: 28
        }
        ListView {
            id: roms
            anchors.left: parent.left; anchors.right: parent.right
            anchors.top: pickerTitle.bottom
            anchors.bottom: parent.bottom
            anchors.topMargin: 10; anchors.bottomMargin: 8
            clip: true
            spacing: 8
            model: plane.romList === "" ? [] : plane.romList.split("\n")
            delegate: Rectangle {
                width: roms.width - 52; height: 66; radius: 10
                color: "#1d1715"; border.color: "#4a3a32"; border.width: 2
                x: 26
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    x: 20; width: parent.width - 40
                    elide: Text.ElideMiddle
                    text: modelData; color: "#f2e6da"; font.pixelSize: 26
                }
                MouseArea {
                    anchors.fill: parent
                    onClicked: plane.boot(index)
                }
            }
        }
    }

    // ---- full screen, playing: the controls ----
    Item {
        id: controls
        visible: plane.full && plane.playing === 1 && plane.problem === ""
        x: plane.safeX; y: plane.gameY + plane.gameHeight
        width: plane.safeWidth; height: plane.safeY + plane.safeHeight - y

        Rectangle {
            id: stick
            visible: !plane.padActive
            property real centreX: controls.x + x + width / 2
            property real centreY: controls.y + y + height / 2
            property real knobX: 0
            property real knobY: 0
            width: Math.min(244, controls.height - 16); height: width; radius: width / 2
            x: 14; anchors.verticalCenter: parent.verticalCenter
            color: "#1d1715"; border.color: "#4a3a32"; border.width: 3
            Rectangle {
                width: parent.width * 0.4; height: width; radius: width / 2
                x: (parent.width - width) / 2 + stick.knobX; y: (parent.height - height) / 2 + stick.knobY
                color: "#6b5346"; border.color: "#94786a"; border.width: 3
            }
        }

        Item {
            id: buttons
            anchors.fill: parent
            property real colLeft: stick.x + stick.width + 18
            property real colRightWidth: 168
            property real colRight: width - colRightWidth - 14
            property real colMiddle: colRight - colLeft - 18
            property real rowTop: stick.y - 2
            property real rowHeight: (stick.height - 24) / 3

            // the two round buttons, like on the pad - gone while the phone is the controller
            Key { code: plane.kB; label: "B"; x: buttons.colRight; y: buttons.rowTop + buttons.rowHeight + 12
                  width: buttons.colRightWidth * 0.46; height: buttons.colRightWidth * 0.46
                  radius: width / 2; strong: true; visible: !plane.padActive }
            Key { code: plane.kA; label: "A"; x: buttons.colRight + buttons.colRightWidth * 0.54; y: buttons.rowTop
                  width: buttons.colRightWidth * 0.46; height: buttons.colRightWidth * 0.46
                  radius: width / 2; strong: true; visible: !plane.padActive }

            // SELECT and START, small and in the middle - gone with the rest of the pad
            Key { code: plane.kSelect; label: "SELECT"; x: buttons.colLeft; y: buttons.rowTop + 2 * buttons.rowHeight + 24
                  width: (buttons.colMiddle - 12) / 2; height: buttons.rowHeight; visible: !plane.padActive }
            Key { code: plane.kStart; label: "START"; x: buttons.colLeft + (buttons.colMiddle + 12) / 2; y: buttons.rowTop + 2 * buttons.rowHeight + 24
                  width: (buttons.colMiddle - 12) / 2; height: buttons.rowHeight; visible: !plane.padActive }

            // the state shelf: three saves, three loads, reset, back - wide when the pad is away, since it is all there is
            Key { code: plane.saveCodes[0]; label: "S1"; x: buttons.colLeft; y: buttons.rowTop; width: (buttons.colMiddle - 24) / 6; height: buttons.rowHeight; visible: !plane.padActive }
            Key { code: plane.saveCodes[1]; label: "S2"; x: buttons.colLeft + (buttons.colMiddle - 24) / 6 + 6; y: buttons.rowTop; width: (buttons.colMiddle - 24) / 6; height: buttons.rowHeight; visible: !plane.padActive }
            Key { code: plane.saveCodes[2]; label: "S3"; x: buttons.colLeft + 2 * ((buttons.colMiddle - 24) / 6 + 6); y: buttons.rowTop; width: (buttons.colMiddle - 24) / 6; height: buttons.rowHeight; visible: !plane.padActive }
            Key { code: plane.loadCodes[0]; label: "L1"; x: buttons.colLeft + 3 * ((buttons.colMiddle - 24) / 6 + 6); y: buttons.rowTop; width: (buttons.colMiddle - 24) / 6; height: buttons.rowHeight; visible: !plane.padActive }
            Key { code: plane.loadCodes[1]; label: "L2"; x: buttons.colLeft + 4 * ((buttons.colMiddle - 24) / 6 + 6); y: buttons.rowTop; width: (buttons.colMiddle - 24) / 6; height: buttons.rowHeight; visible: !plane.padActive }
            Key { code: plane.loadCodes[2]; label: "L3"; x: buttons.colLeft + 5 * ((buttons.colMiddle - 24) / 6 + 6); y: buttons.rowTop; width: (buttons.colMiddle - 24) / 6; height: buttons.rowHeight; visible: !plane.padActive }
            Key { code: plane.cReset; label: "RESET"; x: buttons.colLeft; y: buttons.rowTop + buttons.rowHeight + 12
                  width: (buttons.colMiddle - 12) / 2; height: buttons.rowHeight; visible: !plane.padActive }
            Key { code: plane.cMenu; label: "MENU"; note: "the list"; x: buttons.colLeft + (buttons.colMiddle + 12) / 2; y: buttons.rowTop + buttons.rowHeight + 12
                  width: (buttons.colMiddle - 12) / 2; height: buttons.rowHeight; visible: !plane.padActive }
        }

        // with the phone on the line, the unit keeps the state shelf: saves, loads, reset, back
        Row {
            visible: plane.padActive
            id: padKeys
            x: 14; y: (controls.height - height) / 2
            spacing: 8
            property real k: (controls.width - 28 - spacing * 7) / 8
            Key { code: plane.saveCodes[0]; label: "S1"; width: padKeys.k; height: 64 }
            Key { code: plane.saveCodes[1]; label: "S2"; width: padKeys.k; height: 64 }
            Key { code: plane.saveCodes[2]; label: "S3"; width: padKeys.k; height: 64 }
            Key { code: plane.loadCodes[0]; label: "L1"; width: padKeys.k; height: 64 }
            Key { code: plane.loadCodes[1]; label: "L2"; width: padKeys.k; height: 64 }
            Key { code: plane.loadCodes[2]; label: "L3"; width: padKeys.k; height: 64 }
            Key { code: plane.cReset; label: "RESET"; width: padKeys.k; height: 64 }
            Key { code: plane.cMenu; label: "MENU"; width: padKeys.k; height: 64 }
        }
    }

    // ---- on the home screen: a name, and a way to full screen ----
    Text {
        visible: plane.layoutState === 3 && plane.playing === 1
        x: plane.safeX + 26; y: plane.gameY + plane.gameHeight + 10
        width: plane.safeWidth - 52
        elide: Text.ElideMiddle
        text: plane.romName; color: "#c9b3a3"; font.pixelSize: 22
    }
    Rectangle {
        visible: plane.layoutState === 3
        x: plane.safeX + 20; width: plane.safeWidth - 40
        y: plane.safeY + plane.safeHeight - 58; height: 50; radius: 8
        color: "#8c1f14"
        Text { anchors.centerIn: parent; text: "Tap to open in full screen"; color: "white"; font.pixelSize: 26; font.bold: true }
        MouseArea { anchors.fill: parent; onClicked: plane.fullScreenAsked() }
    }

    // ---- the touches ----
    QtObject {                                    // the one finger of a unit that reports touches as a mouse
        id: single
        property bool pressed: false
        property real x: 0
        property real y: 0
        property real startX: 0
        property real startY: 0
    }
    MouseArea {                                   // gets only what the area above it leaves; the list has its own taps
        anchors.fill: parent
        enabled: plane.playing === 1
        onPressed: {
            single.startX = mouse.x; single.startY = mouse.y;
            single.x = mouse.x; single.y = mouse.y; single.pressed = true;
            plane.refresh(null);
        }
        onPositionChanged: { single.x = mouse.x; single.y = mouse.y; plane.refresh(null); }
        onReleased: { single.pressed = false; plane.refresh(null); }
        onCanceled: { single.pressed = false; plane.refresh(null); }
        onClicked: if (plane.layoutState === 3) plane.fullScreenAsked()
    }
    MultiPointTouchArea {
        anchors.fill: parent
        enabled: plane.full && plane.playing === 1    // at rest, the list and the tiles take their own taps; while a pad drives, only the state shelf is visible to touch
        minimumTouchPoints: 1; maximumTouchPoints: 5
        touchPoints: [TouchPoint { id: t0 }, TouchPoint { id: t1 }, TouchPoint { id: t2 }, TouchPoint { id: t3 }, TouchPoint { id: t4 }]
        onPressed: plane.refresh(null)
        onUpdated: plane.refresh(null)
        onReleased: plane.refresh(touchPoints)
        onCanceled: plane.refresh([t0, t1, t2, t3, t4])
    }
}
