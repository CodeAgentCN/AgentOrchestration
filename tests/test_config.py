import json
import os
import pytest
from src.common.config import Config


class TestConfig:
    def test_load_json_config(self, tmp_path):
        config_file = tmp_path / "config.json"
        config_file.write_text('{"app": {"name": "test", "port": 8080}}')
        config = Config(str(config_file))
        assert config.get("app.name") == "test"
        assert config.get("app.port") == 8080

    def test_load_yaml_config(self, tmp_path):
        pytest.importorskip("yaml")
        config_file = tmp_path / "config.yaml"
        config_file.write_text("app:\n  name: test\n  port: 8080\n")
        config = Config(str(config_file))
        assert config.get("app.name") == "test"
        assert config.get("app.port") == 8080

    def test_load_yaml_extension_yml(self, tmp_path):
        pytest.importorskip("yaml")
        config_file = tmp_path / "config.yml"
        config_file.write_text("app:\n  name: test\n  port: 8080\n")
        config = Config(str(config_file))
        assert config.get("app.name") == "test"
        assert config.get("app.port") == 8080

    def test_reject_unsupported_format(self, tmp_path):
        config_file = tmp_path / "config.toml"
        config_file.write_text("[app]\nname = 'test'\n")
        with pytest.raises(ValueError, match="Unsupported config file format"):
            Config(str(config_file))

    def test_reject_bad_json(self, tmp_path):
        config_file = tmp_path / "config.json"
        config_file.write_text("not valid json")
        with pytest.raises(ValueError, match="Failed to parse JSON"):
            Config(str(config_file))

    def test_reject_bad_yaml(self, tmp_path):
        pytest.importorskip("yaml")
        config_file = tmp_path / "config.yaml"
        config_file.write_text(": invalid yaml :")
        with pytest.raises(ValueError, match="Failed to parse YAML"):
            Config(str(config_file))

    def test_reject_non_dict_yaml(self, tmp_path):
        pytest.importorskip("yaml")
        config_file = tmp_path / "config.yaml"
        config_file.write_text("[1, 2, 3]\n")
        with pytest.raises(ValueError, match="must contain a top-level JSON object"):
            Config(str(config_file))

    def test_empty_yaml(self, tmp_path):
        pytest.importorskip("yaml")
        config_file = tmp_path / "config.yaml"
        config_file.write_text("")
        config = Config(str(config_file))
        assert config.to_dict() == {}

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
