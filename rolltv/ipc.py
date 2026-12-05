import os
import socket
import tempfile
import hashlib
import threading
from typing import Any

from rolltv.info import info


class IPCListener:
    def __init__(self, root: Any, player: Any = None) -> None:
        self.root = root
        self.player = player
        self.server: socket.socket | None = None
        self.socket_path: str | None = None
        self.running = False

    def schedule(self, func: Any, *args: Any) -> None:
        if self.player and hasattr(self.player, "schedule_ui"):
            self.player.schedule_ui(func, *args)
        else:
            try:
                self.root.after(0, func, *args)
            except Exception:
                pass

    def start(self) -> None:
        self.running = True

        def listener() -> None:
            if os.name == "posix":
                # Unix Domain Socket for Linux/Mac (X11 & Wayland)
                socket_path = os.path.join(
                    tempfile.gettempdir(), f"{info.name}_ipc.sock"
                )

                if os.path.exists(socket_path):
                    try:
                        os.remove(socket_path)
                    except OSError:
                        pass

                server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)

                try:
                    server.bind(socket_path)
                except OSError:
                    server.close()
                    return

                self.socket_path = socket_path
            else:
                # Localhost TCP Socket for Windows
                port = (
                    50000 + int(hashlib.md5(info.name.encode()).hexdigest(), 16) % 10000
                )

                server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

                try:
                    server.bind(("127.0.0.1", port))
                except OSError:
                    server.close()
                    return

            self.server = server
            server.listen(5)

            while self.running:
                try:
                    conn, _ = server.accept()
                except OSError:
                    break

                try:
                    with conn:
                        req_data = conn.recv(1024).decode("utf-8", errors="ignore").strip()

                        if req_data == "RAISE":
                            # Safely trigger the Tkinter event from the background thread
                            self.schedule(self.raise_window)
                        elif req_data.startswith("COUNTRY:"):
                            if self.player:
                                country_payload = req_data.split(":", 1)[1]
                                self.schedule(
                                    self.player.set_country_from_globe, country_payload
                                )
                except Exception:
                    continue

        thread = threading.Thread(target=listener, daemon=True)
        thread.start()

    def stop(self) -> None:
        self.running = False

        if self.server is not None:
            # close() alone doesn't wake a thread blocked in accept() on Linux.
            try:
                self.server.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

            try:
                self.server.close()
            except OSError:
                pass

            self.server = None

        if self.socket_path and os.path.exists(self.socket_path):
            try:
                os.remove(self.socket_path)
            except OSError:
                pass

            self.socket_path = None

    def raise_window(self) -> None:
        if self.root.state() == "iconic":
            self.root.deiconify()

        if os.name == "posix":
            self.root.withdraw()
            self.root.deiconify()

        self.root.attributes("-topmost", True)
        self.root.attributes("-topmost", False)
        self.root.lift()
        self.root.focus_force()
