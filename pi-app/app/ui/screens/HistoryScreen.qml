import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Item {
    id: root

    property color accentColor: parent.accentColor || "#596c84"

    Rectangle { anchors.fill: parent; color: "transparent" }

    Rectangle {
        anchors.fill: parent
        anchors.margins: 18
        radius: 34
        color: "#f8f6f2"
        border.color: "#d8d2ca"
        border.width: 1
    }

    Row {
        id: header
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.topMargin: 34
        anchors.leftMargin: 38
        anchors.rightMargin: 38
        spacing: 12

        Text {
            text: "Recent"
            color: "#17171b"
            font.pixelSize: 22
            font.weight: Font.DemiBold
        }

        Rectangle {
            height: 1
            width: parent.width - 100
            color: "#ddd7cf"
            anchors.verticalCenter: parent.verticalCenter
        }
    }

    ListView {
        id: historyList
        anchors.top: header.bottom
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.topMargin: 14
        anchors.leftMargin: 38
        anchors.rightMargin: 38
        anchors.bottomMargin: 42
        clip: true
        spacing: 12
        model: bridge.history

        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        delegate: Column {
            width: historyList.width
            spacing: 4

            Text {
                text: modelData.role === "user" ? "You" : "Clive"
                color: modelData.role === "user" ? "#8d877f" : root.accentColor
                font.pixelSize: 11
                font.letterSpacing: 1.2
                anchors.right: modelData.role === "user" ? parent.right : undefined
            }

            Rectangle {
                width: Math.min(parent.width * 0.86, msgText.implicitWidth + 34)
                height: msgText.implicitHeight + 20
                radius: 22
                anchors.right: modelData.role === "user" ? parent.right : undefined
                color: modelData.role === "user" ? "#f1eee8" : "#ffffff"
                border.color: modelData.role === "user"
                    ? "#dfd8d0"
                    : Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.22)
                border.width: 1

                Text {
                    id: msgText
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.leftMargin: 14
                    anchors.rightMargin: 14
                    anchors.topMargin: 10
                    text: modelData.text
                    color: modelData.role === "user" ? "#585c64" : "#17171b"
                    font.pixelSize: 14
                    wrapMode: Text.WordWrap
                    lineHeight: 1.32
                }
            }
        }

        onCountChanged: positionViewAtEnd()
    }

    Column {
        anchors.centerIn: parent
        spacing: 8
        visible: bridge.history.length === 0

        Text {
            text: "No conversation yet"
            color: "#9d978e"
            font.pixelSize: 14
            anchors.horizontalCenter: parent.horizontalCenter
        }
        Text {
            text: "Replies will appear here once you start talking."
            color: "#b0aaa2"
            font.pixelSize: 11
            anchors.horizontalCenter: parent.horizontalCenter
        }
    }
}
