import os
import threading
import urllib.request
from typing import Any

from PyQt6.QtCore import Qt  # type: ignore
from PyQt6.QtGui import QIcon, QPixmap  # type: ignore

from rolltv.info import info


class Flags:
    def __init__(self, player: Any) -> None:
        self.player = player
        self.flag_images: dict[str, QIcon] = {}

        # Stands in for a missing flag so every sidebar row lines up.
        blank = QPixmap(24, 18)
        blank.fill(Qt.GlobalColor.transparent)
        self.blank_icon = QIcon(blank)

        self.flag_dir = os.path.expanduser(f"~/.config/{info.name}/flags")
        os.makedirs(self.flag_dir, exist_ok=True)

    def get_path(self, c_code: str) -> str:
        return os.path.join(self.flag_dir, f"{c_code}.png")

    def download_flag(self, c_code: str, flag_path: str) -> bool:
        url = f"https://flagcdn.com/24x18/{c_code}.png"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})

        with urllib.request.urlopen(req, timeout=3) as response:
            if response.status == 200:
                raw = response.read()
                tmp_path = f"{flag_path}.{threading.get_ident()}.tmp"

                try:
                    with open(tmp_path, "wb") as f:
                        f.write(raw)

                    os.replace(tmp_path, flag_path)
                    return True
                except Exception:
                    if os.path.exists(tmp_path):
                        try:
                            os.remove(tmp_path)
                        except OSError:
                            pass

                    raise

        return False

    def load_or_fetch(self, c_code: str, expected_name: str) -> None:
        flag_path = self.get_path(c_code)

        if not os.path.exists(flag_path):
            try:
                if not self.download_flag(c_code, flag_path):
                    self.player.schedule_ui(self.clear_if_expected, expected_name)
                    return
            except Exception:
                self.player.schedule_ui(self.clear_if_expected, expected_name)
                return

        self.player.schedule_ui(self.apply, flag_path, expected_name)

    def apply(self, flag_path: str, expected_name: str) -> None:
        if self.player.current_channel_name != expected_name:
            return

        pixmap = QPixmap(flag_path)

        if pixmap.isNull():
            self.clear()
            return

        self.player.current_flag_img = pixmap
        self.player.flag_label.setPixmap(pixmap)

    def load_icon(self, c_code: str) -> QIcon | None:
        """Return the cached sidebar icon for a flag that is already on disk."""

        if c_code not in self.flag_images:
            pixmap = QPixmap(self.get_path(c_code))

            if pixmap.isNull():
                return None

            self.flag_images[c_code] = QIcon(pixmap)

        return self.flag_images[c_code]

    def clear_if_expected(self, expected_name: str) -> None:
        if self.player.current_channel_name == expected_name:
            self.clear()

    def clear(self) -> None:
        self.player.current_flag_img = None
        self.player.flag_label.clear()

    def fetch_only(self, c_code: str) -> None:
        flag_path = self.get_path(c_code)

        if not os.path.exists(flag_path):
            try:
                if self.download_flag(c_code, flag_path):

                    def update_images() -> None:
                        if self.load_icon(c_code) is None:
                            return

                        if self.player.active_sidebar:
                            self.player.update_sidebar()

                    self.player.schedule_ui(update_images)
            except Exception:
                pass
