"""Curated model-catalog lookups for the resolved model runtime."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from kontext.common.contracts import ResolvedModelConfig
    from kontext.schema import CuratedModel


def catalog_model_definition(
    resolved_config: ResolvedModelConfig,
) -> CuratedModel | None:
    """Look up curated metadata for the resolved model, when the catalog knows it."""
    from .service import LanguageModelService

    if not resolved_config.canonical_model_id:
        return None
    service = LanguageModelService()
    definition = service.get_model_definition(
        resolved_config.canonical_model_id, resolved_config.connection_kind
    )
    if definition is None:
        definition = service.get_model_definition(resolved_config.canonical_model_id)
    return definition


def resolve_context_window(resolved_config: ResolvedModelConfig) -> int | None:
    """Return the effective context window for the resolved model, when known.

    An explicit connection override wins; otherwise the curated catalog value
    supplies the default.
    """
    if resolved_config.context_window and resolved_config.context_window > 0:
        return resolved_config.context_window
    definition = catalog_model_definition(resolved_config)
    return definition.context_window if definition else None


__all__ = ["catalog_model_definition", "resolve_context_window"]
