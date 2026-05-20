"""Tests for matrix expansion validation — $5k bounty issue #205."""

import pytest

from src.common.errors import MatrixExpansionError
from src.orchestrator.matrix import (
    DEFAULT_MAX_ACTIVE_BRANCHES,
    DEFAULT_MAX_EXPANSION,
    ExpansionRecord,
    MatrixExpander,
)
from src.orchestrator.workflow import WorkflowManager, WorkflowStep


# ============================================================================
# MatrixExpander — Unit tests
# ============================================================================


class TestMatrixExpanderInit:
    def test_default_limits(self):
        expander = MatrixExpander()
        assert expander.max_expansion == DEFAULT_MAX_EXPANSION
        assert expander.max_active_branches == DEFAULT_MAX_ACTIVE_BRANCHES

    def test_custom_limits(self):
        expander = MatrixExpander(max_expansion=50, max_active_branches=10)
        assert expander.max_expansion == 50
        assert expander.max_active_branches == 10

    def test_invalid_max_expansion_zero(self):
        with pytest.raises(ValueError, match="positive integer"):
            MatrixExpander(max_expansion=0)

    def test_invalid_max_expansion_negative(self):
        with pytest.raises(ValueError, match="positive integer"):
            MatrixExpander(max_expansion=-1)

    def test_invalid_max_active_branches_zero(self):
        with pytest.raises(ValueError, match="positive integer"):
            MatrixExpander(max_active_branches=0)

    def test_invalid_active_exceeds_expansion(self):
        with pytest.raises(ValueError, match="cannot exceed"):
            MatrixExpander(max_expansion=10, max_active_branches=20)


class TestMatrixExpanderValidate:
    def test_validate_pass(self):
        expander = MatrixExpander(max_expansion=100, max_active_branches=10)
        expander.validate("test-workflow", 5)

    def test_validate_zero_count(self):
        expander = MatrixExpander()
        with pytest.raises(MatrixExpansionError, match="positive"):
            expander.validate("test-workflow", 0)

    def test_validate_negative_count(self):
        expander = MatrixExpander()
        with pytest.raises(MatrixExpansionError, match="positive"):
            expander.validate("test-workflow", -1)

    def test_validate_exceeds_max_expansion(self):
        expander = MatrixExpander(max_expansion=10, max_active_branches=10)
        with pytest.raises(MatrixExpansionError, match="max_expansion"):
            expander.validate("test-workflow", 11)

    def test_validate_exceeds_active_after_existing(self):
        expander = MatrixExpander(max_expansion=100, max_active_branches=5)
        expander.expand("test-workflow", ["a", "b", "c"])
        with pytest.raises(MatrixExpansionError, match="max_active"):
            expander.validate("test-workflow", 3)

    def test_validate_exceeds_total_after_existing(self):
        expander = MatrixExpander(max_expansion=5, max_active_branches=5)
        expander.expand("test-workflow", ["a", "b", "c"])
        with pytest.raises(MatrixExpansionError, match="max_expansion"):
            expander.validate("test-workflow", 3)

    def test_validate_after_completions_allows_new(self):
        """Completed branches should free up active slots."""
        expander = MatrixExpander(max_expansion=10, max_active_branches=2)
        branch_ids = expander.expand("test-workflow", ["a", "b"])
        expander.complete(branch_ids[0])
        expander.validate("test-workflow", 1)

    def test_validate_multiple_workflows_isolated(self):
        expander = MatrixExpander(max_expansion=5, max_active_branches=5)
        expander.expand("wf-a", ["a1", "a2", "a3"])
        expander.validate("wf-b", 5)


class TestMatrixExpanderExpand:
    def test_expand_returns_branch_ids(self):
        expander = MatrixExpander(max_expansion=100, max_active_branches=10)
        branch_ids = expander.expand("test-workflow", ["p1", "p2", "p3"])
        assert len(branch_ids) == 3
        assert all(isinstance(bid, str) for bid in branch_ids)
        assert len(set(branch_ids)) == 3

    def test_expand_increments_internal_state(self):
        expander = MatrixExpander(max_expansion=100, max_active_branches=10)
        expander.expand("test-workflow", ["a", "b"])
        assert expander.get_active_count("test-workflow") == 2
        summary = expander.get_workflow_summary("test-workflow")
        assert summary["total_branches"] == 2
        assert summary["active_branches"] == 2

    def test_expand_stores_payloads(self):
        expander = MatrixExpander(max_expansion=100, max_active_branches=10)
        payloads = [{"id": 1, "data": "first"},
                    {"id": 2, "data": "second"}]
        expander.expand("test-workflow", payloads)
        records = expander._branches["test-workflow"]
        assert len(records) == 2
        assert records[0].payload == payloads[0]
        assert records[1].payload == payloads[1]

    def test_expand_validates_before_mutating(self):
        """Validation must happen BEFORE recording branches."""
        expander = MatrixExpander(max_expansion=3, max_active_branches=3)
        expander.expand("test-workflow", ["a", "b"])
        with pytest.raises(MatrixExpansionError):
            expander.expand("test-workflow", ["c", "d", "e"])
        assert expander.get_active_count("test-workflow") == 2

    def test_expand_empty_payloads(self):
        expander = MatrixExpander(max_expansion=100, max_active_branches=10)
        with pytest.raises(MatrixExpansionError, match="positive"):
            expander.expand("test-workflow", [])

    def test_expand_multiple_workflows_independent(self):
        expander = MatrixExpander(max_expansion=100, max_active_branches=10)
        ids_a = expander.expand("wf-a", ["a1", "a2"])
        ids_b = expander.expand("wf-b", ["b1", "b2", "b3"])
        assert len(ids_a) == 2
        assert len(ids_b) == 3
        assert expander.get_active_count("wf-a") == 2
        assert expander.get_active_count("wf-b") == 3


