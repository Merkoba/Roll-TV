from typing import Any

from PyQt6.QtCore import QSize, Qt  # type: ignore
from PyQt6.QtWidgets import (  # type: ignore
    QFrame,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QVBoxLayout,
)

from rolltv.info import info
from rolltv.window import HoverButton


class Sidebar:
    """Builds the left menu and the right channel list. The player places them."""

    def __init__(self, player: Any) -> None:
        self.player = player
        self.create_menu_sidebar()
        self.create_main_sidebar()

    def create_menu_sidebar(self) -> None:
        self.player.menu_sidebar_frame = QFrame()
        self.player.menu_sidebar_frame.setObjectName("menu_sidebar")
        self.player.menu_sidebar_frame.setFixedWidth(200)
        self.menu_layout = QVBoxLayout(self.player.menu_sidebar_frame)
        self.menu_layout.setContentsMargins(8, 8, 8, 12)
        self.menu_layout.setSpacing(2)
        self.main_menu_item("Toggle FX", self.player.toggle_sound_fx)
        self.main_menu_item("Toggle Status", self.player.toggle_status)
        self.menu_separator()
        self.main_menu_item("Save 30 Seconds", lambda: self.player.save_capture(30))
        self.main_menu_item("Save 60 Seconds", lambda: self.player.save_capture(60))
        self.main_menu_item("Save 5 Minutes", lambda: self.player.save_capture(300))
        self.main_menu_item("Save 10 Minutes", lambda: self.player.save_capture(600))
        self.menu_separator()
        exit_btn = HoverButton("Exit", "Exit (Bye!)")
        self.main_menu_item("Exit", self.player.exit_app, exit_btn)
        self.menu_layout.addStretch(1)
        self.player.sidebar_version_label = QLabel(f"v{info.version}")
        self.player.sidebar_version_label.setObjectName("version_label")
        self.menu_layout.addWidget(self.player.sidebar_version_label)

    def menu_separator(self) -> None:
        """Add a thin line between groups of menu entries."""
        line = QFrame()
        line.setObjectName("menu_separator")
        self.menu_layout.addSpacing(6)
        self.menu_layout.addWidget(line)
        self.menu_layout.addSpacing(6)

    def main_menu_item(
        self, text: str, command: Any, btn: QPushButton | None = None
    ) -> QPushButton:
        """Add an entry to the left menu, optionally using a ready-made button."""

        if btn is None:
            btn = QPushButton(text)

        btn.setObjectName("menu_item")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn.clicked.connect(lambda: command())
        self.menu_layout.addWidget(btn)
        return btn

    def create_main_sidebar(self) -> None:
        self.player.sidebar_frame = QFrame()
        self.player.sidebar_frame.setObjectName("sidebar")
        self.player.sidebar_frame.setFixedWidth(300)
        layout = QVBoxLayout(self.player.sidebar_frame)
        layout.setContentsMargins(10, 10, 6, 10)
        layout.setSpacing(8)
        self.player.sidebar_filter_entry = QLineEdit()
        self.player.sidebar_filter_entry.setPlaceholderText("Filter")

        self.player.sidebar_filter_entry.textChanged.connect(
            self.player.on_sidebar_filter_change
        )

        layout.addWidget(self.player.sidebar_filter_entry)
        self.player.sidebar_listbox = QListWidget()
        self.player.sidebar_listbox.setIconSize(QSize(24, 18))

        # The player drives the selection from the keyboard, so the list never
        # takes focus itself.
        self.player.sidebar_listbox.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self.player.sidebar_listbox.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self.player.sidebar_listbox.itemClicked.connect(self.player.on_sidebar_click)
        layout.addWidget(self.player.sidebar_listbox, 1)
