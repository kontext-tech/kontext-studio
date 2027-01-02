"""Provider-neutral knowledge index contracts and shared record types."""

from .index import (
    FacetFilters,
    FacetFilterValue,
    FacetValue,
    KnowledgeDocument,
    KnowledgeIndexProtocol,
    KnowledgeSearchHit,
)

__all__ = [
    "FacetFilterValue",
    "FacetFilters",
    "FacetValue",
    "KnowledgeDocument",
    "KnowledgeIndexProtocol",
    "KnowledgeSearchHit",
]
