# Roll TV

**A lightweight desktop IPTV channel-surfing player powered by `libmpv`, Qt, and the [iptv-org](https://github.com/iptv-org/iptv) public channel catalog.**

Roll TV lets you flip through thousands of live TV channels from around the world with a single click, filter by country or language, explore channels on an interactive 3D globe, and save instant clips from a rolling DVR buffer.

![](screenshot.jpg)

---

## Highlights

- **Instant Channel Rolling** — Click **Roll** to probe candidate streams concurrently and pre-buffer the next channel in a second background `libmpv` instance before switching seamlessly.
- **Country & Language Filters** — Filter streams by country name or 2-letter code (e.g. `US`, `JP`, `UK`/`GB`, `DE`) and select from 16 languages (`English`, `Spanish`, `Chinese`, `Russian`, `Swedish`, `French`, `German`, `Japanese`, `Portuguese`, `Italian`, `Arabic`, `Hindi`, `Korean`, `Dutch`, `Turkish`, `Polish`).
- **Interactive 3D World Globe** — Click **World** to open an interactive 3D globe that highlights and rotates to the current channel's country. Click any country on the globe to filter and tune directly into its streams.
- **Country & History Sidebars** — Browse channels for the active country or revisit your watch history (up to `1,000` entries) with cached country flags, live text filtering, and keyboard navigation.
- **Rolling DVR Captures** — Maintains a backward demuxer buffer (up to `1 GB`) so you can dump the last **30 seconds**, **60 seconds**, **5 minutes**, or **10 minutes** of live video straight to `.mp4` from the menu.
- **Live Telemetry Status Bar** — Shows the active country, resolution, frame rate, video/audio bitrates, codecs, hardware decoding state (`HW` / `SW`), cache buffer duration, dropped frames, and watch time.
- **Clipboard & Single-Instance IPC** — Copy the active stream URL, paste any direct stream URL to play immediately, and bring the running window to the front if launched again.

---

## Controls & Interactions

| Target | Action | Effect |
| :--- | :--- | :--- |
| **Video Area** | Double-click | Toggle fullscreen |
| **Video Area** | Right-click | Pause / resume playback |
| **Video Area** | Scroll wheel | Adjust volume (`5%` steps) |
| **Roll TV** title | Left-click | Toggle left menu (Toggle FX, Toggle Status, Save captures, Exit) |
| **Channel name / flag** | Left-click | Cancel active tuning |
| **Country** box | Type + `Enter` | Filter by country name or 2-letter code and roll |
| **Language** selector | Select | Filter channels by stream language |
| **Copy** / **Paste** | Left-click | Copy active stream URL / play stream URL from clipboard |
| **World** button | Left-click | Open / close the interactive 3D globe popup |
| **Globe** popup | **×** / `Escape` / click outside | Close the globe |
| **Country** button | Left-click | Toggle the country channel list sidebar (displays match count) |
| **History** button | Left-click | Toggle the watch history sidebar |
| **Roll** button | Left-click | Tune to a random working channel matching active filters |
| **Sidebar** | `Up` / `Down` | Move selection (hold for fast scroll) |
| **Sidebar** | `Enter` / Left-click | Play the selected channel |
| **Sidebar** | Type / `Backspace` | Live-filter sidebar entries by channel or country name |
| **Window** | `Escape` | Clear active input/filter, unfocus entry, or exit fullscreen |

---

## System Requirements

Roll TV depends on `libmpv`. Install it on your system before running the app (the Qt interface, `PyQt6`, is installed with the Python requirements):

- **Ubuntu / Debian:**
  ```sh
  sudo apt install libmpv-dev
  ```
- **Arch Linux:**
  ```sh
  sudo pacman -S mpv
  ```
- **Fedora:**
  ```sh
  sudo dnf install mpv-libs
  ```
- **macOS:**
  ```sh
  brew install mpv
  ```
- **Windows:** Download the latest `mpv-dev` build from the official mpv website and make sure `mpv-2.dll` is in your system `PATH` or alongside the executable.

On Wayland the app runs through XWayland, because `libmpv` can only embed its video into another window over X11.

---

## Installation

### With Nix Flakes

Run directly without installing:

```sh
nix run github:madprops/rolltv
```

Install into your profile:

```sh
nix profile install github:madprops/rolltv
```

Or launch directly from a local clone (or enter the development shell with `nix develop`):

```sh
git clone https://github.com/madprops/rolltv.git
cd rolltv
./run_nix.sh
```

### Quick Installation (`pipx`)

After installing the system requirements above:

```sh
pipx install git+https://github.com/madprops/rolltv --force
```

### From Source (Virtual Environment)

```sh
git clone https://github.com/madprops/rolltv.git
cd rolltv
./install.sh
./run.sh
```

You can also run it directly with `venv/bin/python -m rolltv.main`.

---

## Command-Line Arguments

| Flag | Description |
| :--- | :--- |
| `--no-status` | Start with the bottom status bar hidden |
| `--no-sound-fx` | Disable tuning sound effects |
| `--captures <path>` | Custom directory for saved `.mp4` DVR captures |

Examples:

```sh
# Launch without the status bar or tuning sound effects
rolltv --no-status --no-sound-fx

# Save DVR video captures to ~/Videos/rolltv
rolltv --captures ~/Videos/rolltv
```

---

## Storage & Cache

- **Preferences:** `~/.config/rolltv/data.json`
- **Watch history:** `~/.config/rolltv/history.json`
- **Cached country flags:** `~/.config/rolltv/flags/`
- **Video captures:** `~/.config/rolltv/captures/` (override with `--captures`)
- **Channel catalog cache (24h expiry):** `~/.cache/rolltv/`

---

## License

Roll TV is **dual-licensed**:

### 1. Open Source — GNU GPLv3

Roll TV is free and open-source software licensed under the **GNU General Public License v3.0** ([LICENSE](LICENSE)).

You are free to use, study, modify, and redistribute it. If you distribute a modified version or a derivative work, you **must** license it under the GPL-3.0 and make the complete corresponding source code available.

### 2. Commercial License

If you wish to use, integrate, or distribute Roll TV in a closed-source, proprietary, or commercial product without the copyleft obligations of GPL-3.0, a **commercial license** is available.

For commercial licensing inquiries, contact **Merkoba** at [merkoba.com](https://merkoba.com) or via [GitHub](https://github.com/madprops/rolltv).
