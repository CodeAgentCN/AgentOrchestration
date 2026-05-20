"""Tests for runner image provenance preflight checks."""
import json
import os
import pytest
from src.ci.runner_preflight import (
    APPROVED_RUNNER_LABELS,
    RunnerPreflightError,
    get_runner_label,
    validate_runner_image,
)


class TestRunnerPreflight:
    def test_get_runner_label_from_env(self, monkeypatch):
        monkeypatch.setenv("RUNNER_LABEL", "ubuntu-latest")
        assert get_runner_label() == "ubuntu-latest"

    def test_get_runner_label_fallback(self, monkeypatch):
        monkeypatch.delenv("RUNNER_LABEL", raising=False)
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
        label = get_runner_label()
        assert label is not None

    def test_validate_approved_label(self):
        report = validate_runner_image(label="ubuntu-latest")
        assert report["status"] == "pass"
        assert any(c["check"] == "approved_label" for c in report["checks"])

    def test_unapproved_label_raises(self):
        with pytest.raises(RunnerPreflightError):
            validate_runner_image(label="windows-1234")

    def test_validate_os_match(self, monkeypatch):
        import platform
        monkeypatch.setattr(platform, "system", lambda: "Linux")
        report = validate_runner_image(label="ubuntu-latest")
        assert report["status"] == "pass"
        assert any(c["check"] == "os_match" for c in report["checks"])

    def test_validate_os_mismatch_raises(self, monkeypatch):
        import platform
        monkeypatch.setattr(platform, "system", lambda: "Windows")
        with pytest.raises(RunnerPreflightError):
            validate_runner_image(label="ubuntu-latest")

    def test_validate_image_freshness_pass(self, monkeypatch):
        monkeypatch.setenv("SOURCE_DATE_EPOCH", str(
            __import__("time").time() - 86400  # 1 day ago
        ))
        report = validate_runner_image(label="ubuntu-latest", max_age_days=30)
        assert report["status"] == "pass"

    def test_validate_image_freshness_fail(self, monkeypatch):
        monkeypatch.setenv("SOURCE_DATE_EPOCH", "1000000000")  # 2001
        with pytest.raises(RunnerPreflightError) as exc:
            validate_runner_image(label="ubuntu-latest", max_age_days=1)
        assert "age" in str(exc.value).lower() or "freshness" in str(exc.value).lower()

    def test_self_hosted_requires_digest(self):
        with pytest.raises(RunnerPreflightError):
            validate_runner_image(label="self-hosted")

    def test_validate_multiple_checks(self):
        report = validate_runner_image(label="ubuntu-22.04")
        assert report["status"] == "pass"
        assert len(report["checks"]) >= 2
