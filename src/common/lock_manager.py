"""Advisory lock manager for database operations."""

import time
import logging
import threading
from typing import Dict, Optional, Set
from enum import Enum

logger = logging.getLogger(__name__)


class LockState(Enum):
    """Possible states for an advisory lock."""
    ACQUIRED = "acquired"
    RELEASED = "released"
    TIMEOUT = "timeout"
    FAILED = "failed"


class LockTimeoutError(Exception):
    """Raised when a lock acquisition times out."""
    pass


class AdvisoryLockManager:
    """Manages advisory locks for database operations with automatic release."""

    def __init__(self):
        self._locks: Dict[str, Dict] = {}
        self._lock = threading.Lock()
    
    def acquire(self, lock_id: str, owner: str, timeout: float = 30.0) -> bool:
        """Acquire an advisory lock.
        
        Args:
            lock_id: Unique lock identifier.
            owner: The owner requesting the lock.
            timeout: Maximum time to wait for lock (seconds).
            
        Returns:
            True if lock acquired, False if already held by another owner.
            
        Raises:
            LockTimeoutError: If lock cannot be acquired within timeout.
        """
        deadline = time.time() + timeout
        while time.time() < deadline:
            with self._lock:
                if lock_id not in self._locks:
                    self._locks[lock_id] = {
                        "owner": owner,
                        "acquired_at": time.time(),
                        "state": LockState.ACQUIRED,
                    }
                    logger.info(f"Lock {lock_id} acquired by {owner}")
                    return True
                
                existing = self._locks[lock_id]
                if existing["owner"] == owner:
                    # Same owner - refresh
                    existing["acquired_at"] = time.time()
                    return True
                
                # Check for stale locks
                if time.time() - existing["acquired_at"] > timeout * 2:
                    logger.warning(f"Lock {lock_id} was stale, reassigning to {owner}")
                    existing["owner"] = owner
                    existing["acquired_at"] = time.time()
                    return True
            
            time.sleep(0.1)
        
        raise LockTimeoutError(f"Could not acquire lock {lock_id} within {timeout}s")

    def release(self, lock_id: str, owner: str) -> bool:
        """Release an advisory lock.
        
        Args:
            lock_id: The lock to release.
            owner: The current owner requesting release.
            
        Returns:
            True if released, False if lock not held by owner.
        """
        with self._lock:
            if lock_id not in self._locks:
                return False
            if self._locks[lock_id]["owner"] != owner:
                logger.warning(f"Lock {lock_id} cannot be released by {owner} (held by {self._locks[lock_id]['owner']})")
                return False
            
            self._locks[lock_id]["state"] = LockState.RELEASED
            del self._locks[lock_id]
            logger.info(f"Lock {lock_id} released by {owner}")
            return True

    def is_locked(self, lock_id: str) -> bool:
        """Check if a lock is currently held."""
        with self._lock:
            return lock_id in self._locks

    def get_owner(self, lock_id: str) -> Optional[str]:
        """Get the current owner of a lock."""
        with self._lock:
            if lock_id in self._locks:
                return self._locks[lock_id]["owner"]
            return None

    def release_all(self, owner: str) -> int:
        """Release all locks held by an owner.
        
        Args:
            owner: The owner whose locks to release.
            
        Returns:
            Number of locks released.
        """
        released = 0
        with self._lock:
            to_remove = [
                lock_id for lock_id, info in self._locks.items()
                if info["owner"] == owner
            ]
            for lock_id in to_remove:
                self._locks[lock_id]["state"] = LockState.RELEASED
                del self._locks[lock_id]
                released += 1
        
        if released:
            logger.info(f"Released {released} locks for {owner}")
        return released

    def cleanup_stale(self, max_age: float = 60.0) -> int:
        """Release locks held longer than max_age.
        
        Args:
            max_age: Maximum lock age in seconds.
            
        Returns:
            Number of stale locks released.
        """
        now = time.time()
        released = 0
        with self._lock:
            to_remove = [
                lock_id for lock_id, info in self._locks.items()
                if now - info["acquired_at"] > max_age
            ]
            for lock_id in to_remove:
                self._locks[lock_id]["state"] = LockState.TIMEOUT
                logger.warning(f"Lock {lock_id} released (stale, age > {max_age}s)")
                del self._locks[lock_id]
                released += 1
        return released
