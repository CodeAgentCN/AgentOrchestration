import json
import os
import pytest
from src.common.config import Config


class TestConfig:
    def test_load_config(self, tmp_path):
        config_file = tmp_path / "config.json"
        config_file.write_text('{"app": {"name": "test", "port": 8080}}')
        config = Config(str(config_file))
        assert config.get("app.name") == "test"
        assert config.get("app.port") == 8080

    def test_reload_atomic_keeps_old_on_failure(self, tmp_path):
        """Reload should not modify _data if parsing fails (atomic reload)."""
        config_file = tmp_path / "config.json"
        config_file.write_text('{"valid": "data"}')
        config = Config(str(config_file))
        assert config.get("valid") == "data"

        # Write an invalid file
        config_file.write_text("{invalid json}")
        with pytest.raises(ValueError):
            config.load(str(config_file))

        # Original data must be preserved
        assert config.get("valid") == "data"
        assert config.to_dict() == {"valid": "data"}

    def test_reload_atomic_bad_type(self, tmp_path):
        """Reload should not modify _data if parsed value is not a dict."""
        config_file = tmp_path / "config.json"
        config_file.write_text('{"key": "value"}')
        config = Config(str(config_file))
        assert config.get("key") == "value"

        # Write a valid JSON but not a dict
        config_file.write_text('"just a string"')
        with pytest.raises(ValueError, match="must contain a top-level JSON object"):
            config.load(str(config_file))

        # Original data must be preserved
        assert config.get("key") == "value"

    def test_default_value(self):
        config = Config()
        assert config.get("nonexistent.key", "default") == "default"

    def test_set_value(self):
        config = Config()
        config.set("database.host", "localhost")
        assert config.get("database.host") == "localhost"

    def test_nested_set(self):
        config = Config()
        config.set("a.b.c.d", "value")
        assert config.get("a.b.c.d") == "value"

    def test_to_dict(self):
        config = Config()
        config.set("key1", "value1")
        config.set("key2", "value2")
        data = config.to_dict()
        assert data["key1"] == "value1"
        assert data["key2"] == "value2"