class TestMatrixExpanderComplete:
    def test_complete_branch(self):
        expander = MatrixExpander(max_expansion=100, max_active_branches=10)
        branch_ids = expander.expand("test-workflow", ["a", "b"])
        assert expander.complete(branch_ids[0]) is True
        assert expander.get_active_count("test-workflow") == 1

    def test_complete_nonexistent_branch(self):
        expander = MatrixExpander()
        assert expander.complete("nonexistent-id") is False

    def test_complete_already_completed_branch(self):
        expander = MatrixExpander(max_expansion=100, max_active_branches=10)
        branch_ids = expander.expand("test-workflow", ["a"])
        assert expander.complete(branch_ids[0]) is True
        assert expander.complete(branch_ids[0]) is False

    def test_complete_frees_active_slot(self):
        """After completing, the active slot should be available."""
        expander = MatrixExpander(max_expansion=100, max_active_branches=2)
        b1 = expander.expand("test-workflow", ["a", "b"])
        expander.complete(b1[0])
        b2 = expander.expand("test-workflow", ["c"])
        assert len(b2) == 1


class TestMatrixExpanderReset:
    def test_reset_specific_workflow(self):
        expander = MatrixExpander(max_expansion=100, max_active_branches=10)
        expander.expand("wf-a", ["a1"])
        expander.expand("wf-b", ["b1"])
        expander.reset("wf-a")
        assert expander.get_active_count("wf-a") == 0
        assert expander.get_active_count("wf-b") == 1

    def test_reset_all_workflows(self):
        expander = MatrixExpander(max_expansion=100, max_active_branches=10)
        expander.expand("wf-a", ["a1"])
        expander.expand("wf-b", ["b1"])
        expander.reset()
        assert expander.get_active_count("wf-a") == 0
        assert expander.get_active_count("wf-b") == 0


class TestMatrixExpanderSummary:
    def test_summary_empty(self):
        expander = MatrixExpander()
        summary = expander.get_workflow_summary("nonexistent")
        assert summary["total_branches"] == 0
        assert summary["active_branches"] == 0
        assert summary["completed_branches"] == 0

    def test_summary_with_data(self):
        expander = MatrixExpander(max_expansion=100, max_active_branches=10)
        branch_ids = expander.expand("test-workflow", ["a", "b", "c"])
        expander.complete(branch_ids[0])
        summary = expander.get_workflow_summary("test-workflow")
        assert summary["total_branches"] == 3
        assert summary["active_branches"] == 2
        assert summary["completed_branches"] == 1

    def test_summary_includes_limits(self):
        expander = MatrixExpander(max_expansion=50, max_active_branches=10)
        summary = expander.get_workflow_summary("test-workflow")
        assert summary["max_expansion"] == 50
        assert summary["max_active_branches"] == 10


# ============================================================================
# ExpansionRecord — Unit tests
# ============================================================================


class TestExpansionRecord:
    def test_initial_state(self):
        record = ExpansionRecord("test-wf", 0, 5, payload={"key": "val"})
        assert record.status == "active"
        assert record.branch_index == 0
        assert record.total_count == 5
        assert record.payload == {"key": "val"}
        assert record.completed_at is None

    def test_complete(self):
        record = ExpansionRecord("test-wf", 0, 5)
        record.complete()
        assert record.status == "completed"
        assert record.completed_at is not None

    def test_to_dict(self):
        record = ExpansionRecord("test-wf", 2, 10)
        d = record.to_dict()
        assert d["workflow_name"] == "test-wf"
        assert d["branch_index"] == 2
        assert d["total_count"] == 10
        assert d["status"] == "active"
        assert d["completed_at"] is None


# ============================================================================
# Integration test: WorkflowManager uses MatrixExpander
# ============================================================================


