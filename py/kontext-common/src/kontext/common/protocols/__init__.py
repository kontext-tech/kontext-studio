"""Service and provider contracts shared across Kontext Python packages.

Operation-level interfaces live in one module per domain (``file``,
``catalog``, ``query``, ``project``, ``chat``, ``agent``, ``language_model``, ``jobs``,
``execution``, ``knowledge``, ``profiling``). Capability/provider surfaces that
composition resolves live in :mod:`.providers`.

The facade is lazy so importing one contract does not load every protocol.
"""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING

_EXPORTS: dict[str, str] = {
    # operation-level service contracts
    "AgentRuntimeStorageConfig": "agent",
    "AgentRuntimeStorageProtocol": "agent",
    "MessageRecord": "persistence",
    "ModelClientProtocol": "model_client",
    "SessionPersistenceProtocol": "persistence",
    "CatalogIndexServiceProtocol": "catalog",
    "CatalogManagementServiceProtocol": "catalog",
    "ChatSessionServiceProtocol": "chat",
    "ExecutionRunProvenance": "execution",
    "ExecutionRunContextServiceProtocol": "execution",
    "FileServiceProtocol": "file",
    "JobRunServiceProtocol": "jobs",
    "JobRunLogEntry": "jobs",
    "KnowledgeServiceProtocol": "knowledge",
    "KnowledgeSearchReport": "knowledge",
    "LanguageModelServiceProtocol": "language_model",
    "DataProfilingResult": "profiling",
    "DataProfilingServiceProtocol": "profiling",
    "ProjectServiceProtocol": "project",
    "QuerySessionServiceProtocol": "query",
    # capability/provider surfaces
    "AgentRuntimeProviderProtocol": "providers",
    "AgentRuntimeStorageProviderProtocol": "providers",
    "AIToolkitServiceProviderProtocol": "providers",
    "CatalogManagementServiceProviderProtocol": "providers",
    "DataProfilingCapableProviderProtocol": "providers",
    "JobRuntimeProviderProtocol": "providers",
    "LanguageModelServiceProviderProtocol": "providers",
    "QueryEngineResolverProtocol": "providers",
    "QueryRuntimeProviderProtocol": "providers",
    "RuntimeProviderProtocol": "providers",
    "resolve_agent_runtime_storage_provider": "providers",
}

if TYPE_CHECKING:
    from .agent import AgentRuntimeStorageConfig, AgentRuntimeStorageProtocol
    from .catalog import CatalogIndexServiceProtocol, CatalogManagementServiceProtocol
    from .chat import ChatSessionServiceProtocol
    from .execution import ExecutionRunContextServiceProtocol, ExecutionRunProvenance
    from .file import FileServiceProtocol
    from .jobs import JobRunLogEntry, JobRunServiceProtocol
    from .knowledge import KnowledgeSearchReport, KnowledgeServiceProtocol
    from .language_model import LanguageModelServiceProtocol
    from .model_client import ModelClientProtocol
    from .persistence import MessageRecord, SessionPersistenceProtocol
    from .profiling import DataProfilingResult, DataProfilingServiceProtocol
    from .project import ProjectServiceProtocol
    from .providers import (
        AgentRuntimeProviderProtocol,
        AgentRuntimeStorageProviderProtocol,
        AIToolkitServiceProviderProtocol,
        CatalogManagementServiceProviderProtocol,
        DataProfilingCapableProviderProtocol,
        JobRuntimeProviderProtocol,
        LanguageModelServiceProviderProtocol,
        QueryEngineResolverProtocol,
        QueryRuntimeProviderProtocol,
        RuntimeProviderProtocol,
        resolve_agent_runtime_storage_provider,
    )
    from .query import QuerySessionServiceProtocol


def __getattr__(name: str):
    module_name = _EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module = import_module(f"{__name__}.{module_name}")
    return getattr(module, name)


__all__ = sorted(_EXPORTS)  # pyright: ignore[reportUnsupportedDunderAll]
