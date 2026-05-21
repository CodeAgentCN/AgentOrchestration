"""Configuration management module."""

import os
import json
from typing import Any, Dict, Optional


class Config:
    def __init__(self, config_path: Optional[str] = None):
        self._data: Dict[str, Any] = {}
        if config_path:
            self.load(config_path)
        self._load_env_overrides()

    def load(self, path: str) -> None:
        """Load configuration from a file.

        Supports JSON (.json) and YAML (.yaml / .yml) files.
        Raises ValueError if the file extension is not supported or parsing fails.
        """
        ext = os.path.splitext(path)[1].lower()

        with open(path) as f:
            raw = f.read()

        if ext in (".json",):
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError as e:
                raise ValueError(
                    f"Failed to parse JSON config file '{path}': {e}"
                ) from e
        elif ext in (".yaml", ".yml"):
            try:
                import yaml
            except ImportError:
                raise ValueError(
                    "YAML config files require PyYAML. "
                    "Install it with: pip install pyyaml"
                )
            try:
                parsed = yaml.safe_load(raw)
            except yaml.YAMLError as e:
                raise ValueError(
                    f"Failed to parse YAML config file '{path}': {e}"
                ) from e
            if parsed is None:
                parsed = {}
        else:
            raise ValueError(
                f"Unsupported config file format: '{ext}'. "
                f"Only .json, .yaml, and .yml files are supported."
            )

        if not isinstance(parsed, dict):
            raise ValueError(
                f"Config file '{path}' must contain a top-level JSON object (dict), "
                f"got {type(parsed).__name__}"
            )

        self._data = parsed

    def _load_env_overrides(self) -> None:
        prefix = "AO_"
        for key, value in os.environ.items():
            if key.startswith(prefix):
                config_key = key[len(prefix):].lower().replace("_", ".")
                self._set_nested(config_key, value)

    def _set_nested(self, key: str, value: Any) -> None:
        parts = key.split(".")
        current = self._data
        for part in parts[:-1]:
            if part not in current:
                current[part] = {}
            current = current[part]
        current[parts[-1]] = value

    def get(self, key: str, default: Any = None) -> Any:
        parts = key.split(".")
        current = self._data
        for part in parts:
            if isinstance(current, dict):
                current = current.get(part)
                if current is None:
                    return default
            else:
                return default
        return current

    def set(self, key: str, value: Any) -> None:
        self._set_nested(key, value)

    def to_dict(self) -> Dict:
        return self._data
