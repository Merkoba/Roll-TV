import os
import time
import datetime as dt
import mpv  # type: ignore
import threading
from typing import TYPE_CHECKING, Any

from PyQt6.QtCore import Qt, QTimer  # type: ignore
from PyQt6.QtGui import QKeyEvent, QMouseEvent, QPixmap  # type: ignore
from PyQt6.QtWidgets import (  # type: ignore
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStackedLayout,
    QVBoxLayout,
    QWidget,
)

from rolltv.utils import utils
from rolltv.data import data
from rolltv.info import info
from rolltv.args import args
from rolltv.sidebar import Sidebar
from rolltv.topbar import Topbar
from rolltv.store import store
from rolltv.ipc import IPCListener
from rolltv.flags import Flags
from rolltv.status import Status
from rolltv.tuner import Tuner
from rolltv.sound import sound
from rolltv.window import Bridge, ClickLabel, ElidedLabel, VideoFrame, Window

if TYPE_CHECKING:
    from rolltv.globe import Globe


class Player:
    sidebar_frame: QFrame
    menu_sidebar_frame: QFrame
    sidebar_filter_entry: QLineEdit
    sidebar_listbox: QListWidget
    sidebar_version_label: QLabel
    menu_btn: ClickLabel
    name_label: ElidedLabel
    flag_label: ClickLabel
    top_frame: QFrame
    country_entry: QLineEdit
    lang_cb: QComboBox
    copy_btn: QPushButton
    paste_btn: QPushButton
    world_btn: QPushButton
    history_btn: QPushButton
    country_btn: QPushButton
    play_btn: QPushButton

    def __init__(self, channels: list[dict[str, Any]]) -> None:
        self.closing = False
        self.channels = channels

        self.country_names = {
            (ch.get("country_name") or "").lower()
            for ch in channels
            if ch.get("country_name")
        }

        self.current_url = ""
        self.current_channel: dict[str, Any] | None = None
        self.tuning = False
        self.capturing = False
        self.is_roll = False
        self.search_id = 0
        self.player_search_ids = {0: -1, 1: -1}
        self.menu_sidebar_visible = False
        self.globe: Globe | None = None
        self.current_flag_img: QPixmap | None = None
        self.pending_channel: dict[str, Any] | None = None
        self.current_channel_name = f"{info.full_name} v{info.version}"
        self.current_country = "Unknown"
        self.current_country_code = ""
        self.jobs: dict[int, QTimer] = {}
        self.job_count = 0
        self.tuning_timeout: int | None = None
        self.country_count_job: int | None = None
        self.msg_timeout_id: int | None = None
        self.history = store.load_history()
        self.sidebar_items: list[dict[str, Any]] = []
        self.sidebar_active_index = 0
        self.sidebar_filters = {"history": "", "country": ""}
        self.history_scroll_delay = 200
        self.history_scroll_interval = 50
        self.scroll_job: int | None = None
        self.scroll_direction = 0
        self.roll_anim_job: int | None = None
        self.sidebar_update_job: int | None = None
        self.stall_timeout_id: int | None = None
        self.active_sidebar: str | None = None
        self.fetching_flags: set[str] = set()
        self.stall_retries = 0
        self.country_placeholder = "Country"
        self.playback_start_time = time.time()
        self.is_fullscreen = False
        self.saved_data = store.load_data()
        self.setup_languages()
        self.root = Window(self)
        self.root.setWindowTitle(data.title)
        self.root.resize(data.width, data.height)
        self.bridge = Bridge()

        # Always queued, so a call never runs in the middle of whatever scheduled it.
        self.bridge.call.connect(self.run_ui_call, Qt.ConnectionType.QueuedConnection)

        central = QWidget()
        self.root.setCentralWidget(central)
        self.root_layout = QVBoxLayout(central)
        self.root_layout.setContentsMargins(0, 0, 0, 0)
        self.root_layout.setSpacing(0)
        self.flags = Flags(self)
        self.tuner = Tuner(self)
        Topbar(self)
        self.main_content_frame = QWidget()
        main_layout = QHBoxLayout(self.main_content_frame)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        self.root_layout.addWidget(self.main_content_frame, 1)
        self.status = Status(self)
        Sidebar(self)
        self.video_container = QWidget()
        self.video_container.setObjectName("video")
        self.video_layout = QStackedLayout(self.video_container)

        # Both frames stay mapped, and the current one is simply raised on top.
        self.video_layout.setStackingMode(QStackedLayout.StackingMode.StackAll)

        main_layout.addWidget(self.menu_sidebar_frame)
        main_layout.addWidget(self.video_container, 1)
        main_layout.addWidget(self.sidebar_frame)
        self.menu_sidebar_frame.hide()
        self.sidebar_frame.hide()
        self.schedule_update_country_count()
        self.current_volume = 100
        self.frames: list[VideoFrame] = []
        self.players: list[Any] = []

        for _ in range(2):
            frame = VideoFrame(self, self.video_container)
            self.video_layout.addWidget(frame)

            player = mpv.MPV(
                wid=str(int(frame.winId())),
                hwdec="auto-safe",
                input_vo_keyboard=True,
                demuxer_max_bytes=1207959552,  # 1.125 GB total buffer (1GB back + 128MB forward)
                demuxer_max_back_bytes=1073741824,  # 1 GB backward buffer (approx 15-20 mins HD)
                cache="yes",
                network_timeout=3,
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64 AppleWebKit/537.36)",
            )

            player.volume = self.current_volume
            self.frames.append(frame)
            self.players.append(player)

        self.active_idx = 0
        self.raise_frame(0)
        self.root.watch_input()

        for idx in range(2):
            self.register_player_observers(idx)

        if len(self.history) > 0:
            last_channel = self.history[-1]
            self.later(500, self.play_specific, last_channel)

        for player in self.players:
            self.register_player_bindings(player)

        self.ipc_listener = IPCListener(self)
        self.ipc_listener.start()

    def schedule_ui(self, func: Any, *cb_args: Any) -> None:
        """Run a callable on the UI thread soon. Safe to call from any thread."""

        if self.closing:
            return

        try:
            self.bridge.call.emit(lambda: func(*cb_args))
        except RuntimeError:
            pass

    def run_ui_call(self, call: Any) -> None:
        if not self.closing:
            call()

    def later(self, ms: int, func: Any, *cb_args: Any) -> int:
        """Run a callable on the UI thread after a delay. Returns a job id for cancel()."""
        self.job_count += 1
        job = self.job_count

        # Parented to the window so Qt owns it, which makes it safe to drop from
        # inside its own timeout.
        timer = QTimer(self.root)

        def fire() -> None:
            fired = self.jobs.pop(job, None)

            if fired is not None:
                fired.deleteLater()

            if not self.closing:
                func(*cb_args)

        timer.setSingleShot(True)
        timer.timeout.connect(fire)
        self.jobs[job] = timer
        timer.start(ms)
        return job

    def cancel(self, job: int | None) -> None:
        """Cancel a job from later(). Jobs that already ran, or None, are ignored."""

        if job is None:
            return

        timer = self.jobs.pop(job, None)

        if timer is not None:
            timer.stop()
            timer.deleteLater()

    def raise_frame(self, idx: int) -> None:
        """Put one of the two video frames on screen."""
        self.video_layout.setCurrentWidget(self.frames[idx])

    def country_text(self) -> str:
        """The country filter as typed, normalized for matching."""
        return str(self.country_entry.text()).strip().lower()

    def saved_country(self) -> str:
        """Country filter from the last session."""
        country = str(self.saved_data.get("country", ""))

        # Older versions stored the placeholder text when the box was empty.
        if country == self.country_placeholder:
            return ""

        return country

    def register_player_observers(self, idx: int) -> None:
        player = self.players[idx]

        @player.property_observer("playback-time")  # type: ignore
        def check_ready(name: str, value: Any) -> None:
            if value is not None and value > 0.1:
                current_id = self.player_search_ids[idx]

                if current_id != -1 and self.tuning and idx != self.active_idx:
                    self.schedule_ui(self.tuner.commit_switch_if_valid, idx, current_id)

        @player.property_observer("core-idle")  # type: ignore
        def check_idle(name: str, value: Any) -> None:
            if value is not None:
                self.schedule_ui(self.handle_idle_change, idx, value)

        @player.event_callback("end-file")  # type: ignore
        def check_end_file(event: Any) -> None:
            current_id = self.player_search_ids[idx]

            if current_id == -1 or not self.tuning or idx == self.active_idx:
                return

            event_data = getattr(event, "data", None)
            reason = getattr(event_data, "reason", None)

            if reason in (mpv.MpvEventEndFile.ERROR, mpv.MpvEventEndFile.EOF):
                self.schedule_ui(self.tuner.handle_stream_error, idx, current_id)

    def get_cache_start(self, player: mpv.MPV, current_time: float) -> float | None:
        """Return the start of the cached range holding the playback position."""
        state = player.demuxer_cache_state

        if not isinstance(state, dict):
            return None

        starts: list[float] = []

        for r in state.get("seekable-ranges") or []:
            start = r.get("start")
            end = r.get("end")

            # The cache end can trail the playback position by a few seconds on live streams.
            if isinstance(start, (int, float)) and isinstance(end, (int, float)):
                if start <= current_time <= end + 5:
                    return float(start)

                starts.append(float(start))

        return min(starts) if starts else None

    def capture_filepath(self, ext: str) -> str:
        """Build a capture path that doesn't overwrite an earlier capture."""
        captures_dir = args.captures or f"~/.config/{info.name}/captures"
        capture_dir = os.path.expanduser(captures_dir)
        os.makedirs(capture_dir, exist_ok=True)
        now = dt.datetime.now()
        base = now.strftime("%d_%m_%Y") + f"_{int(time.time())}"
        filepath = os.path.join(capture_dir, f"{base}.{ext}")
        n = 2

        while os.path.exists(filepath):
            filepath = os.path.join(capture_dir, f"{base}_{n}.{ext}")
            n += 1

        return filepath

    def save_capture(self, duration: int) -> None:
        """Dump up to the last `duration` seconds of the active stream's cache."""

        if self.capturing:
            self.show_message("Capture already in progress")
            return

        player = self.players[self.active_idx]

        if not self.current_url or player.idle_active:
            self.show_message("No active stream")
            return

        current_time = player.playback_time

        if current_time is None or current_time <= 0:
            self.show_message("No active stream")
            return

        end_time = current_time
        start_time = max(0.0, current_time - duration)
        cache_start = self.get_cache_start(player, current_time)

        if cache_start is not None:
            start_time = max(start_time, cache_start)

        available = end_time - start_time

        if available < 1:
            self.show_message("Nothing buffered to capture yet")
            return

        try:
            filepath = self.capture_filepath("mp4")
        except OSError as e:
            utils.print(f"Capture failed: {e}")
            self.show_message("Capture failed")
            return

        self.capturing = True
        self.show_message("Saving capture...", auto_restore=False)

        threading.Thread(
            target=self.run_capture,
            args=(player, start_time, end_time, filepath),
            daemon=True,
        ).start()

    def run_capture(
        self, player: mpv.MPV, start_time: float, end_time: float, filepath: str
    ) -> None:
        # dump-cache blocks until the file is written, so keep it off the UI thread.
        # The mp4 muxer rejects some codecs, so fall back to Matroska if it fails.
        def dump(path: str) -> bool:
            utils.print(f"Saving to: {path}")

            try:
                player.command(
                    "dump-cache", f"{start_time:.3f}", f"{end_time:.3f}", path
                )
            except Exception as e:
                utils.print(f"Capture to {path} failed: {e}")

            # An empty dump (no packets in range) still writes a tiny header-only file.
            if os.path.exists(path) and os.path.getsize(path) > 4096:
                return True

            if os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass

            return False

        saved = dump(filepath)

        if not saved and not self.closing:
            saved = dump(os.path.splitext(filepath)[0] + ".mkv")

        self.schedule_ui(self.finish_capture, saved, end_time - start_time)

    def finish_capture(self, saved: bool, seconds: float) -> None:
        self.capturing = False

        if not saved:
            self.show_message("Capture failed")
            return

        seconds = round(seconds)

        if seconds < 60:
            duration_str = f"{seconds}s"
        elif seconds % 60 == 0:
            duration_str = f"{seconds // 60}m"
        else:
            duration_str = f"{seconds // 60}m {seconds % 60}s"

        self.show_message(f"Saved {duration_str} capture")

    def show_message(self, text: str, auto_restore: bool = True) -> None:
        self.name_label.setText(text)
        self.flag_label.clear()
        self.cancel(self.msg_timeout_id)
        self.msg_timeout_id = None

        if auto_restore:
            self.msg_timeout_id = self.later(
                data.info_restore_delay, self.restore_channel_name
            )

    def restore_channel_name(self) -> None:
        self.cancel(self.msg_timeout_id)
        self.msg_timeout_id = None

        if self.tuning:
            self.name_label.setText("Tuning...")
            self.flag_label.clear()
            return

        self.name_label.setText(self.current_channel_name)

        if self.current_flag_img:
            self.flag_label.setPixmap(self.current_flag_img)

    def register_player_bindings(self, player: mpv.MPV) -> None:
        @player.on_key_press("MBTN_LEFT_DBL")  # type: ignore
        def on_dbl_click() -> None:
            self.schedule_ui(self.toggle_maximize)

        @player.on_key_press("MBTN_LEFT")  # type: ignore
        def on_left_click() -> None:
            self.schedule_ui(self.root.setFocus)

        @player.on_key_press("WHEEL_UP")  # type: ignore
        @player.on_key_press("AXIS_UP")  # type: ignore
        def on_wheel_up() -> None:
            self.schedule_ui(self.volume_up)

        @player.on_key_press("WHEEL_DOWN")  # type: ignore
        @player.on_key_press("AXIS_DOWN")  # type: ignore
        def on_wheel_down() -> None:
            self.schedule_ui(self.volume_down)

        @player.on_key_press("MBTN_RIGHT")  # type: ignore
        def on_right_click() -> None:
            self.schedule_ui(self.toggle_pause)

        @player.on_key_press("UP")  # type: ignore
        def on_up() -> None:
            self.schedule_ui(self.move_up)

        @player.on_key_press("DOWN")  # type: ignore
        def on_down() -> None:
            self.schedule_ui(self.move_down)

        @player.on_key_press("ENTER")  # type: ignore
        def on_enter() -> None:
            self.schedule_ui(self.on_return_key)

        @player.on_key_press("ESC")  # type: ignore
        def on_esc() -> None:
            self.schedule_ui(self.handle_escape)

    def toggle_maximize(self) -> None:
        # Go by the window's real state, which the window manager can also change.
        self.is_fullscreen = not self.root.isFullScreen()

        state = self.root.windowState()

        # Change only the fullscreen bit so a maximized window comes back maximized.
        if self.is_fullscreen:
            self.root.setWindowState(state | Qt.WindowState.WindowFullScreen)
        else:
            self.root.setWindowState(state & ~Qt.WindowState.WindowFullScreen)

        self.update_chrome()

    def update_chrome(self) -> None:
        """Show the bars and sidebars that are enabled, or none of them in fullscreen."""
        windowed = not self.is_fullscreen
        self.top_frame.setVisible(windowed)
        self.status.frame.setVisible(windowed and args.show_status)
        self.menu_sidebar_frame.setVisible(windowed and self.menu_sidebar_visible)
        self.sidebar_frame.setVisible(windowed and self.active_sidebar is not None)

    def raise_window(self) -> None:
        """Bring the window to the front, e.g. when the app is launched again."""

        self.root.setWindowState(
            self.root.windowState() & ~Qt.WindowState.WindowMinimized
        )

        # Mapping the window again gets past focus stealing prevention.
        if os.name == "posix":
            self.root.hide()

        self.root.show()
        self.root.raise_()
        self.root.activateWindow()

    def focused_widget(self) -> QWidget | None:
        return QApplication.focusWidget()

    def handle_escape(self) -> None:
        focused = self.focused_widget()

        if focused == self.country_entry:
            if self.country_entry.text() != "":
                self.country_entry.clear()
            else:
                self.root.setFocus()

            return

        if self.active_sidebar and not self.is_fullscreen:
            if self.sidebar_filter_entry.text() != "":
                self.sidebar_filter_entry.clear()
                return

            if focused == self.sidebar_filter_entry:
                self.root.setFocus()
                return

        if self.is_fullscreen:
            self.toggle_maximize()

    def on_key_press(self, event: QKeyEvent) -> bool:
        """Handle a key for the whole window. True means the key was consumed."""
        key = event.key()

        if key == Qt.Key.Key_Escape:
            self.handle_escape()
            return True

        if key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            return self.on_arrow_press(event)

        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            return self.on_return_key()

        return self.on_global_key_press(event)

    def on_key_release(self, event: QKeyEvent) -> None:
        if event.isAutoRepeat():
            return

        direction = self.arrow_direction(event)

        # Releasing one arrow must not stop a scroll started by the other one.
        if direction != 0 and direction == self.scroll_direction:
            self.cancel_scroll()

    def on_global_key_press(self, event: QKeyEvent) -> bool:
        """Send typing to the sidebar filter, wherever the focus is."""

        if not self.active_sidebar:
            return False

        focused = self.focused_widget()

        if focused in (self.country_entry, self.sidebar_filter_entry, self.lang_cb):
            return False

        shortcut_mods = (
            Qt.KeyboardModifier.ControlModifier
            | Qt.KeyboardModifier.AltModifier
            | Qt.KeyboardModifier.MetaModifier
        )

        if event.modifiers() & shortcut_mods:
            return False

        text = event.text()

        if text and text.isprintable():
            self.sidebar_filter_entry.setFocus()
            self.sidebar_filter_entry.insert(text)
            return True

        if event.key() == Qt.Key.Key_Backspace:
            self.sidebar_filter_entry.setFocus()
            self.sidebar_filter_entry.backspace()
            return True

        return False

    def on_global_click(self, event: QMouseEvent) -> None:
        """Take the focus away from the inputs when clicking anywhere else."""
        widget = self.root.childAt(event.position().toPoint())

        if not isinstance(widget, (QLineEdit, QComboBox)):
            self.root.setFocus()

    def move_up(self) -> None:
        self.move_selection(-1)

    def move_down(self) -> None:
        self.move_selection(1)

    def move_selection(self, direction: int) -> None:
        """Move the sidebar selection one row up (-1) or down (1)."""

        if not self.active_sidebar:
            return

        new_index = self.sidebar_active_index + direction

        if 0 <= new_index < len(self.sidebar_items):
            self.sidebar_active_index = new_index
            self.draw_sidebar_selection()

    def arrow_direction(self, event: QKeyEvent) -> int:
        if event.key() == Qt.Key.Key_Up:
            return -1

        if event.key() == Qt.Key.Key_Down:
            return 1

        return 0

    def on_arrow_press(self, event: QKeyEvent) -> bool:
        """Move the sidebar selection, then scroll fast while the key stays held."""

        if not self.active_sidebar or self.focused_widget() is self.lang_cb:
            return False

        # Holding the key is handled by the scroll job, not by keyboard auto-repeat.
        if event.isAutoRepeat():
            return True

        self.cancel_scroll()
        self.scroll_direction = self.arrow_direction(event)
        self.move_selection(self.scroll_direction)
        self.scroll_job = self.later(self.history_scroll_delay, self.scroll_fast)
        return True

    def cancel_scroll(self) -> None:
        self.scroll_direction = 0
        self.cancel(self.scroll_job)
        self.scroll_job = None

    def scroll_fast(self) -> None:
        self.scroll_job = None

        if self.scroll_direction == 0 or not self.active_sidebar:
            return

        self.move_selection(self.scroll_direction)
        self.scroll_job = self.later(self.history_scroll_interval, self.scroll_fast)

    def on_return_key(self) -> bool:
        """Play the selected sidebar entry. True means the key was consumed."""
        focused = self.focused_widget()

        if focused in (self.country_entry, self.lang_cb):
            return False

        if self.active_sidebar:
            if 0 <= self.sidebar_active_index < len(self.sidebar_items):
                ch = self.sidebar_items[self.sidebar_active_index]
                self.root.setFocus()
                self.later(0, self.play_specific, ch, True)

            return True

        return False

    def on_country_return(self) -> None:
        self.root.setFocus()
        self.save_data()
        self.play_random()

    def on_language_selected(self) -> None:
        self.root.setFocus()
        self.save_data()

    def on_country_var_change(self) -> None:
        if self.active_sidebar == "country":
            self.update_sidebar()

        self.schedule_update_country_count()

    def on_sidebar_filter_change(self, text: str) -> None:
        if self.active_sidebar:
            self.sidebar_filters[self.active_sidebar] = text
            self.update_sidebar()

    def schedule_update_country_count(self) -> None:
        self.cancel(self.country_count_job)
        self.country_count_job = self.later(1000, self.update_country_count)

    def matches_country(self, ch: dict[str, Any], target_country: str) -> bool:
        """Match a channel by country code (UK and GB both work) or country name."""
        c_name = (ch.get("country_name") or "").lower()

        if utils.iso_code(target_country) == utils.iso_code(ch.get("country_code")):
            return True

        if len(target_country) <= 2:
            return False

        # A full country name must match exactly, so "niger" doesn't also pick
        # "nigeria" and "guinea" doesn't pick "papua new guinea".
        if target_country in self.country_names:
            return target_country == c_name

        return target_country in c_name

    def update_country_count(self) -> None:
        self.country_count_job = None
        target_country = self.country_text()

        if target_country == "" and self.current_country_code != "":
            target_country = self.current_country_code

        if target_country == "":
            self.country_btn.setText("Country")
            return

        count = sum(
            1 for ch in self.channels if self.matches_country(ch, target_country)
        )

        self.country_btn.setText(f"Country ({count})" if count > 0 else "Country")

    def setup_languages(self) -> None:
        self.lang_map = {
            "eng": "English",
            "spa": "Spanish",
            "zho": "Chinese",
            "rus": "Russian",
            "swe": "Swedish",
            "fra": "French",
            "deu": "German",
            "jpn": "Japanese",
            "por": "Portuguese",
            "ita": "Italian",
            "ara": "Arabic",
            "hin": "Hindi",
            "kor": "Korean",
            "nld": "Dutch",
            "tur": "Turkish",
            "pol": "Polish",
        }

        self.lang_map_rev = {v: k for k, v in self.lang_map.items()}
        self.display_languages = list(self.lang_map.values())

    def save_data(self) -> None:
        store.save_data(
            {
                "country": self.country_entry.text(),
                "language": self.lang_cb.currentText(),
                "show_status": args.show_status,
                "sound_fx": args.sound_fx,
            }
        )

    def toggle_sidebar(self, sidebar_type: str) -> None:
        if self.active_sidebar == sidebar_type:
            self.hide_sidebar()
        else:
            self.show_sidebar(sidebar_type)

    def show_sidebar(self, sidebar_type: str) -> None:
        self.active_sidebar = sidebar_type
        self.history_btn.setChecked(sidebar_type == "history")
        self.country_btn.setChecked(sidebar_type == "country")

        # Swap in this sidebar's own filter without scheduling a delayed refresh.
        self.sidebar_filter_entry.blockSignals(True)
        self.sidebar_filter_entry.setText(self.sidebar_filters[sidebar_type])
        self.sidebar_filter_entry.blockSignals(False)

        self.update_sidebar(immediate=True)
        self.update_chrome()
        self.root.setFocus()

    def hide_sidebar(self) -> None:
        self.active_sidebar = None
        self.history_btn.setChecked(False)
        self.country_btn.setChecked(False)
        self.cancel_scroll()
        self.update_chrome()
        self.root.setFocus()

    def toggle_history(self) -> None:
        self.toggle_sidebar("history")

    def toggle_country(self) -> None:
        self.toggle_sidebar("country")

    def toggle_menu(self) -> None:
        self.menu_sidebar_visible = not self.menu_sidebar_visible
        self.update_chrome()

    def toggle_status(self) -> None:
        args.show_status = not args.show_status
        self.save_data()
        self.update_chrome()

        if args.show_status:
            self.status.update()

        self.show_message(
            "Status Bar Enabled" if args.show_status else "Status Bar Disabled"
        )

    def toggle_sound_fx(self) -> None:
        args.sound_fx = not args.sound_fx
        self.save_data()
        self.show_message("Sound FX Enabled" if args.sound_fx else "Sound FX Disabled")

    def exit_app(self) -> None:
        self.root.close()

    def shutdown(self) -> None:
        """Release everything and quit. Runs when the main window closes."""

        if self.closing:
            return

        self.closing = True
        self.ipc_listener.stop()
        self.destroy_globe()

        # Terminate mpv instances before the native window handles go away.
        for p in self.players:
            try:
                p.terminate()
            except Exception:
                pass

        sound.cleanup()
        QApplication.quit()

    def update_sidebar(self, immediate: bool = False) -> None:
        self.cancel(self.sidebar_update_job)
        self.sidebar_update_job = None

        if immediate:
            self.update_sidebar_impl()
        else:
            delay = 1000 if self.active_sidebar == "country" else 150
            self.sidebar_update_job = self.later(delay, self.update_sidebar_impl)

    def update_sidebar_impl(self) -> None:
        self.sidebar_update_job = None

        if not self.active_sidebar:
            return

        active_url = None

        if len(self.sidebar_items) > self.sidebar_active_index >= 0:
            active_url = self.sidebar_items[self.sidebar_active_index]["url"]

        self.sidebar_listbox.clear()
        self.sidebar_items = []
        filter_text = self.sidebar_filters[self.active_sidebar].lower()

        if self.active_sidebar == "history":
            for ch in reversed(self.history):
                name_match = filter_text in ch["name"].lower()
                country_name_match = filter_text in ch.get("country_name", "").lower()

                if name_match or country_name_match:
                    self.sidebar_items.append(ch)

                    if len(self.sidebar_items) >= 200:
                        break
        elif self.active_sidebar == "country":
            target_country = self.country_text()

            if target_country == "" and self.current_country_code != "":
                target_country = self.current_country_code

            for ch in self.channels:
                country_match = True

                if target_country != "":
                    country_match = self.matches_country(ch, target_country)

                if country_match:
                    name_match = filter_text in ch["name"].lower()

                    country_name_match = (
                        filter_text in ch.get("country_name", "").lower()
                    )

                    if name_match or country_name_match:
                        self.sidebar_items.append(ch)

                        if len(self.sidebar_items) >= 200:
                            break

        for ch in self.sidebar_items:
            icon = self.flags.blank_icon
            c_code = utils.iso_code(ch.get("country_code"))

            if len(c_code) == 2:
                if os.path.exists(self.flags.get_path(c_code)):
                    icon = self.flags.load_icon(c_code) or icon
                elif c_code not in self.fetching_flags:
                    self.fetching_flags.add(c_code)

                    threading.Thread(
                        target=self.flags.fetch_only, args=(c_code,), daemon=True
                    ).start()

            self.sidebar_listbox.addItem(QListWidgetItem(icon, ch["name"]))

        new_active_index = 0

        if active_url:
            for i, ch in enumerate(self.sidebar_items):
                if ch["url"] == active_url:
                    new_active_index = i
                    break

        self.sidebar_active_index = new_active_index
        self.draw_sidebar_selection()

    def draw_sidebar_selection(self) -> None:
        if len(self.sidebar_items) == 0:
            return

        last_index = len(self.sidebar_items) - 1
        self.sidebar_active_index = max(0, min(self.sidebar_active_index, last_index))
        self.sidebar_listbox.setCurrentRow(self.sidebar_active_index)
        self.sidebar_listbox.scrollToItem(self.sidebar_listbox.currentItem())

    def on_sidebar_click(self, item: QListWidgetItem) -> None:
        index = self.sidebar_listbox.row(item)

        if 0 <= index < len(self.sidebar_items):
            self.sidebar_active_index = index
            self.draw_sidebar_selection()
            self.later(0, self.play_specific, self.sidebar_items[index], True)

    def play_random(self) -> None:
        self.is_roll = True
        utils.print("[Roll] Loading random stream...")
        self.tuner.play_random()

    def animate_roll_button(self) -> None:
        """Flash the Roll button."""
        self.cancel(self.roll_anim_job)
        self.set_roll_flash(True)

        def restore_style() -> None:
            self.set_roll_flash(False)
            self.roll_anim_job = None

        self.roll_anim_job = self.later(500, restore_style)

    def set_roll_flash(self, flash: bool) -> None:
        """Toggle the stylesheet's flash look on the Roll button."""
        self.play_btn.setProperty("flash", flash)
        style = self.play_btn.style()

        # A property change only shows once the stylesheet is applied again.
        if style is not None:
            style.unpolish(self.play_btn)
            style.polish(self.play_btn)

    def play_specific(
        self, channel: dict[str, Any], manual: bool = False, force: bool = False
    ) -> None:
        if manual:
            self.is_roll = False

        self.tuner.play_specific(channel, manual, force)

    def cancel_tuning(self) -> None:
        self.tuner.cancel_tuning()

    def copy_link(self) -> None:
        if self.current_url == "":
            return

        clipboard = QApplication.clipboard()

        if clipboard is None:
            self.show_message("Copy failed")
            return

        clipboard.setText(self.current_url)
        self.show_message("URL Copied")

    def paste_link(self) -> None:
        clipboard = QApplication.clipboard()
        clip_text = clipboard.text().strip() if clipboard is not None else ""

        if clip_text == "":
            utils.print("Clipboard is empty or inaccessible.")
            return

        found_name = "Pasted Stream"

        for ch in self.channels:
            if ch["url"] == clip_text:
                found_name = ch["name"]
                break

        channel = {"name": found_name, "url": clip_text}
        self.play_specific(channel, True)

    def volume_up(self) -> None:
        self.change_volume(5)

    def volume_down(self) -> None:
        self.change_volume(-5)

    def change_volume(self, delta: int) -> None:
        """Step the volume on both players so a channel switch keeps the level."""
        player = self.players[self.active_idx]
        current_vol = player.volume

        if current_vol is None:
            return

        self.current_volume = max(0, min(current_vol + delta, 100))

        for p in self.players:
            p.volume = self.current_volume

        player.show_text(f"Volume: {int(self.current_volume)}%")

    def toggle_pause(self) -> None:
        player = self.players[self.active_idx]

        if player.pause is None:
            return

        player.pause = not player.pause
        player.show_text("Paused" if player.pause else "Playing")

        if player.pause:
            self.cancel_stall_timer()
        else:
            self.handle_idle_change(self.active_idx, bool(player.core_idle))

    def cancel_stall_timer(self) -> None:
        self.cancel(self.stall_timeout_id)
        self.stall_timeout_id = None

    def handle_idle_change(self, idx: int, is_idle: bool) -> None:
        """Reconnect the active stream if it stays stalled for too long."""

        if self.active_idx != idx or self.tuning or not self.current_url:
            return

        player = self.players[idx]

        if is_idle and not player.pause:
            if self.stall_timeout_id is None:
                self.stall_timeout_id = self.later(
                    data.tuning_timeout, self.reconnect_stream
                )
        else:
            self.cancel_stall_timer()

    def reconnect_stream(self) -> None:
        self.stall_timeout_id = None

        if self.tuning or not self.current_channel:
            return

        # dump-cache freezes the mpv core, which looks like a stall. Check again later.
        if self.capturing:
            self.stall_timeout_id = self.later(
                data.tuning_timeout, self.reconnect_stream
            )

            return

        if self.is_roll:
            self.play_random()
        else:
            self.play_specific(self.current_channel, force=True)

    def toggle_globe(self) -> None:
        if self.globe is not None and self.globe.isVisible():
            self.hide_globe()
            return

        # Clicking World while the popup is open already dismisses it, so that
        # same click must not open it again.
        if self.globe is not None and self.globe.just_closed():
            return

        self.show_globe()

    def show_globe(self) -> None:
        code = utils.iso_code(self.current_country_code)

        if self.globe is None:
            # WebEngine is heavy, so it is only loaded once the globe is first opened.
            from rolltv.globe import Globe

            self.globe = Globe(code)
            self.globe.bridge.country_selected.connect(self.set_country_from_globe)
            self.globe.bridge.close_requested.connect(self.hide_globe)
        else:
            self.globe.set_country(code)

        self.globe.popup_at(self.play_btn)

    def hide_globe(self) -> None:
        """Hide the popup. The page stays loaded, so it reopens instantly."""

        if self.globe is not None:
            self.globe.hide()

    def destroy_globe(self) -> None:
        globe = self.globe
        self.globe = None

        if globe is not None:
            globe.close()
            globe.deleteLater()

    def update_globe_country(self, code: str) -> None:
        if self.globe is not None:
            self.globe.set_country(code)

    def resolve_globe_country(self, country_payload: str) -> str:
        code = ""
        name = country_payload.strip()

        if "|" in country_payload:
            code_part, name_part = country_payload.split("|", 1)
            code = utils.iso_code(code_part.strip())
            name = name_part.strip()

        if code:
            for ch in self.channels:
                if utils.iso_code(ch.get("country_code")) == code:
                    matched_name = ch.get("country_name") or ""
                    return matched_name.title() if matched_name else code.upper()

        return name

    def set_country_from_globe(self, country_payload: str) -> None:
        resolved = self.resolve_globe_country(country_payload)
        self.country_entry.setText(resolved)
        self.save_data()
        self.play_random()
