import time
from typing import Any

from PyQt6.QtCore import QTimer  # type: ignore
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel  # type: ignore

from rolltv.args import args


class Status:
    def __init__(self, player: Any) -> None:
        self.player = player
        self.frame = QFrame()
        self.frame.setObjectName("status")
        self.frame.setVisible(args.show_status)
        layout = QHBoxLayout(self.frame)
        layout.setContentsMargins(20, 4, 20, 4)
        self.label = QLabel("")
        self.label.setObjectName("status_label")

        # Let a long status line get clipped instead of forcing the window wider.
        self.label.setMinimumWidth(1)

        layout.addWidget(self.label, 1)
        player.root_layout.addWidget(self.frame)
        self.timer = QTimer(self.frame)
        self.timer.timeout.connect(self.update_loop)
        self.timer.start(1000)

    def set_text(self, text: str) -> None:
        if not args.show_status:
            return

        self.label.setText(text)

    def update_loop(self) -> None:
        if self.player.closing:
            self.timer.stop()
            return

        try:
            self.update()
        except Exception:
            pass

    def update(self) -> None:
        if not args.show_status:
            return

        if self.player.tuning:
            return

        player_mpv = self.player.players[self.player.active_idx]

        # python-mpv returns None for properties that are currently unavailable.
        if player_mpv.playback_time is None:
            self.set_text("")
            return

        w = player_mpv.width
        h = player_mpv.height
        res = f"{w}x{h}" if w and h else "Unknown Res"
        fps = player_mpv.container_fps or player_mpv.estimated_vf_fps
        fps_str = f"{fps:.0f} fps" if fps else "Unknown fps"
        v_br = player_mpv.video_bitrate or 0
        a_br = player_mpv.audio_bitrate or 0
        tb = v_br + a_br

        br_str = (
            f"{self.format_bitrate(tb)}bps (V:{self.format_bitrate(v_br)} A:{self.format_bitrate(a_br)})"
            if tb > 0
            else "Unknown bitrate"
        )

        vc = (player_mpv.video_format or "No Video").upper()
        ac = (player_mpv.audio_codec_name or "No Audio").upper()
        audio_params = player_mpv.audio_params

        if isinstance(audio_params, dict) and "samplerate" in audio_params:
            ac += f" ({audio_params['samplerate'] / 1000:.1f}kHz)"

        cache_val = float(player_mpv.demuxer_cache_duration or 0)

        # Frames dropped by the video output plus frames the decoder skipped.
        drops = (player_mpv.frame_drop_count or 0) + (
            player_mpv.decoder_frame_drop_count or 0
        )

        elapsed = time.time() - self.player.playback_start_time
        hwdec = player_mpv.hwdec_current
        hw_str = f"HW: {hwdec.upper()}" if hwdec and hwdec != "no" else "SW"

        status_text = (
            f"{self.player.current_country} | {res} | {fps_str} | {br_str} | "
            f"{vc} / {ac} | {hw_str} | Buf: {cache_val:.1f}s | Drops: {drops} | "
            f"Time: {self.format_elapsed(elapsed)}"
        )

        self.set_text(status_text)

    def format_bitrate(self, b: float) -> str:
        if b >= 1000000:
            return f"{b / 1000000:.1f}M"

        if b > 0:
            return f"{b / 1000:.0f}K"

        return "0"

    def format_elapsed(self, elapsed: float) -> str:
        if elapsed < 60:
            return f"{int(elapsed)}s"

        if elapsed < 3600:
            return f"{int(elapsed // 60)}m"

        if elapsed < 86400:
            return f"{elapsed / 3600:.1f}h"

        return f"{elapsed / 86400:.1f}d"
