import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Item {
    id: root

    property color accentColor: parent.accentColor || "#596c84"
    property bool autoListen: true
    property bool bargeIn: true
    property int silenceMs: 2500
    property string selectedMic: bridge.selectedMicDevice
    property string selectedOutput: bridge.selectedOutputDevice
    property real replyGuardSeconds: bridge.replyGuardSeconds

    Rectangle { anchors.fill: parent; color: "transparent" }

    Rectangle {
        anchors.fill: parent
        anchors.margins: 16
        radius: 32
        color: "#f8f6f2"
        border.color: "#d8d2ca"
        border.width: 1
    }

    Flickable {
        id: flick
        anchors.fill: parent
        anchors.margins: 24
        clip: true
        contentWidth: width
        contentHeight: contentColumn.height
        flickableDirection: Flickable.VerticalFlick
        boundsBehavior: Flickable.StopAtBounds
        interactive: contentHeight > height

        ScrollBar.vertical: ScrollBar {
            policy: flick.contentHeight > flick.height ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff
        }
        ScrollBar.horizontal: ScrollBar {
            policy: ScrollBar.AlwaysOff
        }

        Column {
            id: contentColumn
            width: flick.width
            spacing: 14

            Text {
                text: "Settings"
                color: "#17171b"
                font.pixelSize: 22
                font.weight: Font.DemiBold
            }

            Text {
                width: parent.width
                text: "This is the control surface for your Clive device. Audio settings save locally and the listener will restart automatically when you save."
                color: "#7b766f"
                font.pixelSize: 11
                wrapMode: Text.WordWrap
            }

            Rectangle {
                width: parent.width
                height: 1
                color: "#ddd7cf"
            }

            SectionLabel { text: "Status" }
            StatusRow { label: "Host"; value: bridge.connected ? "Connected" : "Offline"; valueColor: bridge.connected ? "#628578" : "#b24e4e" }
            StatusRow { label: "State"; value: bridge.state.charAt(0).toUpperCase() + bridge.state.slice(1); valueColor: root.accentColor }
            StatusRow { label: "Mode"; value: "Clive device"; valueColor: "#6f746f" }
            StatusRow { label: "Wake word"; value: bridge.wakeWordLabel; valueColor: "#6f746f" }

            SectionLabel { text: "Audio + Voice" }
            ValueCard {
                title: "Input device"
                body: "Choose the Raspberry Pi input by name instead of remembering numeric IDs."
                fixedHeight: 112

                ComboBox {
                    id: micCombo
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.leftMargin: 14
                    anchors.rightMargin: 14
                    anchors.bottomMargin: 14
                    model: bridge.availableMicDevices
                    currentIndex: Math.max(0, bridge.availableMicDevices.indexOf(root.selectedMic))
                    onActivated: root.selectedMic = currentText
                }
            }

            ValueCard {
                title: "Output device"
                body: "Choose where Clive's voice should play on this device."
                fixedHeight: 112

                ComboBox {
                    id: outputCombo
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.leftMargin: 14
                    anchors.rightMargin: 14
                    anchors.bottomMargin: 14
                    model: bridge.availableOutputDevices
                    currentIndex: Math.max(0, bridge.availableOutputDevices.indexOf(root.selectedOutput))
                    onActivated: root.selectedOutput = currentText
                }
            }

            ValueCard {
                title: "Reply guard"
                body: "How long Clive waits after speaking before wake detection can re-arm."
                fixedHeight: 108

                Row {
                    anchors.left: parent.left
                    anchors.bottom: parent.bottom
                    anchors.leftMargin: 14
                    anchors.bottomMargin: 14
                    spacing: 12

                    SmallButton { label: "-"; onClicked: root.replyGuardSeconds = Math.max(1.0, root.replyGuardSeconds - 0.5) }
                    Rectangle {
                        width: 104
                        height: 36
                        radius: 18
                        color: "#f3efe9"
                        border.color: "#dad3ca"
                        border.width: 1
                        Text {
                            anchors.centerIn: parent
                            text: root.replyGuardSeconds.toFixed(1) + " s"
                            color: "#17171b"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                        }
                    }
                    SmallButton { label: "+"; onClicked: root.replyGuardSeconds = Math.min(8.0, root.replyGuardSeconds + 0.5) }
                }
            }

            Row {
                width: parent.width
                spacing: 12

                ToggleCard {
                    width: (parent.width - 12) / 2
                    label: "Auto-listen"
                    hint: "Reopen the mic after Clive replies"
                    checked: root.autoListen
                    accentColor: root.accentColor
                    onCheckedChanged: root.autoListen = checked
                }
                ToggleCard {
                    width: (parent.width - 12) / 2
                    label: "Interrupt"
                    hint: "Manual interrupt while Clive is speaking"
                    checked: root.bargeIn
                    accentColor: root.accentColor
                    onCheckedChanged: root.bargeIn = checked
                }
            }

            SaveCard {
                width: parent.width
                title: "Save audio settings"
                note: "Saves the input device and reply guard, then restarts the listener automatically."
                actionLabel: "Save"
                onPressed: bridge.saveAudioSettings(root.selectedMic, root.selectedOutput, root.replyGuardSeconds)
            }

            SectionLabel { text: "Device" }
            Row {
                width: parent.width
                spacing: 12

                ActionCard {
                    width: (parent.width - 12) / 2
                    title: "Restart voice"
                    note: "Restart the Clive listener without rebooting the whole device."
                    actionLabel: "Restart"
                    onPressed: bridge.restartVoiceServices()
                }
                ActionCard {
                    width: (parent.width - 12) / 2
                    title: "Reboot device"
                    note: "Restart the full Clive device and bring everything back cleanly."
                    actionLabel: "Reboot"
                    destructive: true
                    onPressed: bridge.rebootDevice()
                }
            }

            ActionCard {
                width: parent.width
                title: "Shut down device"
                note: "Power the Clive device down safely before unplugging it."
                actionLabel: "Shut down"
                destructive: true
                onPressed: bridge.shutdownDevice()
            }

            SectionLabel { text: "Silence Cutoff" }
            Rectangle {
                width: parent.width
                height: 62
                radius: 22
                color: "#fbfaf7"
                border.color: "#e1dbd3"
                border.width: 1

                Text {
                    anchors.left: parent.left
                    anchors.leftMargin: 14
                    anchors.verticalCenter: parent.verticalCenter
                    text: (root.silenceMs / 1000).toFixed(1) + "s"
                    color: root.accentColor
                    font.pixelSize: 12
                    width: 44
                }

                Slider {
                    id: slider
                    anchors.left: parent.left
                    anchors.leftMargin: 58
                    anchors.right: parent.right
                    anchors.rightMargin: 14
                    anchors.verticalCenter: parent.verticalCenter
                    from: 1000
                    to: 6000
                    stepSize: 250
                    value: root.silenceMs
                    onValueChanged: root.silenceMs = value

                    background: Rectangle {
                        x: slider.leftPadding
                        y: slider.topPadding + slider.availableHeight / 2 - height / 2
                        width: slider.availableWidth
                        height: 3
                        radius: 2
                        color: "#d9d3cb"
                        Rectangle {
                            width: slider.visualPosition * parent.width
                            height: parent.height
                            radius: parent.radius
                            color: root.accentColor
                        }
                    }

                    handle: Rectangle {
                        x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
                        y: slider.topPadding + slider.availableHeight / 2 - height / 2
                        width: 16
                        height: 16
                        radius: 8
                        color: root.accentColor
                    }
                }
            }

            SectionLabel { text: "Connection" }
            DetailCard { title: "Host websocket"; body: bridge.hostUrl }
            DetailCard { title: "Selected mic"; body: root.selectedMic }
            DetailCard { title: "Selected output"; body: root.selectedOutput }

            Item { width: 1; height: 28 }
        }
    }

    component SectionLabel: Text {
        color: "#979188"
        font.pixelSize: 11
        font.letterSpacing: 1.3
    }

    component StatusRow: Rectangle {
        property string label: ""
        property string value: ""
        property color valueColor: "#6f746f"
        width: contentColumn.width
        height: 48
        radius: 20
        color: "#fbfaf7"
        border.color: "#e1dbd3"
        border.width: 1
        Text { anchors.left: parent.left; anchors.leftMargin: 14; anchors.verticalCenter: parent.verticalCenter; text: parent.label; color: "#686d75"; font.pixelSize: 12 }
        Text {
            anchors.right: parent.right
            anchors.rightMargin: 14
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width * 0.52
            horizontalAlignment: Text.AlignRight
            elide: Text.ElideRight
            text: parent.value
            color: parent.valueColor
            font.pixelSize: 12
        }
    }

    component ValueCard: Rectangle {
        property string title: ""
        property string body: ""
        property int fixedHeight: 88
        width: contentColumn.width
        height: fixedHeight
        radius: 22
        color: "#fbfaf7"
        border.color: "#e1dbd3"
        border.width: 1
        Text { anchors.left: parent.left; anchors.top: parent.top; anchors.leftMargin: 14; anchors.topMargin: 12; text: parent.title; color: "#17171b"; font.pixelSize: 13; font.weight: Font.DemiBold }
        Text { anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.leftMargin: 14; anchors.rightMargin: 14; anchors.topMargin: 34; text: parent.body; color: "#7b766f"; font.pixelSize: 11; wrapMode: Text.WordWrap }
    }

    component ToggleCard: Rectangle {
        id: toggleCard
        property string label: ""
        property string hint: ""
        property bool checked: false
        property color accentColor: "#596c84"
        height: 124
        radius: 22
        color: "#fbfaf7"
        border.color: "#e1dbd3"
        border.width: 1

        Text { anchors.left: parent.left; anchors.top: parent.top; anchors.leftMargin: 14; anchors.topMargin: 14; text: toggleCard.label; color: "#17171b"; font.pixelSize: 13; font.weight: Font.DemiBold }
        Text {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            anchors.topMargin: 38
            text: toggleCard.hint
            color: "#7b766f"
            font.pixelSize: 11
            wrapMode: Text.WordWrap
        }

        Rectangle {
            anchors.left: parent.left
            anchors.bottom: parent.bottom
            anchors.leftMargin: 14
            anchors.bottomMargin: 14
            width: 56
            height: 30
            radius: 15
            color: toggleCard.checked ? toggleCard.accentColor : "#d6d1ca"

            Rectangle {
                x: toggleCard.checked ? 28 : 2
                y: 2
                width: 26
                height: 26
                radius: 13
                color: "white"
            }

            MouseArea {
                anchors.fill: parent
                onClicked: toggleCard.checked = !toggleCard.checked
            }
        }
    }

    component SaveCard: Rectangle {
        id: saveCard
        signal pressed
        property string title: ""
        property string note: ""
        property string actionLabel: "Save"
        width: contentColumn.width
        height: 86
        radius: 22
        color: Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.12)
        border.color: Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.25)
        border.width: 1
        Text { anchors.left: parent.left; anchors.top: parent.top; anchors.leftMargin: 14; anchors.topMargin: 14; text: saveCard.title; color: "#17171b"; font.pixelSize: 13; font.weight: Font.DemiBold }
        Text { anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.leftMargin: 14; anchors.rightMargin: 108; anchors.topMargin: 38; text: saveCard.note; color: "#6f746f"; font.pixelSize: 11; wrapMode: Text.WordWrap }
        Rectangle {
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            anchors.rightMargin: 14
            width: 88
            height: 38
            radius: 19
            color: root.accentColor
            Text { anchors.centerIn: parent; text: saveCard.actionLabel; color: "white"; font.pixelSize: 12; font.weight: Font.DemiBold }
            MouseArea { anchors.fill: parent; onClicked: saveCard.pressed() }
        }
    }

    component ActionCard: Rectangle {
        id: actionCard
        signal pressed
        property string title: ""
        property string note: ""
        property string actionLabel: "Run"
        property bool destructive: false
        height: 108
        radius: 22
        color: destructive ? "#fbf1ef" : "#fbfaf7"
        border.color: destructive ? "#e5c3bc" : "#e1dbd3"
        border.width: 1

        Text { anchors.left: parent.left; anchors.top: parent.top; anchors.leftMargin: 14; anchors.topMargin: 14; text: actionCard.title; color: destructive ? "#8d3f33" : "#17171b"; font.pixelSize: 13; font.weight: Font.DemiBold }
        Text { anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.leftMargin: 14; anchors.rightMargin: 14; anchors.topMargin: 38; text: actionCard.note; color: "#6f746f"; font.pixelSize: 11; wrapMode: Text.WordWrap }
        Rectangle {
            anchors.left: parent.left
            anchors.bottom: parent.bottom
            anchors.leftMargin: 14
            anchors.bottomMargin: 14
            width: 92
            height: 34
            radius: 17
            color: destructive ? "#d66d59" : root.accentColor
            Text { anchors.centerIn: parent; text: actionCard.actionLabel; color: "white"; font.pixelSize: 12; font.weight: Font.DemiBold }
            MouseArea { anchors.fill: parent; onClicked: actionCard.pressed() }
        }
    }

    component SmallButton: Rectangle {
        property string label: ""
        signal clicked
        width: 36
        height: 36
        radius: 18
        color: "#f3efe9"
        border.color: "#dad3ca"
        border.width: 1
        Text { anchors.centerIn: parent; text: parent.label; color: "#17171b"; font.pixelSize: 15; font.weight: Font.DemiBold }
        MouseArea { anchors.fill: parent; onClicked: parent.clicked() }
    }

    component DetailCard: Rectangle {
        id: detailCard
        property string title: ""
        property string body: ""
        width: contentColumn.width
        radius: 22
        color: "#fbfaf7"
        border.color: "#e1dbd3"
        border.width: 1
        implicitHeight: bodyText.paintedHeight + 44
        Column {
            anchors.fill: parent
            anchors.margins: 14
            spacing: 6
            Text { text: detailCard.title; color: "#17171b"; font.pixelSize: 12; font.weight: Font.DemiBold }
            Text { id: bodyText; width: parent.width; text: detailCard.body; color: "#72777f"; font.pixelSize: 11; wrapMode: Text.WrapAnywhere; lineHeight: 1.35 }
        }
    }
}
