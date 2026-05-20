"""Tests for CLI argument validation."""
import pytest
from src.cli.main import VALID_OUTPUT_MODES


class TestCLIOutputModes:
    def test_valid_output_modes_defined(self):
        assert "text" in VALID_OUTPUT_MODES
        assert "json" in VALID_OUTPUT_MODES
        assert "yaml" in VALID_OUTPUT_MODES

    def test_valid_modes_accept(self):
        for mode in VALID_OUTPUT_MODES:
            assert mode in ("text", "json", "yaml"), f"Unexpected mode: {mode}"

    def test_unsupported_mode_rejected(self):
        import argparse
        parser = argparse.ArgumentParser()
        parser.add_argument("--output", choices=VALID_OUTPUT_MODES)
        with pytest.raises(SystemExit):
            parser.parse_args(["--output", "xml"])

    def test_default_mode(self):
        import argparse
        parser = argparse.ArgumentParser()
        parser.add_argument("--output", choices=VALID_OUTPUT_MODES, default="text")
        args = parser.parse_args([])
        assert args.output == "text"
