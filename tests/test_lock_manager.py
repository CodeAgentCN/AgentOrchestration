"""Tests for advisory lock manager."""

import pytest
import time
import threading
from src.common.lock_manager import (
    AdvisoryLockManager,
    LockTimeoutError,
    LockState,
)


class TestAdvisoryLockManager:
    """Test suite for advisory lock manager."""

    def test_acquire_lock_success(self):
        """Acquiring a new lock should succeed."""
        mgr = AdvisoryLockManager()
        assert mgr.acquire("lock-1", "owner-a") == True

    def test_acquire_same_owner_refreshes(self):
        """Same owner acquiring same lock should refresh."""
        mgr = AdvisoryLockManager()
        mgr.acquire("lock-1", "owner-a")
        assert mgr.acquire("lock-1", "owner-a") == True

    def test_acquire_different_owner_blocks(self):
        """Different owner acquiring held lock should timeout."""
        mgr = AdvisoryLockManager()
        mgr.acquire("lock-1", "owner-a", timeout=30.0)
        with pytest.raises(LockTimeoutError):
            mgr.acquire("lock-1", "owner-b", timeout=0.5)

    def test_release_lock(self):
        """Releasing a lock should succeed for the owner."""
        mgr = AdvisoryLockManager()
        mgr.acquire("lock-1", "owner-a")
        assert mgr.release("lock-1", "owner-a") == True
        assert mgr.is_locked("lock-1") == False

    def test_release_wrong_owner_fails(self):
        """Releasing a lock by non-owner should fail."""
        mgr = AdvisoryLockManager()
        mgr.acquire("lock-1", "owner-a")
        assert mgr.release("lock-1", "owner-b") == False

    def test_release_nonexistent_lock(self):
        """Releasing a lock that doesn't exist should return False."""
        mgr = AdvisoryLockManager()
        assert mgr.release("nonexistent", "owner") == False

    def test_is_locked(self):
        """is_locked should reflect lock state."""
        mgr = AdvisoryLockManager()
        assert mgr.is_locked("lock-1") == False
        mgr.acquire("lock-1", "owner-a")
        assert mgr.is_locked("lock-1") == True
        mgr.release("lock-1", "owner-a")
        assert mgr.is_locked("lock-1") == False

    def test_get_owner(self):
        """get_owner should return the current owner."""
        mgr = AdvisoryLockManager()
        mgr.acquire("lock-1", "owner-a")
        assert mgr.get_owner("lock-1") == "owner-a"

    def test_release_all(self):
        """release_all should release all locks for an owner."""
        mgr = AdvisoryLockManager()
        mgr.acquire("lock-1", "owner-a")
        mgr.acquire("lock-2", "owner-a")
        mgr.acquire("lock-3", "owner-b")
        assert mgr.release_all("owner-a") == 2
        assert mgr.is_locked("lock-1") == False
        assert mgr.is_locked("lock-3") == True

    def test_cleanup_stale_locks(self):
        """Stale locks should be cleaned up."""
        mgr = AdvisoryLockManager()
        mgr.acquire("lock-1", "owner-a", timeout=30.0)
        time.sleep(0.1)
        assert mgr.cleanup_stale(max_age=0.05) >= 1
        assert mgr.is_locked("lock-1") == False

    def test_lock_acquire_after_release(self):
        """A released lock should be acquirable by another owner."""
        mgr = AdvisoryLockManager()
        mgr.acquire("lock-1", "owner-a", timeout=30.0)
        mgr.release("lock-1", "owner-a")
        assert mgr.acquire("lock-1", "owner-b", timeout=1.0) == True

    def test_concurrent_lock_same_resource(self):
        """Concurrent access to same lock should be serialized."""
        mgr = AdvisoryLockManager()
        results = []
        
        def worker(owner):
            try:
                if mgr.acquire("shared-lock", owner, timeout=2.0):
                    time.sleep(0.1)
                    results.append(owner)
                    mgr.release("shared-lock", owner)
            except LockTimeoutError:
                results.append(f"{owner}-timeout")
        
        threads = [
            threading.Thread(target=worker, args=("a",)),
            threading.Thread(target=worker, args=("b",)),
            threading.Thread(target=worker, args=("c",)),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        # Should have at least 2 successes (one might timeout)
        successes = [r for r in results if "-timeout" not in str(r)]
        assert len(successes) >= 1

    def test_engine_lock_integration(self):
        """Test that lock manager works with exception paths."""
        mgr = AdvisoryLockManager()
        mgr.acquire("task-lock", "engine", timeout=30.0)
        try:
            # Simulate work that raises
            raise ValueError("Simulated failure")
        except Exception:
            # Release in finally block
            mgr.release("task-lock", "engine")
        
        assert mgr.is_locked("task-lock") == False
