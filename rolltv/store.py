import os
import json
import time
from typing import Any, cast

from rolltv.data import data
from rolltv.utils import utils


class Store:
    def write_json_atomic(self, file_path: str, payload: Any) -> None:
        config_dir = os.path.dirname(file_path)
        os.makedirs(config_dir, exist_ok=True)
        tmp_path = f"{file_path}.{os.getpid()}.{time.time_ns()}.tmp"

        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=4)

            os.replace(tmp_path, file_path)
        except Exception:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

            raise

    def load_data(self) -> dict[str, Any]:
        config_dir = os.path.dirname(data.data_file)
        os.makedirs(config_dir, exist_ok=True)

        if os.path.exists(data.data_file):
            try:
                with open(data.data_file, "r", encoding="utf-8") as f:
                    loaded = json.load(f)

                if isinstance(loaded, dict):
                    return cast(dict[str, Any], loaded)
            except Exception as e:
                utils.print(f"Failed to load data: {e}")

        return {}

    def save_data(self, payload: dict[str, Any]) -> None:
        try:
            self.write_json_atomic(data.data_file, payload)
        except Exception as e:
            utils.print(f"Failed to save data: {e}")

    def load_history(self) -> list[dict[str, Any]]:
        config_dir = os.path.dirname(data.history_file)
        os.makedirs(config_dir, exist_ok=True)

        if not os.path.exists(data.history_file):
            try:
                self.write_json_atomic(data.history_file, [])
            except Exception as e:
                utils.print(f"Failed to create history file: {e}")

        try:
            with open(data.history_file, "r", encoding="utf-8") as f:
                loaded = json.load(f)

            if isinstance(loaded, list):
                return [
                    ch
                    for ch in loaded
                    if isinstance(ch, dict) and ch.get("url") and ch.get("name")
                ]
        except Exception as e:
            utils.print(f"Failed to load history: {e}")

        return []

    def save_history(self, history: list[dict[str, Any]]) -> None:
        try:
            self.write_json_atomic(data.history_file, history)
        except Exception as e:
            utils.print(f"Failed to save history: {e}")


store = Store()
