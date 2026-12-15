import os

from rolltv.info import info


class Data:
    def __init__(self) -> None:
        self.channels_url = "https://iptv-org.github.io/api/channels.json"
        self.streams_url = "https://iptv-org.github.io/api/streams.json"
        self.feeds_url = "https://iptv-org.github.io/api/feeds.json"
        self.countries_url = "https://iptv-org.github.io/api/countries.json"
        cache_dir = os.path.expanduser(f"~/.cache/{info.name}")
        self.cache_dir = cache_dir
        self.cache_channels = os.path.join(cache_dir, "iptv_channels.json")
        self.cache_streams = os.path.join(cache_dir, "iptv_streams.json")
        self.cache_feeds = os.path.join(cache_dir, "iptv_feeds.json")
        self.cache_countries = os.path.join(cache_dir, "iptv_countries.json")
        self.cache_merged = os.path.join(cache_dir, "iptv_merged.json")
        self.cache_expiry_seconds = 86400
        self.history_file = os.path.expanduser(f"~/.config/{info.name}/history.json")
        self.data_file = os.path.expanduser(f"~/.config/{info.name}/data.json")
        self.title = info.full_name
        self.tuning_timeout = 4 * 1000
        self.bg_color = "#1A1B26"
        self.fg_color = "#E2E2E2"
        self.accent_color = "#7AA2F7"
        self.list_select_bg = "#33467C"
        self.input_bg = "#15161E"
        self.play_bg = "#33467C"
        self.font_ui = ("Roboto", 11)
        self.name_font = ("Roboto", 14, "bold")
        self.status_font = ("Monospace", 10)
        self.any_language = "Language"
        self.max_history_items = 1000
        self.max_retries = 10
        self.width = 1200
        self.height = 800
        self.url_timeout = 3.0
        self.info_restore_delay = 5 * 1000
        self.recent_urls = 20
        self.menu_icon_size = 20
        self.scrollbar_color = "#3B4261"
        self.scrollbar_hover = "#565F89"
        self.panel_bg = "#16161E"
        self.border_color = "#292E42"
        self.border_hover = "#3B4261"
        self.surface_color = "#24283B"
        self.surface_hover = "#2F3549"
        self.checked_bg = "#283457"
        self.accent_hover = "#9AB8FA"
        self.muted_fg = "#737AA2"
        self.radius = 6


data = Data()
