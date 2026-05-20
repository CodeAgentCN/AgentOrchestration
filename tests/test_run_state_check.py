"""Tests for agent run state validation before human step approval."""

import pytest
from src.agent.executor import AgentStateError


def test_agent_not_found_raises_error():
    """Executing on a non-existent agent should raise."""
    from src.agent.executor import AgentExecutor
    from src.agent.registry import AgentRegistry
    
    registry = AgentRegistry()
    executor = AgentExecutor(registry)
    
    with pytest.raises(AgentStateError, match="not found"):
        executor._check_run_state("nonexistent-id")


def test_agent_stopped_state_rejected():
    """Executing on a stopped agent should raise."""
    from src.agent.executor import AgentExecutor, AgentStateError
    from src.agent.registry import AgentRegistry, AgentStatus
    
    registry = AgentRegistry()
    agent_id = registry.register("test-agent", "test")
    registry.update_status(agent_id, AgentStatus.STOPPED)
    
    executor = AgentExecutor(registry)
    with pytest.raises(AgentStateError, match="stopped"):
        executor._check_run_state(agent_id)


def test_agent_failed_state_rejected():
    """Executing on a failed agent should raise."""
    from src.agent.executor import AgentExecutor, AgentStateError
    from src.agent.registry import AgentRegistry, AgentStatus
    
    registry = AgentRegistry()
    agent_id = registry.register("test-agent", "test")
    registry.update_status(agent_id, AgentStatus.FAILED)
    
    executor = AgentExecutor(registry)
    with pytest.raises(AgentStateError, match="failed"):
        executor._check_run_state(agent_id)


def test_agent_terminated_state_rejected():
    """Executing on a terminated agent should raise."""
    from src.agent.executor import AgentExecutor, AgentStateError
    from src.agent.registry import AgentRegistry, AgentStatus
    
    registry = AgentRegistry()
    agent_id = registry.register("test-agent", "test")
    registry.update_status(agent_id, AgentStatus.TERMINATED)
    
    executor = AgentExecutor(registry)
    with pytest.raises(AgentStateError, match="terminated"):
        executor._check_run_state(agent_id)


def test_agent_paused_state_rejected():
    """Executing on a paused agent should raise."""
    from src.agent.executor import AgentExecutor, AgentStateError
    from src.agent.registry import AgentRegistry, AgentStatus
    
    registry = AgentRegistry()
    agent_id = registry.register("test-agent", "test")
    registry.update_status(agent_id, AgentStatus.PAUSED)
    
    executor = AgentExecutor(registry)
    with pytest.raises(AgentStateError, match="paused"):
        executor._check_run_state(agent_id)


def test_agent_pending_state_accepted():
    """Executing on a pending agent should work."""
    from src.agent.executor import AgentExecutor
    from src.agent.registry import AgentRegistry
    
    registry = AgentRegistry()
    agent_id = registry.register("test-agent", "test")
    
    executor = AgentExecutor(registry)
    executor._check_run_state(agent_id)  # Should not raise


def test_agent_running_state_accepted():
    """Executing on a running agent should work."""
    from src.agent.executor import AgentExecutor
    from src.agent.registry import AgentRegistry, AgentStatus
    
    registry = AgentRegistry()
    agent_id = registry.register("test-agent", "test")
    registry.update_status(agent_id, AgentStatus.RUNNING)
    
    executor = AgentExecutor(registry)
    executor._check_run_state(agent_id)  # Should not raise
