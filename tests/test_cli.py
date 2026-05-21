"""Tests for the CLI entry point."""

import pytest
import sys
from unittest.mock import patch


class TestCliDeploy:
    def test_deploy_with_existing_manifest(self, tmp_path):
        """Override #131: deploy should proceed when manifest exists."""
        manifest = tmp_path / "manifest.json"
        manifest.write_text('{"agent": "test"}')

        test_args = ["prog", "deploy", str(manifest)]
        with patch.object(sys, "argv", test_args):
            from src.cli.main import cli as real_cli
            # Should not raise SystemExit
            try:
                real_cli()
            except SystemExit:
                pytest.fail("deploy with existing manifest should not exit")

    def test_deploy_with_nonexistent_manifest_exits_with_error(self, tmp_path):
        """Override #131: deploy should exit with error when manifest does not exist."""
        nonexistent = str(tmp_path / "nonexistent.json")
        test_args = ["prog", "deploy", nonexistent]
        with patch.object(sys, "argv", test_args):
            from src.cli.main import cli as real_cli
            with pytest.raises(SystemExit) as exc_info:
                real_cli()
            assert exc_info.value.code == 1

    def test_deploy_with_empty_path_exits_with_error(self):
        """Override #131: deploy with empty string path should fail."""
        test_args = ["prog", "deploy", ""]
        with patch.object(sys, "argv", test_args):
            from src.cli.main import cli as real_cli
            with pytest.raises(SystemExit) as exc_info:
                real_cli()
            assert exc_info.value.code == 1
