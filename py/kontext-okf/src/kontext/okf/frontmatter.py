"""OKF markdown + YAML frontmatter serialization.

An OKF concept file is::

    ---
    type: Metric
    title: ...
    description: ...
    tags: [...]
    status: stable
    generated: {by: human:jane, at: 2026-06-30T14:00:00Z}
    verified: [{by: process:ci, at: 2026-07-01T00:00:00Z}]
    stale_after: 2026-12-31T00:00:00Z
    sources: [...]
    ...
    ---
    <markdown body>

Every timestamp-valued key is written as an ISO 8601 datetime with an explicit
UTC offset (OKF §5); date-only values from other producers are accepted on read
and normalized to midnight UTC. This module converts between :class:`OkfConcept`
and that text shape. It leans on Pydantic's own validation (``model_validate``)
for nested fields and uses PyYAML only for the frontmatter block itself, keeping
the body verbatim.

Two internal fields are not OKF frontmatter keys: ``id`` is derived from the
file path (so it is not written), and Kontext's ``metadata`` bag is written as
the extension key ``x-kontext-metadata`` per OKF §4.1. Legacy ``id`` and
``metadata`` keys in older bundles are still read and tolerated.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

import yaml

from .concept import OkfConcept

#: OKF frontmatter is delimited by ``---`` lines.
_FRONTMATTER_DELIMITER = "---"


def _iso_timestamp(value: date | datetime) -> str:
    """Render a date/datetime as an ISO 8601 datetime with an explicit offset.

    OKF v0.2 (Aug 2026 revision) requires every timestamp-valued key
    (``stale_after``, ``sources[].last_modified``, ``generated.at``,
    ``verified[].at``) to be an ISO 8601 datetime carrying a UTC offset. Our
    model types some of these as plain ``date``; promote them to midnight UTC
    so the emitted bundle stays conformant. Naive datetimes are assumed UTC.
    """
    if isinstance(value, datetime):
        moment = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    else:
        moment = datetime(value.year, value.month, value.day, tzinfo=UTC)
    # Prefer the ``Z`` suffix for UTC to match the spec's canonical examples.
    return moment.isoformat().replace("+00:00", "Z")


def _normalize_yaml_value(value: Any) -> Any:
    """Recursively render free-form YAML values with spec-conformant timestamps.

    Free-form fields (``usage_window`` and other producer extensions) may hold
    nested date/datetime objects after YAML parsing. PyYAML would dump those in
    its own non-ISO 8601 shape (``2026-06-01 00:00:00+00:00``); OKF §5 requires
    ISO 8601 datetimes with an explicit offset, so convert them. Lists and
    mappings are normalized in place; other scalars pass through untouched.
    """
    if isinstance(value, datetime | date):
        return _iso_timestamp(value)
    if isinstance(value, dict):
        return {key: _normalize_yaml_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_normalize_yaml_value(item) for item in value]
    return value


#: Extension key carrying Kontext's internal metadata bag (OKF §4.1).
_METADATA_EXTENSION_KEY = "x-kontext-metadata"


def _parse_timestamp_value(value: Any) -> Any:
    """Normalize a parsed-YAML timestamp value into an offset-aware ISO string.

    YAML turns unquoted timestamps into ``date``/``datetime`` objects. OKF v0.3
    accepts both date-only (meaning the start of that day in UTC) and datetimes
    with an offset; a naive datetime is assumed UTC. Date-only values are
    promoted to midnight UTC so the Pydantic datetime fields accept them.
    """
    if isinstance(value, datetime):
        moment = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
        return _iso_timestamp(moment)
    if isinstance(value, date):
        return _iso_timestamp(value)
    return value


def concept_to_frontmatter(concept: OkfConcept) -> str:
    """Serialize an :class:`OkfConcept` to a full OKF markdown file string."""
    frontmatter = _concept_to_frontmatter_dict(concept)
    yaml_block = yaml.safe_dump(
        frontmatter, sort_keys=False, allow_unicode=True, default_flow_style=False
    ).strip()
    body = concept.body.strip()
    if body:
        return f"{_FRONTMATTER_DELIMITER}\n{yaml_block}\n{_FRONTMATTER_DELIMITER}\n{body}\n"
    return f"{_FRONTMATTER_DELIMITER}\n{yaml_block}\n{_FRONTMATTER_DELIMITER}\n"


def concept_from_frontmatter(text: str) -> OkfConcept:
    """Parse an OKF markdown file string into an :class:`OkfConcept`.

    Raises ``ValueError`` if the frontmatter block is missing or malformed.
    """
    frontmatter, body = _split_frontmatter(text)
    data = _parse_yaml(frontmatter)
    return _concept_from_mapping(data, body)


# ---------------------------------------------------------------------------
# Dump (concept -> dict)
# ---------------------------------------------------------------------------


def _concept_to_frontmatter_dict(concept: OkfConcept) -> dict[str, Any]:
    """Build the YAML frontmatter mapping for a concept.

    Core fields are always present; optional fields are omitted entirely when
    unset (so a minimal concept produces minimal frontmatter). Unknown
    frontmatter keys preserved on load (``additional_properties``) are written
    back verbatim, per OKF §4.1 ("consumers MUST preserve unknown keys").
    """
    data: dict[str, Any] = {
        "type": concept.type,
    }
    # ``id`` is intentionally not written: OKF defines a concept's identity as
    # its file path inside the bundle (§2), and the store derives the path from
    # the id. Writing it would duplicate identity and could disagree after a
    # move.
    if concept.title is not None:
        data["title"] = concept.title
    if concept.description is not None:
        data["description"] = concept.description
    if concept.resource is not None:
        data["resource"] = concept.resource
    if concept.tags:
        data["tags"] = list(concept.tags)
    if concept.status is not None:
        data["status"] = concept.status
    if concept.superseded_by is not None:
        data["superseded_by"] = concept.superseded_by

    att = concept.attestation
    if att is not None:
        if att.generated is not None:
            generated: dict[str, Any] = {"by": att.generated.by}
            if att.generated.at is not None:
                generated["at"] = _iso_timestamp(att.generated.at)
            data["generated"] = generated
        if att.verified:
            data["verified"] = [_actor_to_frontmatter(actor) for actor in att.verified]
        if att.stale_after is not None:
            data["stale_after"] = _iso_timestamp(att.stale_after)
        if att.sources:
            # snake_case keys (``last_modified`` / ``usage_count``) per OKF; the
            # generated models alias these to camelCase for the HTTP API only.
            data["sources"] = [_source_to_frontmatter(src) for src in att.sources]
        if att.usage_window is not None:
            data["usage_window"] = _normalize_yaml_value(dict(att.usage_window))
        if att.runtime is not None:
            data["runtime"] = att.runtime
        if att.parameters:
            data["parameters"] = _normalize_yaml_value(list(att.parameters))
        if att.computation is not None:
            data["computation"] = att.computation
        if att.executor is not None:
            data["executor"] = _normalize_yaml_value(dict(att.executor))
        if att.attester is not None:
            data["attester"] = _normalize_yaml_value(dict(att.attester))

    if concept.metadata:
        # Kontext's internal metadata bag travels as a producer extension key
        # (OKF §4.1) rather than a bare ``metadata`` key.
        data[_METADATA_EXTENSION_KEY] = _normalize_yaml_value(dict(concept.metadata))

    # Preserve unknown keys verbatim so a round-trip is lossless.
    for key, value in (concept.additional_properties or {}).items():
        if key not in data:
            data[key] = _normalize_yaml_value(value)
    return data


def _actor_to_frontmatter(actor: Any) -> dict[str, Any]:
    """Serialize an ``OkfProvenanceActor``; omit an unset ``at`` (§5.2)."""
    data: dict[str, Any] = {"by": actor.by}
    if actor.at is not None:
        data["at"] = _iso_timestamp(actor.at)
    return data


def _source_to_frontmatter(source: Any) -> dict[str, Any]:
    """Serialize an ``OkfSource`` with OKF snake_case keys and ISO datetime.

    ``id`` and the credibility signals are optional (OKF §5.1), so they are
    omitted when unset rather than emitted as ``null``.
    """
    data = source.model_dump(exclude_none=True)
    if data.get("last_modified") is not None:
        data["last_modified"] = _iso_timestamp(data["last_modified"])
    if data.get("usage_window") is not None:
        data["usage_window"] = _normalize_yaml_value(data["usage_window"])
    return data


# ---------------------------------------------------------------------------
# Load (dict -> concept)
# ---------------------------------------------------------------------------


def _split_frontmatter(text: str) -> tuple[str, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != _FRONTMATTER_DELIMITER:
        raise ValueError("OKF concept must start with a '---' frontmatter delimiter")
    end_index = None
    for index in range(1, len(lines)):
        if lines[index].strip() == _FRONTMATTER_DELIMITER:
            end_index = index
            break
    if end_index is None:
        raise ValueError("OKF frontmatter is not closed with a '---' delimiter")
    frontmatter = "\n".join(lines[1:end_index])
    body = "\n".join(lines[end_index + 1 :]).strip()
    return frontmatter, body


def _parse_yaml(frontmatter: str) -> dict[str, Any]:
    if not frontmatter.strip():
        return {}
    try:
        data = yaml.safe_load(frontmatter)
    except yaml.YAMLError as exc:
        raise ValueError(f"OKF frontmatter is not valid YAML: {exc}") from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError("OKF frontmatter must be a YAML mapping")
    return data


_ATTESTATION_KEYS = {
    "generated",
    "verified",
    "stale_after",
    "sources",
    "runtime",
    "parameters",
    "computation",
    "executor",
    "attester",
    "usage_window",
}


def _as_entries(value: Any) -> list[dict[str, Any]]:
    """Coerce a list-or-single-mapping family value into a list of mappings.

    OKF v0.3 §11.2: consumers MUST accept one item as a list with one item, and
    null/empty values mean the same as an absent key. Non-mapping entries are
    dropped rather than failing the whole concept.
    """
    if value is None or value == "":
        return []
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list):
        return []
    return [dict(entry) for entry in value if isinstance(entry, dict)]


def _normalize_actor_events(value: Any) -> list[dict[str, Any]]:
    """Leniently normalize ``verified`` events.

    Each event keeps an optional extension-key payload; ``by`` is required
    (§5.2), and events without it are ignored per §11.2. ``at`` stays optional
    so legacy events without a timestamp still round-trip; consumers such as the
    trust-tier computation ignore events that lack it.
    """
    events: list[dict[str, Any]] = []
    for entry in _as_entries(value):
        if not entry.get("by"):
            continue
        if "at" in entry:
            entry["at"] = _parse_timestamp_value(entry["at"])
        events.append(entry)
    return events


def _normalize_sources(value: Any) -> list[dict[str, Any]]:
    """Leniently normalize ``sources`` entries (``resource`` is required)."""
    sources: list[dict[str, Any]] = []
    for entry in _as_entries(value):
        if not entry.get("resource"):
            continue
        if "last_modified" in entry:
            entry["last_modified"] = _parse_timestamp_value(entry["last_modified"])
        if "usage_window" in entry:
            entry["usage_window"] = _normalize_yaml_value(entry["usage_window"])
        sources.append(entry)
    return sources


def _normalize_tags(value: Any) -> list[str] | None:
    """Leniently normalize ``tags``: a scalar string is one tag (§11.2)."""
    if value is None or value == "":
        return None
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [tag for tag in value if isinstance(tag, str) and tag]
    return None


def _concept_from_mapping(data: dict[str, Any], body: str) -> OkfConcept:
    # OKF §4.1: the only required frontmatter field is a non-empty ``type``.
    if not data.get("type"):
        raise ValueError("OKF frontmatter is missing the required 'type' field")

    mapping = dict(data)

    # ``x-kontext-metadata`` is Kontext's producer extension key. Legacy
    # bundles wrote a bare ``metadata`` key; accept both, preferring the
    # extension key when both are present.
    if _METADATA_EXTENSION_KEY in mapping:
        extension_metadata = mapping.pop(_METADATA_EXTENSION_KEY)
        if isinstance(extension_metadata, dict):
            mapping["metadata"] = extension_metadata
    if "metadata" in mapping and not isinstance(mapping["metadata"], dict):
        mapping.pop("metadata")

    # A declared ``id`` is tolerated on read for direct parsing, but the bundle
    # loader overrides it with the file-path id (OKF §2).
    if "timestamp" in mapping:
        mapping["timestamp"] = _parse_timestamp_value(mapping["timestamp"])

    tags = _normalize_tags(mapping.get("tags"))
    if tags is None:
        mapping.pop("tags", None)
    else:
        mapping["tags"] = tags

    attestation_data = {
        k: mapping.pop(k) for k in _ATTESTATION_KEYS if k in mapping and mapping[k] is not None
    }

    if "stale_after" in attestation_data:
        attestation_data["stale_after"] = _parse_timestamp_value(attestation_data["stale_after"])

    if "generated" in attestation_data:
        generated = attestation_data["generated"]
        if isinstance(generated, dict) and generated.get("by"):
            gen = dict(generated)
            if "at" in gen:
                gen["at"] = _parse_timestamp_value(gen["at"])
            attestation_data["generated"] = gen
        else:
            attestation_data.pop("generated")

    if "verified" in attestation_data:
        attestation_data["verified"] = _normalize_actor_events(attestation_data["verified"])
    if "sources" in attestation_data:
        attestation_data["sources"] = _normalize_sources(attestation_data["sources"])
    if "parameters" in attestation_data:
        attestation_data["parameters"] = _as_entries(attestation_data["parameters"])

    # Drop emptied families so they stay absent on re-serialization.
    attestation_data = {
        key: value for key, value in attestation_data.items() if value not in (None, [], {})
    }
    if attestation_data:
        mapping["attestation"] = attestation_data

    # Everything not explicitly modeled is a producer extension. ``OkfConcept``
    # is an open model (``extra="allow"``), so unknown keys left on the mapping
    # survive validation and a round-trip (OKF §4.1).
    mapping["body"] = body

    try:
        return OkfConcept.model_validate(mapping)
    except Exception as exc:
        raise ValueError(f"Failed to parse OKF concept frontmatter: {exc}") from exc