class TestWorkflowManagerIntegration:
    def test_expand_workflow_delegates_to_matrix_expander(self):
        expander = MatrixExpander(max_expansion=100, max_active_branches=10)
        manager = WorkflowManager(matrix_expander=expander)
        bids = manager.expand_workflow("data-pipeline", [{"id": 1},
                                                         {"id": 2}])
        assert len(bids) == 2
        assert expander.get_active_count("data-pipeline") == 2

    def test_expand_workflow_rejects_excessive(self):
        expander = MatrixExpander(max_expansion=3, max_active_branches=3)
        manager = WorkflowManager(matrix_expander=expander)
        manager.expand_workflow("data-pipeline", [{"id": 1}, {"id": 2}])
        with pytest.raises(MatrixExpansionError):
            manager.expand_workflow("data-pipeline", [{"id": 3}, {"id": 4}])

    def test_workflow_manager_default_expander(self):
        manager = WorkflowManager()
        assert manager.matrix_expander is not None
        assert manager.matrix_expander.max_expansion == DEFAULT_MAX_EXPANSION

    def test_workflow_create_and_execute(self):
        manager = WorkflowManager()
        wf = manager.create_workflow("test")
        wf.add_step(WorkflowStep("step1", lambda: "done"))
        assert manager.execute_workflow(wf.id) is True
        assert wf.status.name == "COMPLETED"


# ============================================================================
# Dynamic fan-out regression test (bounty acceptance criterion)
# ============================================================================


class TestDynamicFanOutRegression:
    """Regression test covering the dynamic fan-out trigger path.

    This test simulates the scenario from issue #205 where:
    - A workflow enters the dynamic fan-out path
    - The matrix expander validates expansion limits BEFORE committing
    - Invalid expansions are rejected at pre-dispatch binding time
    """

    def test_dynamic_fan_out_happy_path(self):
        """A valid fan-out should proceed through validation."""
        expander = MatrixExpander(max_expansion=100, max_active_branches=10)
        manager = WorkflowManager(matrix_expander=expander)

        bids = manager.expand_workflow("fanout-wf", [
            {"agent": "a1", "task": "process"},
            {"agent": "a2", "task": "process"},
            {"agent": "a3", "task": "process"},
            {"agent": "a4", "task": "process"},
            {"agent": "a5", "task": "process"},
        ])
        assert len(bids) == 5
        summary = expander.get_workflow_summary("fanout-wf")
        assert summary["active_branches"] == 5

    def test_dynamic_fan_out_too_large(self):
        """An overly large fan-out should be rejected at binding time."""
        expander = MatrixExpander(max_expansion=3, max_active_branches=3)
        manager = WorkflowManager(matrix_expander=expander)

        with pytest.raises(MatrixExpansionError) as excinfo:
            manager.expand_workflow("fanout-wf", [
                {"agent": f"a{i}"} for i in range(10)
            ])
        assert "max_expansion" in str(excinfo.value)

    def test_dynamic_fan_out_too_many_active(self):
        """Too many concurrent active branches should be rejected."""
        expander = MatrixExpander(max_expansion=100, max_active_branches=2)
        manager = WorkflowManager(matrix_expander=expander)

        manager.expand_workflow("fanout-wf", [
            {"agent": "a1"}, {"agent": "a2"},
        ])
        with pytest.raises(MatrixExpansionError) as excinfo:
            manager.expand_workflow("fanout-wf", [
                {"agent": "a3"},
            ])
        assert "max_active_branches" in str(excinfo.value)

    def test_dynamic_fan_out_zero_branches_rejected(self):
        """Zero branches should be rejected as invalid."""
        expander = MatrixExpander(max_expansion=100, max_active_branches=10)
        manager = WorkflowManager(matrix_expander=expander)

        with pytest.raises(MatrixExpansionError) as excinfo:
            manager.expand_workflow("fanout-wf", [])
        assert "positive" in str(excinfo.value)

    def test_dynamic_fan_out_recovery_after_completion(self):
        """After branches complete, new branches should be allowed."""
        expander = MatrixExpander(max_expansion=100, max_active_branches=2)
        manager = WorkflowManager(matrix_expander=expander)

        b1 = manager.expand_workflow("fanout-wf",
                                     [{"agent": "a1"}, {"agent": "a2"}])
        expander.complete(b1[0])
        b2 = manager.expand_workflow("fanout-wf", [{"agent": "a3"}])
        assert len(b2) == 1

    def test_dynamic_fan_out_multiple_workflows_independent(self):
        """Different workflows should have independent limits."""
        expander = MatrixExpander(max_expansion=5, max_active_branches=5)
        manager = WorkflowManager(matrix_expander=expander)

        b1 = manager.expand_workflow("wf-a", [{"id": i} for i in range(5)])
        assert len(b1) == 5

        b2 = manager.expand_workflow("wf-b", [{"id": i} for i in range(5)])
        assert len(b2) == 5

    def test_workflow_state_preserved_on_rejection(self):
        """When expansion is rejected, lifecycle state is preserved."""
        expander = MatrixExpander(max_expansion=3, max_active_branches=3)
        manager = WorkflowManager(matrix_expander=expander)

        manager.expand_workflow("wf", [{"id": 1}, {"id": 2}])
        assert expander.get_active_count("wf") == 2

        with pytest.raises(MatrixExpansionError):
            manager.expand_workflow("wf", [{"id": 3}, {"id": 4}])

        assert expander.get_active_count("wf") == 2
