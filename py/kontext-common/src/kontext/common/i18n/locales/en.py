"""English source catalog for backend messages.

Messages are keyed by their English source text (gettext-style), so existing
raise sites do not need to change to gain translations. Entries containing
``{placeholder}`` segments match messages with that variable portion; the
placeholder names are local to the catalog and do not need to match the
Python variable names at the raise site.
"""

from __future__ import annotations

TITLES: dict[str, str] = {
    "Bad Request": "Bad Request",
    "Unauthorized": "Unauthorized",
    "Forbidden": "Forbidden",
    "Not Found": "Not Found",
    "Method Not Allowed": "Method Not Allowed",
    "Not Acceptable": "Not Acceptable",
    "Request Timeout": "Request Timeout",
    "Conflict": "Conflict",
    "Gone": "Gone",
    "Payload Too Large": "Payload Too Large",
    "Unsupported Media Type": "Unsupported Media Type",
    "Unprocessable Entity": "Unprocessable Entity",
    "Too Many Requests": "Too Many Requests",
    "Internal Server Error": "Internal Server Error",
    "Not Implemented": "Not Implemented",
    "Bad Gateway": "Bad Gateway",
    "Service Unavailable": "Service Unavailable",
    "Gateway Timeout": "Gateway Timeout",
    "Path Access Denied": "Path Access Denied",
}

_SOURCE_MESSAGES: tuple[str, ...] = (
    # Generic
    "An unexpected error occurred.",
    "Not found",
    # Authentication / JWT
    "Authentication required",
    "API authentication is misconfigured. Please contact administrator.",
    "Authentication failed due to an internal error.",
    "Authorization check failed",
    "Invalid authentication context",
    "Invalid or expired token.",
    "Invalid token.",
    "Not authenticated.",
    "Please provide a valid Bearer token in the Authorization header.",
    "Token is empty",
    "Token has expired",
    "Invalid token signature",
    "Invalid token issuer",
    "Invalid token audience",
    "Malformed token",
    "Token validation failed: {exc}",
    "Unsupported token version",
    "Token missing 'sub' (user ID) claim",
    # Context / authorization
    "User context required",
    "Project context required",
    "Project context required but not provided",
    "Project context not loaded",
    "Project or user context not loaded",
    "Project features not configured",
    "Required project features not enabled: {features}",
    "Access denied: Insufficient permissions",
    "Access denied: Resource project mismatch",
    "Invalid project_id: must be a UUID",
    "Invalid {param_name}: '{value}' is not a valid UUID",
    # Paths
    "Path '{path}' is outside the allowed Kontext storage roots.",
    "'{entry}' must be an absolute path.",
    "Path '{candidate}' does not exist.",
    "Path '{candidate}' is not a file or folder.",
    "Granting the filesystem root is not allowed.",
    # Files
    "File {file_id} not found",
    "File {file_id} not found or has no content",
    "File must have a filename",
    "At least one file is required",
    "Range Not Satisfiable: no content at offset {start}",
    "Range Not Satisfiable: {start} >= {size}",
    # Catalog / knowledge / projects
    "Catalog connection not found.",
    "Catalog entity not found.",
    "Model connection not found.",
    "OKF concept '{concept_id}' not found",
    "Upload must be a .tar.gz bundle",
    "Invalid OKF bundle: {exc}",
    "Project not found.",
    "Project {project_id} not found",
    "Project code '{project_code}' already exists.",
    "Project with code '{code}' not found.",
    # Chat / uploads
    "Chat session not found",
    "Chat upload preparation not found",
    "Failed to start chat upload preparation workflow.",
    "The upload preparation is missing its internal catalog connection.",
    "This upload preparation does not have any ready attached files.",
    "We couldn't resolve any attached tables for this chat.",
    "We couldn't resolve the prepared attached files for this chat.",
    "Unable to resolve the internal lakehouse connection.",
    # Python environment
    "Preparing the Python environment failed: {exc}",
    "Installing Python packages failed: {exc}",
    "Python execution failed: {exc}",
    # Jobs / runs / sessions
    "Run {run_id} not found",
    "Session {session_id} not found",
    "Log message cannot be empty",
    "Job run storage is temporarily unavailable: {exc}",
    "Job run {run_id} not found",
    "Job type {job_type} not found",
    "Progress must be between 0 and 100, got {progress}",
)

MESSAGES: dict[str, str] = {message: message for message in _SOURCE_MESSAGES}
