from typing import Any

from rolltv.data import data


def font_css(font: tuple[Any, ...]) -> str:
    """Turn a (family, size, *modifiers) font tuple into stylesheet declarations."""
    weight = "bold" if "bold" in font[2:] else "normal"
    return f"font-family: '{font[0]}'; font-size: {font[1]}pt; font-weight: {weight};"


def build_stylesheet() -> str:
    """Application-wide stylesheet, built from the colors and fonts in data."""

    return f"""
        QWidget {{
            background-color: {data.bg_color};
            color: {data.fg_color};
            {font_css(data.font_ui)}
        }}

        QLabel {{
            background: transparent;
        }}

        QToolTip {{
            background-color: {data.surface_color};
            color: {data.fg_color};
            border: 1px solid {data.border_hover};
            padding: 4px 8px;
        }}

        QFrame#top_frame {{
            background-color: {data.panel_bg};
            border-bottom: 1px solid {data.border_color};
        }}

        QLabel#menu_btn {{
            color: {data.accent_color};
            {font_css(data.name_font)}
        }}

        QLabel#menu_btn:hover {{
            color: {data.accent_hover};
        }}

        QLabel#name_label {{
            {font_css(data.name_font)}
        }}

        QFrame#status {{
            background-color: {data.panel_bg};
            border-top: 1px solid {data.border_color};
        }}

        QLabel#status_label {{
            color: {data.muted_fg};
            {font_css(data.status_font)}
        }}

        QLabel#version_label {{
            color: {data.muted_fg};
            padding-left: 12px;
        }}

        QFrame#menu_sidebar {{
            background-color: {data.panel_bg};
            border-right: 1px solid {data.border_color};
        }}

        QFrame#sidebar {{
            background-color: {data.panel_bg};
            border-left: 1px solid {data.border_color};
        }}

        QFrame#menu_separator {{
            background-color: {data.border_color};
            border: none;
            max-height: 1px;
            min-height: 1px;
        }}

        QWidget#video, QWidget#video_frame {{
            background-color: black;
        }}

        QPushButton {{
            background-color: {data.surface_color};
            border: 1px solid {data.border_color};
            border-radius: {data.radius}px;
            padding: 5px 14px;
            font-weight: bold;
        }}

        QPushButton:hover {{
            background-color: {data.surface_hover};
            border-color: {data.border_hover};
        }}

        QPushButton:checked {{
            background-color: {data.checked_bg};
            border-color: {data.accent_color};
            color: {data.accent_color};
        }}

        QPushButton:pressed {{
            background-color: {data.accent_color};
            border-color: {data.accent_color};
            color: {data.bg_color};
        }}

        QPushButton#play_btn {{
            background-color: {data.accent_color};
            border-color: {data.accent_color};
            color: {data.bg_color};
            padding: 5px 20px;
        }}

        QPushButton#play_btn:hover, QPushButton#play_btn[flash="true"] {{
            background-color: {data.accent_hover};
            border-color: {data.accent_hover};
        }}

        QPushButton#play_btn:pressed {{
            background-color: {data.fg_color};
            border-color: {data.fg_color};
        }}

        QPushButton#menu_item {{
            background-color: transparent;
            border: none;
            padding: 8px 12px;
            text-align: left;
            font-weight: normal;
        }}

        QPushButton#menu_item:hover {{
            background-color: {data.surface_color};
            color: {data.accent_color};
        }}

        QPushButton#menu_item:pressed {{
            background-color: {data.surface_hover};
            color: {data.accent_color};
        }}

        QLineEdit, QComboBox {{
            background-color: {data.input_bg};
            border: 1px solid {data.border_color};
            border-radius: {data.radius}px;
            padding: 5px 10px;
            selection-background-color: {data.list_select_bg};
            selection-color: {data.fg_color};
        }}

        QLineEdit:hover, QComboBox:hover {{
            border-color: {data.border_hover};
        }}

        QLineEdit:focus, QComboBox:focus, QComboBox:on {{
            border-color: {data.accent_color};
        }}

        QComboBox::drop-down {{
            border: none;
            width: 24px;
        }}

        QComboBox::down-arrow {{
            image: none;
            width: 0;
            height: 0;
            border-left: 4px solid {data.input_bg};
            border-right: 4px solid {data.input_bg};
            border-top: 5px solid {data.muted_fg};
        }}

        QComboBox QAbstractItemView {{
            background-color: {data.panel_bg};
            border: 1px solid {data.border_hover};
            padding: 4px;
            selection-background-color: {data.checked_bg};
            selection-color: {data.accent_color};
            outline: 0;
        }}

        QComboBox QAbstractItemView::item {{
            min-height: 26px;
            padding-left: 6px;
        }}

        QListWidget {{
            background-color: {data.panel_bg};
            border: none;
            outline: 0;
        }}

        QListWidget::item {{
            height: 28px;
            padding-left: 6px;
            border-radius: 4px;
        }}

        QListWidget::item:hover {{
            background-color: {data.surface_color};
        }}

        QListWidget::item:selected {{
            background-color: {data.list_select_bg};
            color: {data.fg_color};
        }}

        QScrollBar:vertical {{
            background: transparent;
            width: 8px;
            margin: 0;
        }}

        QScrollBar::handle:vertical {{
            background: {data.scrollbar_color};
            border-radius: 4px;
            min-height: 28px;
        }}

        QScrollBar::handle:vertical:hover {{
            background: {data.scrollbar_hover};
        }}

        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0;
        }}

        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
            background: none;
        }}
    """
