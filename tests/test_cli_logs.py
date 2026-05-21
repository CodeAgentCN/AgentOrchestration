"""Tests for CLI log tail validation."""

import sys
import pytest
from unittest.mock import patch
from src.cli.main import cli


class TestCliLogs:
    """Test suite for CLI logs command tail validation."""

    def test_logs_default_tail(self):
        """Default tail should be 50."""
        testargs = ["prog", "logs", "agent-123"]
        with patch.object(sys, "argv", testargs):
            with patch("builtins.print") as mock_print:
                try:
                    cli()
                except SystemExit:
                    pass
                # Verify fetch message uses default 50
                calls = [str(c) for c in mock_print.call_args_list]
                assert any("50 lines" in c for c in calls), (
                    f"Expected '50 lines' in output, got: {calls}"
                )

    def test_logs_valid_tail_within_limit(self):
        """Custom tail within limit should pass validation."""
        testargs = ["prog", "logs", "agent-123", "--tail", "5000"]
        with patch.object(sys, "argv", testargs):
            with patch("builtins.print") as mock_print:
                try:
                    cli()
                except SystemExit:
                    pass
                calls = [str(c) for c in mock_print.call_args_list]
                assert any("5000 lines" in c for c in calls), (
                    f"Expected '5000 lines' in output, got: {calls}"
                )

    def test_logs_tail_too_large(self):
        """Tail exceeding max should error."""
        testargs = ["prog", "logs", "agent-123", "--tail", "99999"]
        with patch.object(sys, "argv", testargs):
            with patch("builtins.print") as mock_print:
                with pytest.raises(SystemExit) as exc_info:
                    cli()
                assert exc_info.value.code == 1
                calls = [str(c) for c in mock_print.call_args_list]
                assert any("must be between" in c.lower() or "Error" in c for c in calls), (
                    f"Expected error message, got: {calls}"
                )

    def test_logs_tail_zero(self):
        """Tail of 0 should error."""
        testargs = ["prog", "logs", "agent-123", "--tail", "0"]
        with patch.object(sys, "argv", testargs):
            with patch("builtins.print") as mock_print:
                with pytest.raises(SystemExit) as exc_info:
                    cli()
                assert exc_info.value.code == 1

    def test_logs_tail_negative(self):
        """Negative tail should error."""
        testargs = ["prog", "logs", "agent-123", "--tail", "-5"]
        with patch.object(sys, "argv", testargs):
            with patch("builtins.print") as mock_print:
                with pytest.raises(SystemExit) as exc_info:
                    cli()
                assert exc_info.value.code == 1

    def test_logs_exact_max(self):
        """Tail at exact max (10000) should pass."""
        testargs = ["prog", "logs", "agent-123", "--tail", "10000"]
        with patch.object(sys, "argv", testargs):
            with patch("builtins.print") as mock_print:
                try:
                    cli()
                except SystemExit:
                    pass
                calls = [str(c) for c in mock_print.call_args_list]
                assert any("10000 lines" in c for c in calls), (
                    f"Expected '10000 lines' in output, got: {calls}"
                )
