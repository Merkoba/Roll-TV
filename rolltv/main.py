#!/usr/bin/env python

import os
import sys
import gzip
import json
import time
import locale
import traceback
import concurrent.futures
import urllib.request
from types import TracebackType
from typing import Any

from PyQt6.QtCore import Qt  # type: ignore
from PyQt6.QtGui import QIcon  # type: ignore
from PyQt6.QtWidgets import QApplication  # type: ignore

from rolltv.info import info
from rolltv.data import data
from rolltv.utils import utils
from rolltv.sound import sound
from rolltv.player import Player
from rolltv.style import build_stylesheet
from rolltv.ipc import send_ipc_message

LOCKS: list[Any] = []


def write_cache_atomic(cache_file: str, content: str) -> None:
    os.makedirs(os.path.dirname(cache_file), exist_ok=True)
    tmp_file = f"{cache_file}.{os.getpid()}.{time.time_ns()}.tmp"

    try:
        with open(tmp_file, "w", encoding="utf-8") as f:
            f.write(content)

        os.replace(tmp_file, cache_file)
    except Exception:
        if os.path.exists(tmp_file):
            try:
                os.remove(tmp_file)
            except OSError:
                pass

        raise


def read_json_file(cache_file: str) -> Any:
    with open(cache_file, encoding="utf-8") as f:
        return json.load(f)


def fetch_json(url: str, cache_file: str) -> Any:
    if os.path.exists(cache_file):
        file_age = time.time() - os.path.getmtime(cache_file)

        if file_age < data.cache_expiry_seconds:
            try:
                return read_json_file(cache_file)
            except Exception as e:
                utils.print(f"Corrupt cache {cache_file}, refetching: {e}")

    utils.print(f"Fetching {url}...")
    last_error: Exception | None = None

    for attempt in range(2):
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0",
                    "Accept-Encoding": "gzip",
                },
            )

            with urllib.request.urlopen(req, timeout=45) as response:
                raw_bytes = response.read()
                encoding = (response.headers.get("Content-Encoding") or "").lower()

                if encoding == "gzip":
                    raw_bytes = gzip.decompress(raw_bytes)

            raw_data = raw_bytes.decode("utf-8")
            parsed = json.loads(raw_data)

            try:
                write_cache_atomic(cache_file, raw_data)
            except Exception as e:
                utils.print(f"Failed to write cache {cache_file}: {e}")

            return parsed
        except Exception as e:
            last_error = e

            if attempt == 0:
                utils.print(f"Retrying {url} after error: {e}")

    utils.print(f"Failed to fetch {url}: {last_error}")

    if os.path.exists(cache_file):
        try:
            utils.print(f"Using stale cache: {cache_file}")
            return read_json_file(cache_file)
        except Exception:
            pass

    return []


def get_channels_data() -> Any:
    os.makedirs(data.cache_dir, exist_ok=True)

    if os.path.exists(data.cache_merged):
        file_age = time.time() - os.path.getmtime(data.cache_merged)

        if file_age < data.cache_expiry_seconds:
            try:
                cached = read_json_file(data.cache_merged)

                if isinstance(cached, list) and len(cached) > 0:
                    return cached
            except Exception:
                pass

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        f_channels = executor.submit(fetch_json, data.channels_url, data.cache_channels)
        f_streams = executor.submit(fetch_json, data.streams_url, data.cache_streams)
        f_feeds = executor.submit(fetch_json, data.feeds_url, data.cache_feeds)

        f_countries = executor.submit(
            fetch_json, data.countries_url, data.cache_countries
        )

        channels_raw = f_channels.result()
        streams_raw = f_streams.result()
        feeds_raw = f_feeds.result()
        countries_raw = f_countries.result()

    channel_dict = {
        ch["id"]: ch for ch in channels_raw if isinstance(ch, dict) and "id" in ch
    }

    # Feeds are uniquely identified by (channel, id) because ids like "SD" and "HD" repeat across channels.
    feed_dict: dict[tuple[str, str], dict[str, Any]] = {}
    main_feed_dict: dict[str, dict[str, Any]] = {}

    for feed in feeds_raw:
        if not isinstance(feed, dict):
            continue

        f_channel = feed.get("channel")
        f_id = feed.get("id")

        if f_channel and f_id:
            feed_dict[f_channel, f_id] = feed

        if f_channel and (feed.get("is_main") or f_channel not in main_feed_dict):
            main_feed_dict[f_channel] = feed

    country_dict = {
        c.get("code", "").lower(): c.get("name", "").lower()
        for c in countries_raw
        if isinstance(c, dict) and "code" in c
    }

    merged = []

    for st in streams_raw:
        if not isinstance(st, dict):
            continue

        if st.get("status") not in ("online", None):
            continue

        stream_url = (st.get("url") or "").strip()

        if not stream_url:
            continue

        ch_id = st.get("channel")
        feed_id = st.get("feed")

        if ch_id and ch_id in channel_dict:
            ch_info = channel_dict[ch_id]
            langs = list(ch_info.get("languages") or [])
            feed_info = feed_dict.get((ch_id, feed_id)) if feed_id else None

            if feed_info is None:
                feed_info = main_feed_dict.get(ch_id)

            if feed_info is not None:
                feed_langs = feed_info.get("languages") or []
                langs = list(set(langs + feed_langs))

            c_code = ch_info.get("country") or ""
            c_name = country_dict.get(c_code.lower()) or ""

            merged.append(
                {
                    "name": ch_info.get("name", "Unknown"),
                    "url": stream_url,
                    "languages": langs,
                    "country_code": c_code,
                    "country_name": c_name,
                }
            )

    # Don't cache a merge built from a failed fetch (e.g. no country names), or the
    # gap would stick around until the cache expires.
    complete = all([channels_raw, streams_raw, feeds_raw, countries_raw])

    if merged and complete:
        try:
            write_cache_atomic(data.cache_merged, json.dumps(merged))
        except Exception as e:
            utils.print(f"Failed to write merged cache: {e}")

    return merged


