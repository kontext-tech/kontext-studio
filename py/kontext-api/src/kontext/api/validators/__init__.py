"""
Validation utilities and constants for FastAPI routers.

This module provides shared validation patterns, constants, and utilities
for validating request data across the API.
"""

# Models without business logic validation - imported directly from kontext.schema
from kontext.schema import (
    CreateFileRequest,
    FileUploadMetadata,
    UpdateFileRequest,
    UpdateFileSchemaRequest,
)

__all__ = [
    # File validators
    "CreateFileRequest",
    "FileUploadMetadata",
    "UpdateFileRequest",
    "UpdateFileSchemaRequest",
]
