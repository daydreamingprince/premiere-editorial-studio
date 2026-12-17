from __future__ import annotations


class StudioError(Exception):
    """Base error with an actionable, user-safe message."""


class ValidationError(StudioError, ValueError):
    """Input failed an explicit studio contract."""


class CapabilityError(StudioError):
    """A required local tool or media capability is unavailable."""
