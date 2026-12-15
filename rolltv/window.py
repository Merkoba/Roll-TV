from typing import Any

from PyQt6.QtCore import QEvent, QObject, Qt, pyqtSignal  # type: ignore
from PyQt6.QtGui import (  # type: ignore
    QCloseEvent,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QWheelEvent,
)
from PyQt6.QtWidgets import QLabel, QMainWindow, QPushButton, QWidget  # type: ignore


# Carries callables from worker threads over to the UI thread.
class Bridge(QObject):  # type: ignore
    call = pyqtSignal(object)


# A label that reports left clicks.
class ClickLabel(QLabel):  # type: ignore
    clicked = pyqtSignal()

    def mousePressEvent(self, ev: QMouseEvent | None) -> None:
        if ev is not None and ev.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()


class ElidedLabel(ClickLabel):
    """A clickable label that ends in an ellipsis when its text doesn't fit."""

    def paintEvent(self, a0: QPaintEvent | None) -> None:
        metrics = self.fontMetrics()

        text = metrics.elidedText(
            self.text(), Qt.TextElideMode.ElideRight, self.width()
        )

        painter = QPainter(self)
        painter.drawText(self.rect(), self.alignment(), text)
        painter.end()


class HoverButton(QPushButton):  # type: ignore
    """A button that shows a different text while the pointer is over it."""

    def __init__(self, text: str, hover_text: str) -> None:
        super().__init__(text)
        self.normal_text = text
        self.hover_text = hover_text

    def enterEvent(self, event: Any) -> None:
        self.setText(self.hover_text)
        super().enterEvent(event)

    def leaveEvent(self, a0: QEvent | None) -> None:
        self.setText(self.normal_text)
        super().leaveEvent(a0)


class VideoFrame(QWidget):  # type: ignore
    """Native widget that an mpv instance renders into.

    mpv's own window normally covers the frame and takes the mouse input, so
    these handlers only matter where the frame itself is exposed.
    """

    def __init__(self, player: Any, parent: QWidget) -> None:
        super().__init__(parent)
        self.player = player
        self.setObjectName("video_frame")

        # mpv needs a real window handle, but the rest of the UI should stay
        # non-native so Qt keeps drawing it into the top-level window.
        self.setAttribute(Qt.WidgetAttribute.WA_DontCreateNativeAncestors)
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)

    def wheelEvent(self, a0: QWheelEvent | None) -> None:
        if a0 is None:
            return

        delta = a0.angleDelta().y()

        if delta > 0:
            self.player.volume_up()
        elif delta < 0:
            self.player.volume_down()

    def mousePressEvent(self, a0: QMouseEvent | None) -> None:
        if a0 is not None and a0.button() == Qt.MouseButton.RightButton:
            self.player.toggle_pause()

    def mouseDoubleClickEvent(self, a0: QMouseEvent | None) -> None:
        if a0 is not None and a0.button() == Qt.MouseButton.LeftButton:
            self.player.toggle_maximize()


class Window(QMainWindow):  # type: ignore
    """Main window. Forwards window-wide input to the player."""

    def __init__(self, player: Any) -> None:
        super().__init__()
        self.player = player
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def watch_input(self) -> None:
        """Watch the native window, which sees every key and click exactly once
        and before any child widget does."""

        self.winId()
        handle = self.windowHandle()

        if handle is not None:
            handle.installEventFilter(self)

    def eventFilter(self, a0: QObject | None, a1: QEvent | None) -> bool:
        if a1 is None or self.player.closing:
            return False

        kind = a1.type()

        if kind == QEvent.Type.KeyPress and isinstance(a1, QKeyEvent):
            return bool(self.player.on_key_press(a1))

        if kind == QEvent.Type.KeyRelease and isinstance(a1, QKeyEvent):
            self.player.on_key_release(a1)
        elif kind == QEvent.Type.MouseButtonPress and isinstance(a1, QMouseEvent):
            self.player.on_global_click(a1)

        return False

    def changeEvent(self, a0: QEvent | None) -> None:
        super().changeEvent(a0)
        lost_focus = a0 is not None and a0.type() == QEvent.Type.ActivationChange

        # A key release never arrives once the window is inactive.
        if lost_focus and not self.isActiveWindow():
            self.player.cancel_scroll()

    def closeEvent(self, a0: QCloseEvent | None) -> None:
        self.player.shutdown()

        if a0 is not None:
            a0.accept()
