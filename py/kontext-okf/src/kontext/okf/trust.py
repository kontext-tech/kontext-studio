"""Freshness, trust tiers, and lifecycle gates derived from OKF v0.3 state.

OKF v0.3 makes ``stale_after``, ``status``, ``generated``, and ``verified``
first-class so a consumer can decide how much to trust a concept (§5.3, §5.4,
§5.5). These helpers apply those signals to the projected
``KnowledgeSearchHit`` metadata (produced by
:func:`kontext.okf.concept_to_index_document`) and to concept objects so
retrieval can skip unusable knowledge before it reaches the agent.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Sequence

    from kontext.schema import OkfConcept

#: Lifecycle status vocabulary (OKF §5.4): draft | stable | deprecated.
CURRENT_STATUSES = frozenset({"stable"})
DRAFT_STATUSES = frozenset({"draft"})
RETIRED_STATUSES = frozenset({"deprecated"})

#: Kontext's legacy status values, normalized once on read and write.
LEGACY_STATUS_ALIASES = {
    "active": "stable",
    "proposed": "draft",
    "pending": "draft",
    "retired": "deprecated",
    "archived": "deprecated",
}

#: Trust tiers: whether a person confirmed the current content.
TRUST_UNVERIFIED = "unverified"
TRUST_HUMAN_REVIEWED = "human-reviewed"


def normalize_status(status: Any) -> Any:
    """Normalize a status value onto the OKF v0.3 vocabulary.

    Canonical values are lowercased; Kontext's legacy aliases map onto their
    OKF equivalent. Unknown values are returned unchanged.
    """
    if status is None:
        return None
    text = str(status).strip().lower()
    if not text:
        return status
    if text in CURRENT_STATUSES or text in DRAFT_STATUSES or text in RETIRED_STATUSES:
        return text
    return LEGACY_STATUS_ALIASES.get(text, status)


def parse_instant(value: Any) -> datetime | None:
    """Parse an OKF timestamp value into an offset-aware UTC datetime.

    Accepts ``datetime``/``date`` objects and ISO 8601 strings. A date-only
    value is the start of that day in UTC (OKF v0.3 §5). Naive datetimes are
    assumed UTC. Returns ``None`` for unparseable values.
    """
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=UTC)
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    if len(text) == 10:
        try:
            parsed_date = date.fromisoformat(text)
        except ValueError:
            return None
        return datetime(parsed_date.year, parsed_date.month, parsed_date.day, tzinfo=UTC)
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def _reference_instant(now: date | datetime | None) -> datetime:
    if now is None:
        return datetime.now(UTC)
    if isinstance(now, datetime):
        return now if now.tzinfo is not None else now.replace(tzinfo=UTC)
    return datetime(now.year, now.month, now.day, tzinfo=UTC)


def status_kind(status: Any) -> str:
    """Classify an OKF status value.

    Returns ``current`` (stable), ``draft``, ``retired`` (deprecated),
    ``unknown`` (any value outside the vocabulary — not ``stable`` per OKF §5.4),
    or ``absent`` (missing/empty, which means the default ``stable``).
    """
    normalized = normalize_status(status)
    if normalized is None:
        return "absent"
    text = str(normalized).strip().lower()
    if not text:
        return "absent"
    if text in CURRENT_STATUSES:
        return "current"
    if text in DRAFT_STATUSES:
        return "draft"
    if text in RETIRED_STATUSES:
        return "retired"
    return "unknown"


def is_concept_stale(metadata: Mapping[str, Any], *, now: date | datetime | None = None) -> bool:
    """Return True when ``stale_after`` is set and reached at ``now``.

    A malformed ``stale_after`` is never fresh (OKF §5.5, §11.2), so it counts
    as stale. Absent/empty means no staleness information.
    """
    raw = metadata.get("stale_after")
    if raw is None or raw == "":
        return False
    stale_at = parse_instant(raw)
    if stale_at is None:
        return True
    return _reference_instant(now) >= stale_at


def is_concept_fresh(
    metadata: Mapping[str, Any],
    *,
    now: date | datetime | None = None,
) -> bool:
    """Return ``True`` when a concept's lifecycle says it is usable.

    A concept is considered unusable when:

    * ``status`` is a draft/pending value, a deprecated value, or any value
      outside the defined lifecycle vocabulary (§5.4), or
    * ``stale_after`` is set and reached at ``now``, or cannot be parsed.

    Concepts without these fields are treated as fresh (the OKF spec makes them
    optional), so hand-authored notes with no attestation still surface.
    """
    if status_kind(metadata.get("status")) not in {"absent", "current"}:
        return False
    return not is_concept_stale(metadata, now=now)


def _current_verification_events(
    events: Any,
    generated_at: datetime | None,
) -> list[tuple[str, datetime]]:
    """Return ``(by, at)`` for each verification event that is current."""
    if not isinstance(events, list):
        return []
    current: list[tuple[str, datetime]] = []
    for event in events:
        if not isinstance(event, Mapping):
            continue
        by = event.get("by")
        verified_at = parse_instant(event.get("at"))
        if not isinstance(by, str) or not by.strip() or verified_at is None:
            continue
        if generated_at is not None and verified_at < generated_at:
            continue
        current.append((by.strip(), verified_at))
    return current


def trust_tier(metadata: Mapping[str, Any]) -> str:
    """Compute the trust tier from current human verification events.

    ``verified_events`` is the projected list of ``{"by", "at"}`` events.
    An event is current when its ``at`` is at or after ``generated.at`` (or
    when ``generated`` is absent). Events without ``by`` and ``at`` are
    ignored. Only a current ``human:`` actor earns ``human-reviewed``; other
    verification events are preserved but do not raise the tier.
    """
    generated_at = parse_instant(metadata.get("generated_at"))
    current = _current_verification_events(metadata.get("verified_events"), generated_at)

    if any(by.lower().startswith("human:") for by, _ in current):
        return TRUST_HUMAN_REVIEWED
    return TRUST_UNVERIFIED


def concept_trust_tier(concept: OkfConcept) -> str:
    """Trust tier for a concept model, using the same rules as :func:`trust_tier`."""
    attestation = concept.attestation
    if attestation is None:
        return TRUST_UNVERIFIED
    metadata: dict[str, Any] = {
        "generated_at": attestation.generated.at if attestation.generated else None,
        "verified_events": [{"by": actor.by, "at": actor.at} for actor in attestation.verified],
    }
    return trust_tier(metadata)


def filter_fresh_hits(
    hits: Sequence[Mapping[str, Any]],
    *,
    now: date | datetime | None = None,
) -> list[Mapping[str, Any]]:
    """Drop hits whose projected metadata marks them stale or deprecated."""
    return [hit for hit in hits if is_concept_fresh(hit, now=now)]
