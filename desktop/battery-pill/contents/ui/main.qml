import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as P5Support

PlasmoidItem {
    id: root

    property var s: ({})
    property real watts: 0
    property real minutes: 0
    property string lastStatus: ""
    property bool busy: false
    property real netDown: 0
    property real netUp: 0

    readonly property bool hasBattery: s.bat_pct !== undefined
    readonly property bool onBattery: s.bat_status === "Discharging"
    readonly property bool low: onBattery && s.bat_pct <= 20
    readonly property string timeLeft: minutes < 1 ? "" :
        (minutes >= 60 ? Math.floor(minutes / 60) + "h " : "") + (Math.round(minutes) % 60) + "m"
    readonly property string script: Qt.resolvedUrl("../bin/stats.py").toString().replace("file://", "")

    // Bytes per second to a short text: 0 KB/s, 640 KB/s, 4.2 MB/s, 85 MB/s
    function speed(bytes) {
        if (bytes < 999500) return Math.round(bytes / 1000) + " KB/s"
        var mb = bytes / 1e6
        return (mb < 9.95 ? mb.toFixed(1) : Math.round(mb)) + " MB/s"
    }

    preferredRepresentation: fullRepresentation
    toolTipMainText: hasBattery ? "Battery " + s.bat_pct + "% (limit " + s.bat_limit + "%)" : "System"
    toolTipSubText: (onBattery ? "Using " + watts.toFixed(1) + " W, about " + timeLeft + " left\n"
                     : timeLeft ? "Charging at " + watts.toFixed(1) + " W, done in " + timeLeft + "\n" : "") +
                    "RAM " + (s.ram_gib || 0) + " of " + (s.ram_total_gib || 0) + " GiB\n" +
                    "Download " + speed(netDown) + ", upload " + speed(netUp)

    P5Support.DataSource {
        id: runner
        engine: "executable"
        onNewData: function (source, data) {
            disconnectSource(source)
            root.busy = false
            try {
                var d = JSON.parse(data["stdout"])
                // Moving average, so the time left doesn't jump on every reading.
                var same = root.lastStatus === d.bat_status && root.minutes > 0 && d.bat_min > 0
                root.watts = same ? root.watts * 0.8 + d.bat_w * 0.2 : (d.bat_w || 0)
                root.minutes = same ? root.minutes * 0.85 + d.bat_min * 0.15 : (d.bat_min || 0)
                root.lastStatus = d.bat_status || ""
                // Average speed since the last reading. A counter that went back means a card was removed.
                var secs = d.net_at - root.s.net_at
                if (secs > 0) {
                    root.netDown = Math.max(0, d.net_down - root.s.net_down) / secs
                    root.netUp = Math.max(0, d.net_up - root.s.net_up) / secs
                }
                root.s = d
            } catch (e) {}
        }
    }

    Timer {
        interval: root.onBattery ? 8000 : 4000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: if (!root.busy) {
            root.busy = true
            runner.connectSource("python3 -I '" + root.script + "'")
        }
    }

    component Label: Text {
        anchors.verticalCenter: parent ? parent.verticalCenter : undefined
        color: Kirigami.Theme.textColor
        font.pixelSize: 12
        font.weight: Font.Medium
    }
    // Same width for every value, so the bar doesn't move
    component Speed: Label {
        width: widest.advanceWidth
        horizontalAlignment: Text.AlignRight
        TextMetrics { id: widest; font: parent.font; text: "↓ 888 MB/s" }
    }
    component Divider: Rectangle {
        anchors.verticalCenter: parent ? parent.verticalCenter : undefined
        width: 1; height: 13
        color: Kirigami.Theme.textColor
        opacity: 0.25
    }

    fullRepresentation: Item {
        Layout.minimumWidth: pill.width + 10
        Layout.preferredWidth: pill.width + 10
        Layout.maximumWidth: pill.width + 10
        Layout.minimumHeight: 26

        Rectangle {
            id: pill
            anchors.centerIn: parent
            height: Math.max(24, Math.min(parent.height - 8, 30))
            width: row.implicitWidth + 24
            radius: height / 2
            color: Qt.alpha(Kirigami.Theme.textColor, 0.05)
            border.width: 1
            border.color: root.low ? Kirigami.Theme.highlightColor : Qt.alpha(Kirigami.Theme.textColor, 0.16)

            Row {
                id: row
                anchors.centerIn: parent
                height: parent.height
                spacing: 9

                Label {
                    visible: root.hasBattery
                    text: (root.s.bat_pct || 0) + "%" + (root.s.bat_status === "Charging" ? " ↑" : "")
                          + (root.timeLeft ? " · " + root.timeLeft : "")
                    color: root.low ? Kirigami.Theme.highlightColor : Kirigami.Theme.positiveTextColor
                    font.bold: true
                }
                Divider { visible: root.hasBattery }
                Label { text: "CPU " + (root.s.cpu || 0) + "%  RAM " + (root.s.ram_pct || 0) + "%" }
                Divider {}
                Label {
                    text: (root.watts > 0.5 ? root.watts.toFixed(1) + " W · " : "") + (root.s.temp || 0) + "°C"
                    color: (root.s.temp || 0) >= 85 ? Kirigami.Theme.highlightColor : Kirigami.Theme.textColor
                }
                Divider {}
                Speed { text: "↓ " + root.speed(root.netDown) }
                Speed { text: "↑ " + root.speed(root.netUp) }
            }
        }
    }
}
