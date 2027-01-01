"""Resolve the model runtime (binding + credentials) for an agent run.

Composition owns this step: it resolves the session's live model selection (or
the application default when the session has no selection) into a secret-free
binding and resolves the credentials for the current run. The agent runtime
receives the :class:`ModelRuntime` and never touches the global store.
"""

from __future__ import annotations

from kontext.common.contracts import ModelRuntime, ResolvedModelConfig
from kontext.llm import (
    resolve_default_model_selection,
    resolve_runtime_credentials,
)


def build_model_runtime(binding: ResolvedModelConfig | None = None) -> ModelRuntime:
    """Resolve the run's model identity and credentials.

    Credentials are only looked up for a persisted selection; the app-default
    binding has no connection record, so it runs with environment credentials.
    """
    resolved = binding or resolve_default_model_selection()
    credentials = resolve_runtime_credentials(resolved) if resolved.selection_id else {}
    return ModelRuntime(binding=resolved, credentials=credentials)


__all__ = ["build_model_runtime"]
