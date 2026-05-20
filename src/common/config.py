"""Configuration management module."""

import os
import json
from typing import Any, Dict, Optional


class ConfigError(Exception):
    """Raised when a configuration operation is invalid."""
    pass


class Config:
    def __init__(self, config_path: Optional[str] = None):
        self._data: Dict[str, Any] = {}
        if config_path:
            self.load(config_path)
        self._load_env_overrides()

    def load(self, path: str) -> None:
        with open(path) as f:
            self._data = json.load(f)

    def _load_env_overrides(self) -> None:
        prefix = "AO_"
        for key, value in os.environ.items():
            if key.startswith(prefix):
                config_key = key[len(prefix):].lower().replace("_", ".")
                # Coerce numeric values (int/float)
                coerced = self._coerce_env_value(value)
                self._set_nested(config_key, coerced)

    def _coerce_env_value(self, value: str) -> Any:
        """Coerce environment variable string to appropriate Python type."""
        # Boolean coercion
        if value.lower() in ("true", "1", "yes"):
            return True
        if value.lower() in ("false", "0", "no"):
            return False
        # Integer coercion
        try:
            return int(value)
        except ValueError:
            pass
        # Float coercion
        try:
            return float(value)
        except ValueError:
            pass
        # Fallback: keep as string
        return value

    def _set_nested(self, key: str, value: Any) -> None:
        parts = key.split(".")
        current = self._data
        for i, part in enumerate(parts[:-1]):
            if part in current:
                if not isinstance(current[part], dict):
                    path_so_far = ".".join(parts[:i+1])
                    raise ConfigError(
                        f"Cannot set '{key}': '{path_so_far}' is a scalar value "
                        f"(type: {type(current[part]).__name__}), not a branch"
                    )
            else:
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
