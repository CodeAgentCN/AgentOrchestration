"""Matrix Expander — Validates and enforces limits on workflow matrix
expansion (dynamic fan-out).

The matrix expander is responsible for:
  - Enforcing maximum expansion limits to prevent unbounded fan-out.
  - Tracking active and completed expansions per workflow.
  - Rejecting expansions that violate policy before they commit.
  - Logging audit records and emitting metrics for each decision.

Usage:
    expander = MatrixExpander()
    expander.validate(workflow_name="data_pipeline", expected_count=5)
    branch_id = expander.expand(workflow_name="data_pipeline", payloads=[...])
    expander.complete(branch_id)
"""

import logging
import time
from typing import Any, Dict, List, Optional
from uuid import uuid4

from src.common.errors import MatrixExpansionError
from src.common.metrics import metrics

logger = logging.getLogger(__name__)

# Default limits
DEFAULT_MAX_EXPANSION = 1000
DEFAULT_MAX_ACTIVE_BRANCHES = 100


class ExpansionRecord:
    """Tracks a single expansion branch within a workflow fan-out."""

    def __init__(
        self,
        workflow_name: str,
        branch_index: int,
        total_count: int,
        payload: Any = None,
    ):
        self.branch_id = str(uuid4())
        self.workflow_name = workflow_name
        self.branch_index = branch_index
        self.total_count = total_count
        self.payload = payload
        self.created_at = time.time()
        self.completed_at: Optional[float] = None
        self.status = "active"

    def complete(self) -> None:
        self.completed_at = time.time()
        self.status = "completed"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "branch_id": self.branch_id,
            "workflow_name": self.workflow_name,
            "branch_index": self.branch_index,
            "total_count": self.total_count,
            "status": self.status,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
        }


