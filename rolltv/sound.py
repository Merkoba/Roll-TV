import os
import math
import wave
import struct
import shutil
import tempfile
import platform
import subprocess
from typing import Any


class Sound:
    def __init__(self) -> None:
        self.tuning_wav_path: str | None = None
        self.player: Any = None

    def create(self) -> None:
        tuning_wav = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
        self.tuning_wav_path = tuning_wav.name
        tuning_wav.close()
        self.generate_tuning_sound(self.tuning_wav_path)

        if platform.system() == "Linux":
            try:
                import mpv  # type: ignore

                self.player = mpv.MPV(vid="no", vo="null")
            except Exception:
                self.player = None

    def generate_tuning_sound(self, filename: str) -> None:
        duration = 0.2
        sample_rate = 44100
        num_samples = int(sample_rate * duration)
        volume_reduction = 0.3

        with wave.open(filename, "w") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)

            for i in range(num_samples):
                t = i / sample_rate
                freq = 220 + 220 * t / duration
                value = math.sin(2 * math.pi * freq * t)
                envelope = 1.0

                if t < 0.05:
                    envelope = t / 0.05

                if t > 0.15:
                    envelope = (0.2 - t) / 0.05

                sample = int(value * envelope * 32767 * volume_reduction)
                wav_file.writeframesraw(struct.pack("<h", sample))

    def play_tuning_sound(self) -> None:
        if not self.tuning_wav_path or not os.path.exists(self.tuning_wav_path):
            return

        system = platform.system()

        try:
            if system == "Windows":
                import winsound

                winsound.PlaySound(  # type: ignore
                    self.tuning_wav_path,
                    winsound.SND_FILENAME | winsound.SND_ASYNC,  # type: ignore
                )
            elif system == "Darwin":
                if shutil.which("afplay"):
                    subprocess.Popen(
                        ["afplay", self.tuning_wav_path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
            elif system == "Linux":
                if self.player is not None:
                    self.player.play(self.tuning_wav_path)
                    return

                if shutil.which("paplay"):
                    subprocess.Popen(
                        ["paplay", self.tuning_wav_path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                elif shutil.which("aplay"):
                    subprocess.Popen(
                        ["aplay", "-q", self.tuning_wav_path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
        except Exception:
            pass

    def cleanup(self) -> None:
        if self.player is not None:
            try:
                self.player.terminate()
            except Exception:
                pass

            self.player = None

        if self.tuning_wav_path and os.path.exists(self.tuning_wav_path):
            try:
                os.remove(self.tuning_wav_path)
            except OSError:
                pass

            self.tuning_wav_path = None


sound = Sound()
