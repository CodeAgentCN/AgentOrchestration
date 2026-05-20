"""Tests for pinning resolved handler per attempt."""

import pytest
from src.agent.registry import AgentRegistry


class TestHandlerPinning:
    """Test suite for handler pinning during run."""

    def test_pin_handler_success(self):
        """Pinning a handler should succeed for existing agent."""
        registry = AgentRegistry()
        agent_id = registry.register("test", "test")
        assert registry.pin_handler(agent_id, "my_handler") == True

    def test_pin_handler_nonexistent_agent(self):
        """Pinning a handler on nonexistent agent should fail."""
        registry = AgentRegistry()
        assert registry.pin_handler("nonexistent", "handler") == False

    def test_get_pinned_handler(self):
        """Getting a pinned handler should return its version."""
        registry = AgentRegistry()
        agent_id = registry.register("test", "test")
        registry.pin_handler(agent_id, "my_handler")
        version = registry.get_pinned_handler(agent_id, "my_handler")
        assert version == "1.0.0"

    def test_get_unpinned_handler(self):
        """Getting an unpinned handler should return None."""
        registry = AgentRegistry()
        agent_id = registry.register("test", "test")
        assert registry.get_pinned_handler(agent_id, "unknown") is None

    def test_clear_pins(self):
        """Clearing pins should remove all pinned handlers."""
        registry = AgentRegistry()
        agent_id = registry.register("test", "test")
        registry.pin_handler(agent_id, "handler1")
        registry.pin_handler(agent_id, "handler2")
        assert registry.clear_pins(agent_id) == True
        assert registry.get_pinned_handler(agent_id, "handler1") is None

    def test_pin_persists_across_calls(self):
        """Pinned handler should persist during the run."""
        registry = AgentRegistry()
        agent_id = registry.register("test", "test")
        registry.pin_handler(agent_id, "my_handler")
        # Simulate mid-run resolution
        v1 = registry.get_pinned_handler(agent_id, "my_handler")
        v2 = registry.get_pinned_handler(agent_id, "my_handler")
        assert v1 == v2  # Same version each time

    def test_multiple_agents_independent_pins(self):
        """Multiple agents should have independent pin states."""
        registry = AgentRegistry()
        a1 = registry.register("agent1", "test")
        a2 = registry.register("agent2", "test")
        registry.pin_handler(a1, "handler_a")
        registry.pin_handler(a2, "handler_b")
        assert registry.get_pinned_handler(a1, "handler_b") is None
        assert registry.get_pinned_handler(a2, "handler_a") is None
