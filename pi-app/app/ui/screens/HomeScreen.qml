import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import "../components"

Item {
    id: root

    property string cliveState: bridge.state
    property color accentColor: parent.accentColor || "#596c84"
    readonly property bool isListening: cliveState === "listening"

    readonly property var stateLabels: ({
        "idle": "Ready",
        "listening": "Listening",
        "thinking": "Thinking",
        "speaking": "Speaking",
        "working": "Working",
        "confirming": "Confirm",
        "error": "Error"
    })

    Rectangle { anchors.fill: parent; color: "transparent" }

    Rectangle {
        anchors.fill: parent
        anchors.margins: 18
        radius: 34
        visible: root.isListening
        color: Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.12)
        border.color: Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.22)
        border.width: 2
    }

    Rectangle {
        anchors.fill: parent
        anchors.margins: 18
        radius: 34
        color: "#f8f6f2"
        border.color: "#d8d2ca"
        border.width: 1
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.topMargin: 24
        anchors.bottomMargin: 22
        anchors.leftMargin: 36
        anchors.rightMargin: 36
        spacing: 0

        Row {
            Layout.fillWidth: true
            Layout.bottomMargin: 8
            spacing: 12

            Text {
                text: "Clive"
                color: "#17171b"
                font.pixelSize: 28
                font.weight: Font.DemiBold
            }

            Text {
                text: root.stateLabels[root.cliveState] || root.cliveState
                color: root.accentColor
                font.pixelSize: 11
                font.letterSpacing: 1.8
                anchors.verticalCenter: parent.verticalCenter
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 1
            color: "#dfd9d0"
            Layout.bottomMargin: 10
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: root.isListening ? 36 : 0
            radius: 18
            visible: root.isListening
            color: Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.16)
            border.color: Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.30)
            border.width: 1

            Text {
                anchors.centerIn: parent
                text: "Listening now - speak"
                color: "#17171b"
                font.pixelSize: 13
                font.weight: Font.DemiBold
            }
        }

        ScrollView {
            Layout.fillWidth: true
            Layout.topMargin: root.isListening ? 10 : 0
            Layout.preferredHeight: 102
            clip: true
            ScrollBar.vertical.policy: ScrollBar.AsNeeded

            Text {
                width: parent.width
                text: bridge.response !== "" ? bridge.response : "Hello. I’m ready when you are."
                color: bridge.response !== "" ? "#1b1c20" : "#8c867f"
                font.pixelSize: bridge.response !== "" ? 24 : 20
                font.weight: Font.Light
                wrapMode: Text.WordWrap
                lineHeight: 1.18
            }
        }

        Text {
            Layout.fillWidth: true
            Layout.topMargin: 4
            text: bridge.transcript !== "" ? ("You: " + bridge.transcript) : "Hold the button to talk or interrupt while Clive is speaking."
            color: bridge.transcript !== "" ? "#62666e" : "#9a948b"
            font.pixelSize: 12
            elide: Text.ElideRight
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 72

            Repeater {
                model: 6
                delegate: Rectangle {
                    width: parent.width * (0.72 + (index * 0.08))
                    height: 1
                    radius: 1
                    color: "#d2cbc2"
                    opacity: 0.85
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: 28 + index * 14
                }
            }

            Repeater {
                model: root.isListening ? 2 : 0
                delegate: Rectangle {
                    width: 220 + index * 46
                    height: width
                    radius: width / 2
                    anchors.centerIn: parent
                    color: "transparent"
                    border.width: 1
                    border.color: Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.18 - index * 0.06)
                }
            }

            Waveform {
                anchors.centerIn: parent
                width: Math.min(parent.width - 10, root.isListening ? 396 : 360)
                barData: bridge.waveformData
                barColor: root.accentColor
                barCount: 22
                barWidth: 6
                barSpacing: 6
                implicitHeight: root.isListening ? 92 : 78
                minFraction: root.isListening ? 0.18 : 0.08
            }
        }

        Row {
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: 8
            Layout.bottomMargin: 10
            spacing: 8

            Rectangle {
                height: 24
                width: stateDot.width + stateLabel.width + 24
                radius: 12
                color: Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.10)
                border.color: Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.22)
                border.width: 1

                Row {
                    anchors.centerIn: parent
                    spacing: 8

                    Rectangle {
                        id: stateDot
                        width: 7
                        height: 7
                        radius: 4
                        color: root.accentColor
                    }

                    Text {
                        id: stateLabel
                        text: root.stateLabels[root.cliveState] || root.cliveState
                        color: root.accentColor
                        font.pixelSize: 11
                        font.letterSpacing: 1.5
                    }
                }
            }
        }

        Item {
            Layout.alignment: Qt.AlignHCenter
            width: 236
            height: 56

            Rectangle {
                id: pttBtn
                anchors.fill: parent
                radius: height / 2
                readonly property bool isInterrupt: ["speaking", "working", "thinking"].indexOf(cliveState) >= 0
                color: pttArea.pressed
                    ? Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.18)
                    : (isInterrupt ? "#f6e8e6" : "#f2efe9")
                border.color: pttBtn.isInterrupt
                    ? "#b24e4e"
                    : Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.28)
                border.width: 1.2
            }

            Text {
                anchors.centerIn: parent
                text: pttBtn.isInterrupt ? "Interrupt" : (root.isListening ? "Listening" : "Hold to Talk")
                color: pttBtn.isInterrupt ? "#b24e4e" : "#17171b"
                font.pixelSize: 13
                font.weight: Font.Medium
            }

            MultiPointTouchArea {
                id: pttArea
                anchors.fill: parent
                property bool pressed: false
                onPressed:  { pressed = true; bridge.pttStart() }
                onReleased: { pressed = false; bridge.pttEnd() }
                onCanceled: { pressed = false; bridge.pttEnd() }
            }
        }
    }

    Rectangle {
        anchors.fill: parent
        color: "#c8b9ac66"
        visible: cliveState === "confirming"

        Column {
            anchors.centerIn: parent
            spacing: 16

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "Confirm Action"
                color: "#9f6f47"
                font.pixelSize: 12
                font.letterSpacing: 1.6
            }

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                width: root.width * 0.7
                text: bridge.response
                color: "#1b1c20"
                font.pixelSize: 16
                wrapMode: Text.WordWrap
                horizontalAlignment: Text.AlignHCenter
                lineHeight: 1.35
            }
        }
    }
}
