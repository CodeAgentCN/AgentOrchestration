"""Path traversal validation for handler registration."""

import re
from typing import Optional


class HandlerNameError(ValueError):
    """Raised when a handler name contains path traversal sequences."""
    pass


# Pattern matches any path traversal attempts
_PATH_TRAVERSAL_PATTERN = re.compile(
    r'(?:^|/)\.\.(?:/|\\|$|\.)'  # Linux/Mac: ../  ../
    r'|' 
    r'(?:^|\\)\.\.(?:\\|/|$|\.)'  # Windows: ..\  ../
    r'|'
    r'\.\.[/\\]'  # Generic ../
    r'|'
    r'(?:^|/)\.\.$'  # Trailing ..
    r'|'
    r'\.{3,}'  # Three or more consecutive dots (traversal indicator)
)


def validate_handler_name(name: str) -> None:
    """Validate that a handler name does not contain path traversal sequences.
    
    Args:
        name: The handler name to validate.
        
    Raises:
        HandlerNameError: If the name contains path traversal sequences.
    """
    if not name or not isinstance(name, str):
        raise HandlerNameError(f"Handler name must be a non-empty string, got {type(name).__name__}")
    
    if len(name) > 255:
        raise HandlerNameError(f"Handler name too long ({len(name)} chars, max 255)")
    
    if _PATH_TRAVERSAL_PATTERN.search(name):
        raise HandlerNameError(
            f"Handler name '{name}' contains path traversal sequences (../ or ..\\)"
        )

    # Also check for null bytes
    if '\x00' in name:
        raise HandlerNameError("Handler name contains null byte")


def sanitize_handler_name(name: str) -> str:
    """Sanitize a handler name by removing path traversal sequences.
    
    Args:
        name: The handler name to sanitize.
        
    Returns:
        Sanitized handler name with path traversal sequences removed.
    """
    return _PATH_TRAVERSAL_PATTERN.sub('', name)
