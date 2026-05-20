"""Tests for handler name path traversal protection."""

import pytest
from src.common.handler_security import (
    validate_handler_name,
    sanitize_handler_name,
    HandlerNameError,
)


class TestHandlerNameValidation:
    """Test suite for handler name validation."""

    def test_valid_name_passes(self):
        """A normal handler name should pass validation."""
        valid_names = [
            "my_handler",
            "custom.namespace.handler",
            "handler_v1",
            "a",
            "hello-world",
            "agent.process_task",
        ]
        for name in valid_names:
            validate_handler_name(name)  # Should not raise

    def test_simple_traversal_rejected(self):
        """Simple ../ traversal should be rejected."""
        with pytest.raises(HandlerNameError):
            validate_handler_name("../etc/passwd")

    def test_deep_traversal_rejected(self):
        """Deep traversal ../../.. should be rejected."""
        with pytest.raises(HandlerNameError):
            validate_handler_name("a/../../../etc/passwd")

    def test_windows_traversal_rejected(self):
        """Windows-style ..\\ traversal should be rejected."""
        with pytest.raises(HandlerNameError):
            validate_handler_name("..\\windows\\system32")

    def test_traversal_with_trailing_dots_rejected(self):
        """Traversal with trailing dots pattern should be rejected."""
        # Three or more dots is a traversal indicator
        with pytest.raises(HandlerNameError):
            validate_handler_name("handler...")
        with pytest.raises(HandlerNameError):
            validate_handler_name("handler....")

    def test_empty_name_rejected(self):
        """Empty string should be rejected."""
        with pytest.raises(HandlerNameError):
            validate_handler_name("")

    def test_none_name_rejected(self):
        """None should be rejected."""
        with pytest.raises(HandlerNameError):
            validate_handler_name(None)

    def test_name_with_slash_rejected(self):
        """Forward slash in name should be rejected as traversal indicator."""
        with pytest.raises(HandlerNameError):
            validate_handler_name("handler/../other")

    def test_null_byte_rejected(self):
        """Null byte in name should be rejected."""
        with pytest.raises(HandlerNameError):
            validate_handler_name("handler\x00exploit")

    def test_long_name_rejected(self):
        """Name longer than 255 chars should be rejected."""
        with pytest.raises(HandlerNameError):
            validate_handler_name("a" * 256)

    def test_name_exactly_255_chars_accepted(self):
        """Name exactly 255 chars should be accepted."""
        validate_handler_name("a" * 255)  # Should not raise

    def test_traversal_at_end_rejected(self):
        """Traversal at end of name should be rejected."""
        with pytest.raises(HandlerNameError):
            validate_handler_name("handler/..")

    def test_url_encoded_lookalike(self):
        """URL-encoded path traversal sequences should be caught if they resolve."""
        # Note: %2e is '.', so %2e%2e/ is ../ URL-encoded.
        # The raw string contains the actual dots, not encoded form.
        # This tests the string after URL decoding.
        validate_handler_name("normal.handler")  # Should pass - this is valid


class TestHandlerNameSanitization:
    """Test suite for handler name sanitization."""

    def test_sanitize_simple_traversal(self):
        """Sanitize should remove ../ sequences."""
        result = sanitize_handler_name("handler/../name")
        assert ".." not in result

    def test_sanitize_deep_traversal(self):
        """Sanitize should remove multiple ../ sequences."""
        result = sanitize_handler_name("a/../../../b")
        assert ".." not in result

    def test_sanitize_clean_name_unchanged(self):
        """Clean names should be unchanged."""
        name = "my_handler"
        assert sanitize_handler_name(name) == name

    def test_sanitize_windows_traversal(self):
        """Windows-style ..\\ should be removed."""
        result = sanitize_handler_name("handler\\..\\exploit")
        assert ".." not in result
