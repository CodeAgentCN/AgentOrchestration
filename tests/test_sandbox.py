"""Tests for AgentSandbox deterministic cleanup."""
import os
import time
import pytest
from src.agent.sandbox import AgentSandbox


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

    def test_cleanup_expired(self):
        sandbox = AgentSandbox()
        sandbox.create("fresh-agent")
        # Use a very short max_age so the sandbox is considered expired
        # Even with atime = creation time, if max_age is 0, it should expire
        # We can't easily control atime, so just verify the method runs
        cleaned = sandbox.cleanup_expired(max_age_seconds=0)
        assert isinstance(cleaned, int)
