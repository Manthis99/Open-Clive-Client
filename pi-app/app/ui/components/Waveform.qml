/**
 * Waveform.qml — Animated bar waveform visualiser.
 *
 * Each bar is a rounded rectangle whose height tracks a [0.0–1.0] value
 * from bridge.waveformData. Color and minimum height are configurable.
 */

import QtQuick 2.15

Item {
    id: root

    property var    barData:    []
    property color  barColor:   "#4a7fc4"
    property int    barCount:   22
    property real   barWidth:   7
    property real   barSpacing: 5
    property real   minFraction: 0.12   // bars never go below 12% of height

    implicitWidth:  barCount * (barWidth + barSpacing) - barSpacing
    implicitHeight: 100

    Row {
        anchors.centerIn: parent
        spacing: root.barSpacing

        Repeater {
            model: root.barCount

            Rectangle {
                width:  root.barWidth
                radius: root.barWidth / 2
                color:  root.barColor

                property real level: (root.barData && index < root.barData.length)
                                     ? Math.max(root.minFraction, root.barData[index])
                                     : root.minFraction

                height: level * root.implicitHeight
                anchors.verticalCenter: parent.verticalCenter

                Behavior on height {
                    NumberAnimation { duration: 80; easing.type: Easing.OutQuad }
                }
                Behavior on color {
                    ColorAnimation { duration: 300 }
                }
            }
        }
    }
}