def singleton() -> None:
    app_name = info.name

    if os.name == "nt":
        import ctypes

        mutex_name = f"Global\\{app_name}_mutex"
        mutex = ctypes.windll.kernel32.CreateMutexW(None, False, mutex_name)  # type: ignore
        last_error = ctypes.windll.kernel32.GetLastError()  # type: ignore

        if last_error == 183:
            utils.print(f"An instance of {app_name} is already running.")
            trigger_raise()
            sys.exit(1)

        LOCKS.append(mutex)
    else:
        import fcntl
        import tempfile

        lock_path = os.path.join(
            tempfile.gettempdir(), f"{app_name}_{os.getuid()}.lock"
        )

        lock_file = open(lock_path, "a+", encoding="utf-8")

        try:
            fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            utils.print(f"An instance of {app_name} is already running.")
            trigger_raise()
            sys.exit(1)

        LOCKS.append(lock_file)


def trigger_raise() -> None:
    send_ipc_message(info.name, "RAISE")


def prepare_platform() -> None:
    """Environment setup that has to happen before Qt starts."""

    on_wayland = (
        os.environ.get("XDG_SESSION_TYPE") == "wayland"
        or "WAYLAND_DISPLAY" in os.environ
    )

    # libmpv can only embed into another window ('wid') through X11, so on Wayland
    # both Qt and libmpv are pushed onto XWayland.
    if sys.platform.startswith("linux") and on_wayland:
        os.environ.pop("WAYLAND_DISPLAY", None)
        os.environ["QT_QPA_PLATFORM"] = "xcb"

    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-logging")


def report_exception(
    exc_type: type[BaseException],
    exc: BaseException,
    tb: TracebackType | None,
) -> None:
    """Print unhandled errors. Without a hook, PyQt aborts the app on any of them."""
    traceback.print_exception(exc_type, exc, tb)


def main() -> None:
    singleton()
    channels = get_channels_data()

    if len(channels) == 0:
        utils.print("No channels found. Check your connection.")
        sys.exit(1)

    utils.set_proc_name(info.name)
    prepare_platform()
    sys.excepthook = report_exception

    # Required for WebEngine (the globe) to be loaded after the app is created.
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)

    app = QApplication(sys.argv[:1])

    # Qt applies the user's locale, but libmpv refuses to start unless LC_NUMERIC is "C".
    locale.setlocale(locale.LC_NUMERIC, "C")

    app.setApplicationName(info.name)
    app.setDesktopFileName(info.name)

    # The desktop's own widget style can ignore parts of the stylesheet, so the
    # built-in Fusion style is used as a base that looks the same everywhere.
    app.setStyle("Fusion")
    app.setStyleSheet(build_stylesheet())

    icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.png")

    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    player = Player(channels)
    sound.create()
    player.root.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
