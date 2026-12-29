"""
Constants package for Kontext Core.

This package provides centralized constants including environment variable names,
default values, and other configuration constants.
"""

from .agent import AgentTaskProfile
from .data_lake import DataLakeConstants
from .env_vars import (
    ALL_ENV_VARS,
    ApiEnvVars,
    AuthEnvVars,
    DatabaseEnvVars,
    JobLeaseEnvVars,
    ModelEnvVars,
    PythonExecutionEnvVars,
    StorageEnvVars,
)
from .job_lease import (
    job_run_lease_seconds,
    job_run_max_lease_reclaims,
)
from .python_execution import (
    DEFAULT_MAX_CONSECUTIVE_KERNEL_FAILURES,
    MAX_PYTHON_CODE_CHARS,
    max_consecutive_kernel_failures,
)
from .query import QueryConstants
from .site_features import LOCAL_DEFAULT_SITE_FEATURES, SiteFeature
from .tool_names import is_delegation_tool_name

__all__ = [
    "ALL_ENV_VARS",
    "DEFAULT_MAX_CONSECUTIVE_KERNEL_FAILURES",
    "LOCAL_DEFAULT_SITE_FEATURES",
    "MAX_PYTHON_CODE_CHARS",
    "AgentTaskProfile",
    "ApiEnvVars",
    "AuthEnvVars",
    "DataLakeConstants",
    "DatabaseEnvVars",
    "JobLeaseEnvVars",
    "ModelEnvVars",
    "PythonExecutionEnvVars",
    "QueryConstants",
    "SiteFeature",
    "StorageEnvVars",
    "is_delegation_tool_name",
    "job_run_lease_seconds",
    "job_run_max_lease_reclaims",
    "max_consecutive_kernel_failures",
]
