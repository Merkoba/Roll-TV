from typing import Any

from PyQt6.QtCore import Qt  # type: ignore
from PyQt6.QtWidgets import (  # type: ignore
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QSizePolicy,
)

from rolltv.data import data
from rolltv.info import info
from rolltv.window import ClickLabel, ElidedLabel


class Topbar:
    def __init__(self, player: Any) -> None:
        self.player = player
        self.name_space = 20
        self.create_topbar()

    def make_button(self, text: str, command: Any, tip: str) -> QPushButton:
        """Add a button to the right side of the bar."""
        btn = QPushButton(text)
        btn.setToolTip(tip)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn.clicked.connect(lambda: command())
        self.layout.addSpacing(10)
        self.layout.addWidget(btn)
        return btn

    def create_topbar(self) -> None:
        self.player.top_frame = QFrame()
        self.player.top_frame.setObjectName("top_frame")

        # The bar must not set a minimum window width. In a narrow window its
        # contents get squeezed instead.
        self.player.top_frame.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed
        )

        self.layout = QHBoxLayout(self.player.top_frame)
        self.layout.setContentsMargins(self.name_space, 10, self.name_space, 10)
        self.layout.setSpacing(0)
        self.player.menu_btn = ClickLabel(info.full_name)
        self.player.menu_btn.setObjectName("menu_btn")
        self.player.menu_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.player.menu_btn.clicked.connect(self.player.toggle_menu)
        self.layout.addWidget(self.player.menu_btn)
        self.layout.addSpacing(self.name_space)
        self.player.name_label = ElidedLabel(self.player.current_channel_name)
        self.player.name_label.setObjectName("name_label")
        self.player.name_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.player.name_label.clicked.connect(self.player.cancel_tuning)

        # Let a long channel name shrink instead of forcing the window wider,
        # but never so far that it disappears.
        self.player.name_label.setMinimumWidth(120)

        self.layout.addWidget(self.player.name_label)
        self.layout.addSpacing(self.name_space)
        self.player.flag_label = ClickLabel()
        self.player.flag_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.player.flag_label.clicked.connect(self.player.cancel_tuning)
        self.layout.addWidget(self.player.flag_label)
        self.layout.addStretch(1)
        self.layout.addSpacing(self.name_space)
        self.player.country_entry = QLineEdit(self.player.saved_country())
        self.player.country_entry.setPlaceholderText(self.player.country_placeholder)
        self.player.country_entry.setFixedWidth(170)
        self.player.country_entry.textChanged.connect(self.player.on_country_var_change)
        self.player.country_entry.returnPressed.connect(self.player.on_country_return)
        self.player.country_entry.editingFinished.connect(self.player.save_data)
        self.layout.addWidget(self.player.country_entry)
        self.layout.addSpacing(10)
        self.player.lang_cb = QComboBox()

        self.player.lang_cb.addItems(
            [data.any_language, *self.player.display_languages]
        )

        self.player.lang_cb.setFixedWidth(150)
        saved_lang = self.player.saved_data.get("language", data.any_language)
        lang_index = self.player.lang_cb.findText(saved_lang)

        if lang_index >= 0:
            self.player.lang_cb.setCurrentIndex(lang_index)

        self.player.lang_cb.activated.connect(self.player.on_language_selected)
        self.layout.addWidget(self.player.lang_cb)

        self.player.copy_btn = self.make_button(
            "Copy", self.player.copy_link, "Copy the stream URL"
        )

        self.player.paste_btn = self.make_button(
            "Paste", self.player.paste_link, "Play the stream URL in the clipboard"
        )

        self.player.world_btn = self.make_button(
            "World", self.player.toggle_globe, "Pick a country on the globe"
        )

        self.player.country_btn = self.make_button(
            "Country", self.player.toggle_country, "Channels of this country"
        )

        self.player.history_btn = self.make_button(
            "History", self.player.toggle_history, "Channels you watched"
        )

        # These two stay highlighted while their sidebar is open.
        self.player.country_btn.setCheckable(True)
        self.player.history_btn.setCheckable(True)

        self.player.play_btn = self.make_button(
            "Roll", self.player.play_random, "Tune to a random channel"
        )

        self.player.play_btn.setObjectName("play_btn")
        self.player.root_layout.addWidget(self.player.top_frame)
