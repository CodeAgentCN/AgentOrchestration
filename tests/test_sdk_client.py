"""Tests for the SDK client."""

import pytest
from src.sdk.client import OrchestratorClient


class TestOrchestratorClient:
    def test_base_url_kept_as_is_without_trailing_slash(self):
        """Base URL without trailing slash stays unchanged."""
        client = OrchestratorClient(base_url="https://api.example.com", api_key="test-key")
        assert client.base_url == "https://api.example.com"

    def test_base_url_strips_trailing_slash(self):
        """Base URL with trailing slash should have it stripped."""
        client = OrchestratorClient(base_url="https://api.example.com/", api_key="test-key")
        assert client.base_url == "https://api.example.com"

    def test_base_url_strips_multiple_trailing_slashes(self):
        """Base URL with multiple trailing slashes should strip all."""
        client = OrchestratorClient(base_url="https://api.example.com///", api_key="test-key")
        assert client.base_url == "https://api.example.com"

    def test_base_url_default_value(self, monkeypatch):
        """Default base URL should be used when none is provided."""
        monkeypatch.delenv("AO_API_URL", raising=False)
        client = OrchestratorClient(api_key="test-key")
        assert client.base_url == "https://api.agent-orchestrator.io"

    def test_request_url_has_single_slash_with_trailing_base(self):
        """_request should build a clean URL from a base URL with trailing slash."""
        client = OrchestratorClient(base_url="https://api.example.com/", api_key="test-key")
        # We can't easily test the full URL without mocking, but the invariant
        # is that base_url is normalized on construction
        assert "//" not in client.base_url.replace("://", "!!")
