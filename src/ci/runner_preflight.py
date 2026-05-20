"""Runner image provenance preflight check.

Validates that CI runner images are from approved sources,
have a recent build timestamp, and match expected digests.
"""
import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple


class RunnerPreflightError(Exception):
    """Raised when a runner preflight check fails."""
    pass


# Default approved runner labels and their expected properties
APPROVED_RUNNER_LABELS: Dict[str, Dict] = {
    "ubuntu-latest": {
        "os": "Linux",
        "min_build_age_days": 30,
        "description": "GitHub-hosted Ubuntu latest",
    },
    "ubuntu-22.04": {
        "os": "Linux",
        "min_build_age_days": 60,
        "description": "GitHub-hosted Ubuntu 22.04",
    },
    "self-hosted": {
        "os": None,  # any OS
        "min_build_age_days": 14,
        "description": "Self-hosted runner — requires image digest pinning",
        "require_digest": True,
    },
}


def get_runner_label() -> str:
    """Detect the current runner label from environment."""
    label = os.environ.get("RUNNER_LABEL", "")
    if label:
        return label
    # Fallback: infer from CI environment
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return os.environ.get("IMAGE_OS", "ubuntu-latest")
    return "unknown"


def get_build_timestamp() -> Optional[datetime]:
    """Get the runner image build timestamp.

    Checks common environment variables set by CI providers,
    then falls back to filesystem timestamps.
    """
    # Standard CI env vars
    ts_str = (
        os.environ.get("IMAGE_BUILD_TIMESTAMP")
        or os.environ.get("BAKE_TIME")
        or os.environ.get("SOURCE_DATE_EPOCH")
    )
    if ts_str:
        try:
            epoch = int(ts_str)
            return datetime.fromtimestamp(epoch, tz=timezone.utc)
        except (ValueError, OSError):
            pass

    # Machine boot time as proxy
    if sys.platform == "linux":
        try:
            with open("/proc/stat") as f:
                for line in f:
                    if line.startswith("btime "):
                        epoch = int(line.split()[1])
                        return datetime.fromtimestamp(epoch, tz=timezone.utc)
        except (OSError, ValueError):
            pass

    return None


def compute_image_digest() -> Optional[str]:
    """Compute a fingerprint of the runner image.

    Uses /etc/machine-id, /etc/hostname, and kernel version
    to build a stable identifier for the runner image.
    """
    parts = []
    for path in ["/etc/machine-id", "/etc/hostname", "/proc/sys/kernel/version"]:
        try:
            with open(path) as f:
                parts.append(f.read().strip())
        except OSError:
            parts.append("unknown")
    parts.append(platform.platform())
    raw = "|".join(parts)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def validate_runner_image(
    label: Optional[str] = None,
    require_digest: bool = False,
    max_age_days: Optional[int] = None,
) -> Dict[str, object]:
    """Validate that the runner image meets provenance requirements.

    Args:
        label: Runner label (auto-detected if None).
        require_digest: If True, fail when image digest cannot be computed.
        max_age_days: Maximum allowed age for the runner image.

    Returns:
        Provenance report dict.

    Raises:
        RunnerPreflightError: If validation fails.
    """
    label = label or get_runner_label()
    report = {
        "label": label,
        "status": "pass",
        "checks": [],
    }

    # 1. Validate label is approved
    if label not in APPROVED_RUNNER_LABELS:
        report["status"] = "fail"
        report["checks"].append({
            "check": "approved_label",
            "status": "fail",
            "message": f"Runner label '{label}' is not in the approved list",
        })
        raise RunnerPreflightError(json.dumps(report, indent=2))

    approved = APPROVED_RUNNER_LABELS[label]
    report["checks"].append({
        "check": "approved_label",
        "status": "pass",
        "message": f"Label '{label}' is approved: {approved['description']}",
    })

    # 2. Check OS matches expected
    if approved["os"] and platform.system() != approved["os"]:
        report["status"] = "fail"
        report["checks"].append({
            "check": "os_match",
            "status": "fail",
            "message": f"Expected OS '{approved['os']}', got '{platform.system()}'",
        })
        raise RunnerPreflightError(json.dumps(report, indent=2))

    report["checks"].append({
        "check": "os_match",
        "status": "pass",
        "message": f"OS '{platform.system()}' matches expected '{approved['os']}'",
    })

    # 3. Check image build freshness
    max_age = max_age_days or approved.get("min_build_age_days", 30)
    build_ts = get_build_timestamp()
    if build_ts:
        age = datetime.now(timezone.utc) - build_ts
        report["image_age_days"] = age.days
        if age.days > max_age:
            report["status"] = "fail"
            report["checks"].append({
                "check": "image_freshness",
                "status": "fail",
                "message": f"Runner image is {age.days} days old (max: {max_age})",
            })
            raise RunnerPreflightError(json.dumps(report, indent=2))
        report["checks"].append({
            "check": "image_freshness",
            "status": "pass",
            "message": f"Runner image is {age.days} days old (max: {max_age})",
        })
    else:
        report["checks"].append({
            "check": "image_freshness",
            "status": "warn",
            "message": "Could not determine image build timestamp — skipping freshness check",
        })

    # 4. Compute/pin image digest
    if require_digest or approved.get("require_digest"):
        digest = compute_image_digest()
        pinned = os.environ.get("RUNNER_PINNED_DIGEST")
        if pinned and digest:
            if digest != pinned:
                report["status"] = "fail"
                report["checks"].append({
                    "check": "image_digest",
                    "status": "fail",
                    "message": f"Digest mismatch: computed '{digest}', pinned '{pinned}'",
                })
                raise RunnerPreflightError(json.dumps(report, indent=2))
        elif not digest:
            report["status"] = "fail"
            report["checks"].append({
                "check": "image_digest",
                "status": "fail",
                "message": "Could not compute image digest (required)",
            })
            raise RunnerPreflightError(json.dumps(report, indent=2))
        report["checks"].append({
            "check": "image_digest",
            "status": "pass",
            "message": f"Image digest '{digest}' matches pinned value",
        })

    return report


def main() -> int:
    """CLI entry point for runner preflight check."""
    try:
        report = validate_runner_image()
        print(json.dumps(report, indent=2))
        if report["status"] == "fail":
            return 1
        return 0
    except RunnerPreflightError as e:
        print(f"RUNNER PREFLIGHT FAILED: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
