import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import "screens"

ApplicationWindow {
    id: root
    visible: true
    width: 800
    height: 480
    title: "Clive"
    color: "#efede8"

    readonly property var stateColors: ({
        "idle": "#596c84",
        "listening": "#b46d59",
        "thinking": "#9e8353",
        "speaking": "#628578",
        "working": "#5d7392",
        "confirming": "#9f6f47",
        "error": "#b24e4e"
    })

    property string cliveState: bridge.state
    property color accentColor: stateColors[cliveState] || "#596c84"
    property bool wsConnected: bridge.connected

    Rectangle {
        anchors.fill: parent
        color: "#efede8"
    }

    Repeater {
        model: 5
        delegate: Rectangle {
            width: root.width * 1.28
            height: 1
            radius: 1
            color: "#d6d1c9"
            opacity: 0.55
            anchors.horizontalCenter: parent.horizontalCenter
            y: 58 + (index * 92)
            rotation: index % 2 === 0 ? -5 : 4
        }
    }

    Row {
        id: navRow
        anchors.top: parent.top
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.topMargin: 10
        spacing: 8

        Repeater {
            model: ["History", "Home", "Settings"]
            delegate: Rectangle {
                readonly property bool active: swiper.currentIndex === index
                width: 92
                height: 32
                radius: 16
                color: active ? Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.14) : "#f5f2ed"
                border.width: 1
                border.color: active ? root.accentColor : "#d7d1c8"

                Text {
                    anchors.centerIn: parent
                    text: modelData
                    color: active ? "#17171b" : "#767068"
                    font.pixelSize: 12
                    font.weight: active ? Font.DemiBold : Font.Medium
                }

                MouseArea {
                    anchors.fill: parent
                    onClicked: swiper.currentIndex = index
                }
            }
        }
    }

    SwipeView {
        id: swiper
        anchors.fill: parent
        anchors.topMargin: 52
        anchors.bottomMargin: 28
        currentIndex: 1
        clip: true

        HistoryScreen { id: historyScreen }
        HomeScreen { id: homeScreen }
        SettingsScreen { id: settingsScreen }
    }

    Row {
        anchors.bottom: parent.bottom
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottomMargin: 10
        spacing: 10

        Repeater {
            model: 3
            delegate: Rectangle {
                width: swiper.currentIndex === index ? 22 : 7
                height: 7
                radius: 4
                color: swiper.currentIndex === index ? root.accentColor : "#c6c0b8"

                Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                Behavior on color { ColorAnimation { duration: 180 } }

                MouseArea {
                    anchors.fill: parent
                    onClicked: swiper.currentIndex = index
                }
            }
        }
    }

    Row {
        anchors.top: parent.top
        anchors.right: parent.right
        anchors.margins: 12
        spacing: 6

        Rectangle {
            width: 7
            height: 7
            radius: 4
            anchors.verticalCenter: parent.verticalCenter
            color: wsConnected ? "#628578" : "#b24e4e"
        }

        Text {
            text: wsConnected ? "HOST ONLINE" : "HOST OFFLINE"
            color: "#918a81"
            font.pixelSize: 10
            font.letterSpacing: 1.6
        }
    }

    Text {
        id: clock
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.margins: 12
        color: "#8b847c"
        font.pixelSize: 11
        font.letterSpacing: 1.2

        Timer {
            interval: 30000
            running: true
            repeat: true
            triggeredOnStart: true
            onTriggered: {
                var d = new Date()
                var h = d.getHours().toString().padStart(2, "0")
                var m = d.getMinutes().toString().padStart(2, "0")
                clock.text = h + ":" + m
            }
        }
    }
}
