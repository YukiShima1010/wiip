"""「？」ヘルプ部品: 小さな丸に ? を描き、ホバー・クリック・キー操作で説明をその場に出す。"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QToolTip, QWidget

SIZE = 16


class HelpBadge(QWidget):
    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.text = text
        self.setFixedSize(SIZE, SIZE)
        self.setFocusPolicy(Qt.TabFocus)
        self.setCursor(Qt.WhatsThisCursor)
        self.setToolTip(text)
        self.setAccessibleName(text)
        self.setAttribute(Qt.WA_Hover, True)
        self._hot = False

    def show_help(self) -> None:
        tip = self.text.replace("&", "&amp;").replace("<", "&lt;")
        QToolTip.showText(self.mapToGlobal(QPoint(0, SIZE + 2)), f"<p style='white-space:pre-wrap'>{tip}</p>", self)

    def enterEvent(self, e) -> None:             # noqa: N802
        self._hot = True
        self.update()
        self.show_help()
        super().enterEvent(e)

    def leaveEvent(self, e) -> None:             # noqa: N802
        self._hot = False
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e) -> None:        # noqa: N802
        self.show_help()
        e.accept()                               # 親（タイル）のクリックにしない

    def mouseReleaseEvent(self, e) -> None:      # noqa: N802
        e.accept()

    def keyPressEvent(self, e) -> None:          # noqa: N802
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.show_help()
            return
        super().keyPressEvent(e)

    def paintEvent(self, _e) -> None:            # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        col = self.palette().windowText().color()
        a = 200 if (self._hot or self.hasFocus()) else 130
        c = QColor(col.red(), col.green(), col.blue(), a)
        p.setPen(QPen(c, 1.2))
        p.setBrush(Qt.NoBrush)
        r = QRectF(1, 1, SIZE - 2, SIZE - 2)
        p.drawEllipse(r)
        f = QFont(self.font()); f.setPixelSize(11); f.setBold(True)
        p.setFont(f)
        p.drawText(r, Qt.AlignCenter, "?")
