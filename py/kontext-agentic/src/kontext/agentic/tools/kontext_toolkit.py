"""Base toolkit for Kontext tools."""

from __future__ import annotations

from .artifact_state import ArtifactStateMixin
from .toolkit_base import ToolkitScope

__all__ = ["KontextToolkit", "ToolkitScope"]


class KontextToolkit(ArtifactStateMixin):
    """Base toolkit with artifact handles, shared state, and service resolution."""