class MatrixExpander:
    """Validates and enforces matrix expansion limits.

    Configuration (passed at init or via properties):
        max_expansion (int): Maximum total branches allowed per workflow.
            Default: 1000
        max_active_branches (int): Maximum concurrently active branches
            per workflow. Default: 100
    """

    def __init__(
        self,
        max_expansion: int = DEFAULT_MAX_EXPANSION,
        max_active_branches: int = DEFAULT_MAX_ACTIVE_BRANCHES,
    ):
        if max_expansion <= 0:
            raise ValueError("max_expansion must be a positive integer")
        if max_active_branches <= 0:
            raise ValueError(
                "max_active_branches must be a positive integer"
            )
        if max_active_branches > max_expansion:
            raise ValueError(
                "max_active_branches cannot exceed max_expansion"
            )

        self.max_expansion = max_expansion
        self.max_active_branches = max_active_branches
        # Per-workflow tracking: workflow_name -> list of ExpansionRecord
        self._branches: Dict[str, List[ExpansionRecord]] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def validate(self, workflow_name: str, expected_count: int) -> None:
        """Validate that expanding *expected_count* branches is permitted.

        Raises:
            MatrixExpansionError: if the expansion would violate limits.
        """
        if expected_count <= 0:
            raise MatrixExpansionError(
                f"Matrix expansion count must be positive, got "
                f"{expected_count}",
                workflow_name=workflow_name,
                max_allowed=self.max_expansion,
            )

        records = self._branches.get(workflow_name, [])
        active_count = sum(1 for r in records if r.status == "active")
        total_count = len(records)

        # Check total expansion limit
        project_total = total_count + expected_count
        if project_total > self.max_expansion:
            raise MatrixExpansionError(
                f"Matrix expansion would exceed "
                f"max_expansion={self.max_expansion}: "
                f"existing={total_count}, new={expected_count}, "
                f"projected={project_total}",
                workflow_name=workflow_name,
                current_count=total_count,
                max_allowed=self.max_expansion,
            )

        # Check active branches limit
        project_active = active_count + expected_count
        if project_active > self.max_active_branches:
            raise MatrixExpansionError(
                f"Matrix expansion would exceed "
                f"max_active_branches={self.max_active_branches}: "
                f"active={active_count}, new={expected_count}, "
                f"projected={project_active}",
                workflow_name=workflow_name,
                current_count=active_count,
                max_allowed=self.max_active_branches,
            )

        # All validations passed
        logger.info(
            "Matrix expansion validated",
            extra={
                "workflow_name": workflow_name,
                "expected_count": expected_count,
                "total_count": total_count,
                "active_count": active_count,
                "max_expansion": self.max_expansion,
                "max_active_branches": self.max_active_branches,
            },
        )
        metrics.increment("matrix.validation.passed")

    def expand(self, workflow_name: str, payloads: List[Any]) -> List[str]:
        """Execute a validated expansion, creating branch records.

        This is the pre-dispatch binding point: it records every branch
        BEFORE any scheduling/routing happens, so a bad graph cannot
        start executing.

        Args:
            workflow_name: The workflow to expand.
            payloads: List of payloads, one per branch.

        Returns:
            List of branch IDs (one per payload).

        Raises:
            MatrixExpansionError: if validation fails.
        """
        # Validate FIRST — fail-fast before mutating state
        self.validate(workflow_name, len(payloads))
        return self._record_branches(workflow_name, payloads)

    def complete(self, branch_id: str) -> bool:
        """Mark an expansion branch as completed.

        Args:
            branch_id: The branch identifier returned by expand().

        Returns:
            True if the branch was found and marked completed.
        """
        for records in self._branches.values():
            for record in records:
                if (
                    record.branch_id == branch_id
                    and record.status == "active"
                ):
                    record.complete()
                    logger.info(
                        "Matrix branch completed",
                        extra={
                            "branch_id": branch_id,
                            "workflow_name": record.workflow_name,
                        },
                    )
                    metrics.increment("matrix.branch.completed")
                    return True
        logger.warning(
            "Matrix branch not found or already completed",
            extra={"branch_id": branch_id},
        )
        return False

    def get_workflow_summary(
        self, workflow_name: str
    ) -> Dict[str, Any]:
        """Return a summary of the expansion state for a workflow.

        This is used for audit/logging without exposing private
        runtime data.
        """
        records = self._branches.get(workflow_name, [])
        active = [r for r in records if r.status == "active"]
        completed = [r for r in records if r.status == "completed"]
        return {
            "workflow_name": workflow_name,
            "total_branches": len(records),
            "active_branches": len(active),
            "completed_branches": len(completed),
            "max_expansion": self.max_expansion,
            "max_active_branches": self.max_active_branches,
        }

    def get_active_count(self, workflow_name: str) -> int:
        """Return the number of currently active (in-progress) branches."""
        records = self._branches.get(workflow_name, [])
        return sum(1 for r in records if r.status == "active")

    def reset(self, workflow_name: Optional[str] = None) -> None:
        """Reset expansion tracking for a workflow (or all workflows)."""
        if workflow_name:
            self._branches.pop(workflow_name, None)
        else:
            self._branches.clear()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _record_branches(
        self, workflow_name: str, payloads: List[Any]
    ) -> List[str]:
        if workflow_name not in self._branches:
            self._branches[workflow_name] = []

        branch_ids: List[str] = []
        existing_count = len(self._branches[workflow_name])
        for i, payload in enumerate(payloads):
            record = ExpansionRecord(
                workflow_name=workflow_name,
                branch_index=existing_count + i,
                total_count=len(payloads),
                payload=payload,
            )
            self._branches[workflow_name].append(record)
            branch_ids.append(record.branch_id)

        metrics.increment("matrix.branch.created", len(payloads))
        metrics.gauge(
            f"matrix.active.{workflow_name}",
            self.get_active_count(workflow_name),
        )
        logger.info(
            "Matrix expanded %d branches for workflow '%s'",
            len(payloads),
            workflow_name,
            extra={
                "workflow_name": workflow_name,
                "branch_count": len(payloads),
                "total_branches": len(
                    self._branches[workflow_name]
                ),
            },
        )
        return branch_ids
