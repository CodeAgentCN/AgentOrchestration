"""Tests for AgentSandbox deterministic cleanup and ResourceLimits validation."""
import os
import time
import pytest
from src.agent.sandbox import AgentSandbox, ResourceLimits, ConfigError


class TestResourceLimits:
    def test_default_values(self):
        limits = ResourceLimits()
        assert limits.cpu_time == 60
        assert limits.memory_mb == 512
        assert limits.disk_mb == 100

    def test_custom_values(self):
        limits = ResourceLimits(cpu_time=120, memory_mb=1024, disk_mb=500)
        assert limits.cpu_time == 120
        assert limits.memory_mb == 1024
        assert limits.disk_mb == 500

    def test_cpu_time_negative(self):
        with pytest.raises(ConfigError, match="positive"):
            ResourceLimits(cpu_time=-1)

    def test_cpu_time_zero(self):
        with pytest.raises(ConfigError, match="positive"):
            ResourceLimits(cpu_time=0)

    def test_memory_mb_negative(self):
        with pytest.raises(ConfigError, match="positive"):
            ResourceLimits(memory_mb=-512)

    def test_disk_mb_negative(self):
        with pytest.raises(ConfigError, match="positive"):
            ResourceLimits(disk_mb=-100)

    def test_cpu_time_non_integer(self):
        with pytest.raises(ConfigError, match="must be an integer"):
            ResourceLimits(cpu_time="60")

    def test_memory_mb_float(self):
        with pytest.raises(ConfigError, match="must be an integer"):
            ResourceLimits(memory_mb=512.5)

    def test_disk_mb_none(self):
        with pytest.raises(ConfigError, match="must be an integer"):
            ResourceLimits(disk_mb=None)

    def test_config_error_subclass(self):
        assert issubclass(ConfigError, Exception)
        with pytest.raises(ConfigError):
            ResourceLimits(cpu_time=-10)


class TestAgentSandboxCleanup:
    def test_create_and_destroy(self):
        sandbox = AgentSandbox()
        path = sandbox.create("test-agent")
        assert path.exists()
        assert sandbox.destroy("test-agent") is True
        assert not path.exists()

    def test_cleanup_all_removes_all(self):
        sandbox = AgentSandbox()
        sandbox.create("agent-a")
        sandbox.create("agent-b")
        sandbox.create("agent-c")
        sandbox.cleanup_all()
        assert sandbox.get_path("agent-a") is None
        assert sandbox.get_path("agent-b") is None
        assert sandbox.get_path("agent-c") is None

    def test_destroy_nonexistent(self):
        sandbox = AgentSandbox()
        assert sandbox.destroy("nonexistent") is False

    def test_cleanup_all_empty(self):
        sandbox = AgentSandbox()
        sandbox.cleanup_all()  # should not raise
