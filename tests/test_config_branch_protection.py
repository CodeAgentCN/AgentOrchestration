"""Tests for Config branch-scalar conflict detection."""

import pytest
from src.common.config import Config, ConfigError


class TestConfigBranchProtection:
    """Test that Config._set_nested blocks branch replacement by scalar values."""

    def test_normal_nested_set_works(self):
        """Setting nested keys on empty config should work."""
        c = Config()
        c.set("app.name", "test")
        c.set("app.version", "1.0")
        assert c.get("app.name") == "test"
        assert c.get("app.version") == "1.0"

    def test_branch_scalar_conflict_raises_error(self):
        """Setting a nested key where intermediate key is scalar should raise."""
        c = Config()
        c.set("app", "myapp")
        with pytest.raises(ConfigError, match="scalar"):
            c.set("app.name", "test")

    def test_deep_nesting_works(self):
        """Deep nested config should work."""
        c = Config()
        c.set("a.b.c.d", "deep")
        assert c.get("a.b.c.d") == "deep"

    def test_sibling_keys_work(self):
        """Sibling keys under the same parent should work."""
        c = Config()
        c.set("logging.level", "info")
        c.set("logging.format", "json")
        assert c.get("logging.level") == "info"
        assert c.get("logging.format") == "json"

    def test_scalar_conflict_detected_at_correct_depth(self):
        """Error should pinpoint the exact conflicting path."""
        c = Config()
        c.set("a.b", "scalar")
        with pytest.raises(ConfigError) as excinfo:
            c.set("a.b.c", "value")
        assert "a.b" in str(excinfo.value)

    def test_env_override_with_existing_scalar_raises(self, monkeypatch):
        """Environment overrides on scalar branches should raise."""
        monkeypatch.setenv("AO_APP_NAME", "override")
        c = Config()
        c.set("app", "scalar")
        with pytest.raises(ConfigError, match="scalar"):
            c._load_env_overrides()

    def test_int_scalar_conflict(self):
        """Integer scalar values should also be protected."""
        c = Config()
        c.set("timeout", 30)
        with pytest.raises(ConfigError, match="int"):
            c.set("timeout.value", "invalid")

    def test_bool_scalar_conflict(self):
        """Boolean scalar values should also be protected."""
        c = Config()
        c.set("enabled", True)
        with pytest.raises(ConfigError, match="bool"):
            c.set("enabled.detail", "yes")
