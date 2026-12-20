"""機能のタイル（大きなアイコン・名前・説明・ON/OFF）と、クリックで開く設定ポップアップ。"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QPushButton, QScrollArea, QSizePolicy,
                               QVBoxLayout, QWidget)

from .basics import PlainLabel, hline
from .card import Rows
from .help_badge import HelpBadge
from .feature_icons import FeatureIcon


def _set_off(w: QWidget, off: bool) -> None:
    """QSS の [off="true"]（文字色を淡くする）を切り替える。グラフィックエフェクトは render() で崩れるので使わない。"""
    w.setProperty("off", "true" if off else "false")
    w.style().unpolish(w); w.style().polish(w)


class FeatureTile(QFrame):
    """タイル全体がボタン（クリック・Enter・Space で clicked）。右上のトグルだけは別に動く。"""
    clicked = Signal()
    MIN_WIDTH = 176

    def __init__(self, key: str, title: str, desc: str, toggle: QWidget, open_text: str,
                 parent: QWidget | None = None, help: str = "") -> None:
        super().__init__(parent)
        self.key = key
        self.setObjectName("tile")
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(176)
        # 列幅を文字量で変えない（折り返しラベルの推奨幅に引っ張られて 1 列目だけ広くなるのを防ぐ）。
        # 幅はグリッドの列の伸縮（均等）だけで決める。
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(self.MIN_WIDTH)
        self.toggle = toggle
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 12); lay.setSpacing(6)
        top = QHBoxLayout(); top.setSpacing(8)
        self.icon = FeatureIcon(key, 56)
        top.addWidget(self.icon, 0, Qt.AlignTop)
        top.addStretch(1)
        top.addWidget(toggle, 0, Qt.AlignTop)
        lay.addLayout(top)
        lay.addSpacing(4)
        self.title = PlainLabel(title, "card_title")
        self.title.setWordWrap(True)
        self.desc = PlainLabel(desc, "muted")
        self.desc.setMaximumHeight(self.desc.fontMetrics().lineSpacing() * 3 + 4)
        self.desc.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        trow = QHBoxLayout(); trow.setSpacing(6)
        trow.addWidget(self.title, 0, Qt.AlignVCenter)
        self.help = HelpBadge(help) if help else None
        if self.help:
            trow.addWidget(self.help, 0, Qt.AlignVCenter)
        trow.addStretch(1)
        lay.addLayout(trow)
        lay.addWidget(self.desc, 1)
        bottom = QHBoxLayout(); bottom.setSpacing(6)
        self.status = PlainLabel("", "muted")
        self.status.setWordWrap(False)
        self.more = PlainLabel(open_text + " ›", "muted")
        self.more.setWordWrap(False)
        bottom.addWidget(self.status, 1); bottom.addWidget(self.more, 0, Qt.AlignRight)
        lay.addLayout(bottom)

    def set_status(self, text: str) -> None:
        self.status.setText(text)

    def set_active(self, on: bool) -> None:
        """機能が OFF のときは、アイコン・名前・説明を淡くする（トグルはそのまま）。"""
        self.icon.set_active(on)
        _set_off(self.title, not on)
        _set_off(self.desc, not on)

    def mouseReleaseEvent(self, e) -> None:      # noqa: N802
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(e)

    def keyPressEvent(self, e) -> None:          # noqa: N802
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.clicked.emit()
            return
        super().keyPressEvent(e)


class FeatureDialog(QDialog):
    """機能の設定ポップアップ。中身は Rows（row/add/add_layout）。変更は即時反映で、閉じるボタンだけ。"""
    WIDTH = 580

    def __init__(self, key: str, title: str, desc: str, toggle: QWidget, close_text: str,
                 parent: QWidget | None = None, help: str = "") -> None:
        super().__init__(parent)
        self.key = key
        self.setObjectName("feature_dialog")
        self.setWindowTitle(title)
        self.setModal(False)
        self.setMinimumWidth(self.WIDTH)
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 16); root.setSpacing(12)
        head = QHBoxLayout(); head.setSpacing(14)
        self.icon = FeatureIcon(key, 44)
        head.addWidget(self.icon, 0, Qt.AlignTop)
        texts = QVBoxLayout(); texts.setSpacing(2)
        self.title = PlainLabel(title, "title")
        self.desc = PlainLabel(desc, "muted")
        self.status = PlainLabel("", "muted")
        self.status.setVisible(False)
        trow = QHBoxLayout(); trow.setSpacing(6)
        trow.addWidget(self.title)
        if help:
            trow.addWidget(HelpBadge(help))
        trow.addStretch(1)
        texts.addLayout(trow); texts.addWidget(self.desc); texts.addWidget(self.status)
        head.addLayout(texts, 1)
        head.addWidget(toggle, 0, Qt.AlignTop)
        root.addLayout(head)
        root.addWidget(hline())
        self.rows = Rows()
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setWidget(self.rows)
        root.addWidget(self.scroll, 1)
        foot = QHBoxLayout()
        foot.addStretch(1)
        self.close_btn = QPushButton(close_text)
        self.close_btn.setProperty("role", "accent")
        self.close_btn.setDefault(True)
        self.close_btn.clicked.connect(self.close)
        foot.addWidget(self.close_btn)
        root.addLayout(foot)

    # Rows と同じ書き方で本体を組み立てる（FeaturesPage の構築コードはこれを呼ぶ）
    def row(self, label: str, widget: QWidget, hint: str = "") -> None:
        self.rows.row(label, widget, hint)

    def add(self, widget: QWidget) -> None:
        self.rows.add(widget)

    def add_layout(self, layout) -> None:
        self.rows.add_layout(layout)

    def set_status(self, text: str) -> None:
        self.status.setText(text)
        self.status.setVisible(bool(text))

    def set_body_enabled(self, on: bool) -> None:
        self.scroll.setEnabled(on)
        self.icon.set_active(on)

    def present(self) -> None:
        """初回は内容の高さに合わせる（最大 640）。以降は前回のサイズ。"""
        if not getattr(self, "_sized", False):
            self._sized = True
            self.rows.adjustSize()
            h = self.rows.sizeHint().height() + 170
            self.resize(self.WIDTH, max(300, min(640, h)))
        self.show()
        self.raise_()
        self.activateWindow()
