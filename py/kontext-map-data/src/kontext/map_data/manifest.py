from __future__ import annotations

import tomllib
from pathlib import Path

from .models import ArchiveSpec, LevelSpec, Manifest, SourceSpec, SpatialContract


class ManifestError(ValueError):
    """Raised when the data-preparation manifest is invalid."""


def load_manifest(path: Path) -> Manifest:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))

    contract_raw = raw.get("contract")
    if not isinstance(contract_raw, dict):
        raise ManifestError("Manifest is missing a [contract] table.")

    contract = SpatialContract(
        schema_version=_as_int(contract_raw, "schema_version"),
        output_crs=_as_str(contract_raw, "output_crs"),
        required_properties=tuple(_as_str_list(contract_raw, "required_properties")),
        payload_target_kb=_as_int(contract_raw, "payload_target_kb"),
    )

    if tuple(contract.required_properties) != ("kv_id", "kv_name", "kv_parent_id"):
        raise ManifestError("Contract required_properties must be kv_id, kv_name, kv_parent_id.")

    sources_raw = raw.get("sources")
    if not isinstance(sources_raw, list) or not sources_raw:
        raise ManifestError("Manifest must define at least one [[sources]] entry.")

    sources = tuple(_parse_source(source_raw) for source_raw in sources_raw)
    _validate_unique_source_codes(sources)
    return Manifest(contract=contract, sources=sources)


def _parse_source(raw: dict[str, object]) -> SourceSpec:
    archives_raw = raw.get("archives")
    levels_raw = raw.get("levels")
    if not isinstance(archives_raw, list) or not archives_raw:
        raise ManifestError("Each source must define at least one [[sources.archives]] entry.")
    if not isinstance(levels_raw, list) or not levels_raw:
        raise ManifestError("Each source must define at least one [[sources.levels]] entry.")

    archives = tuple(_parse_archive(entry) for entry in archives_raw)
    levels = tuple(_parse_level(entry) for entry in levels_raw)

    archive_keys = {archive.key for archive in archives}
    if len(archive_keys) != len(archives):
        raise ManifestError(f"Source '{_as_str(raw, 'code')}' defines duplicate archive keys.")

    for level in levels:
        if level.archive_key not in archive_keys:
            raise ManifestError(
                f"Level '{level.name}' references unknown archive '{level.archive_key}'."
            )
        if level.kv_parent_strategy == "field" and not level.source_parent_id_field:
            raise ManifestError(
                f"Level '{level.name}' requires source_parent_id_field when kv_parent_strategy='field'."
            )
        if level.kv_parent_strategy == "constant" and not level.kv_parent_constant:
            raise ManifestError(
                f"Level '{level.name}' requires kv_parent_constant when kv_parent_strategy='constant'."
            )

    return SourceSpec(
        code=_as_str(raw, "code"),
        provider=_as_str(raw, "provider"),
        version=_as_str(raw, "version"),
        description=_as_str(raw, "description"),
        archives=archives,
        levels=levels,
        manual_review_required=bool(raw.get("manual_review_required", False)),
    )


def _parse_archive(raw: dict[str, object]) -> ArchiveSpec:
    mode = _as_str(raw, "mode")
    if mode not in {"download", "manual"}:
        raise ManifestError(f"Archive mode must be 'download' or 'manual', got '{mode}'.")

    url = raw.get("url")
    if mode == "download" and not isinstance(url, str):
        raise ManifestError(
            f"Archive '{_as_str(raw, 'key')}' must define url when mode='download'."
        )

    required_members = tuple(_as_optional_str_list(raw, "required_members"))
    instructions_value = raw.get("instructions")
    sha256_value = raw.get("sha256")
    return ArchiveSpec(
        key=_as_str(raw, "key"),
        mode=mode,
        filename=_as_str(raw, "filename"),
        url=url if isinstance(url, str) else None,
        sha256=sha256_value if isinstance(sha256_value, str) else None,
        instructions=instructions_value if isinstance(instructions_value, str) else None,
        required_members=required_members,
    )


def _parse_level(raw: dict[str, object]) -> LevelSpec:
    strategy = _as_str(raw, "kv_parent_strategy")
    if strategy not in {"none", "field", "constant"}:
        raise ManifestError(
            f"Level '{_as_str(raw, 'name')}' has invalid kv_parent_strategy '{strategy}'."
        )

    source_parent_id_field = raw.get("source_parent_id_field")
    kv_parent_constant = raw.get("kv_parent_constant")
    return LevelSpec(
        name=_as_str(raw, "name"),
        archive_key=_as_str(raw, "archive_key"),
        source_id_field=_as_str(raw, "source_id_field"),
        source_name_field=_as_str(raw, "source_name_field"),
        kv_parent_strategy=strategy,
        source_parent_id_field=source_parent_id_field
        if isinstance(source_parent_id_field, str)
        else None,
        kv_parent_constant=kv_parent_constant if isinstance(kv_parent_constant, str) else None,
    )


def _validate_unique_source_codes(sources: tuple[SourceSpec, ...]) -> None:
    codes = {source.code for source in sources}
    if len(codes) != len(sources):
        raise ManifestError("Source codes must be unique.")


def _as_int(data: dict[str, object], key: str) -> int:
    value = data.get(key)
    if not isinstance(value, int):
        raise ManifestError(f"Expected integer value for '{key}'.")
    return value


def _as_str(data: dict[str, object], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ManifestError(f"Expected non-empty string value for '{key}'.")
    return value


def _as_str_list(data: dict[str, object], key: str) -> list[str]:
    value = data.get(key)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ManifestError(f"Expected string list for '{key}'.")
    return list(value)


def _as_optional_str_list(data: dict[str, object], key: str) -> list[str]:
    value = data.get(key, [])
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ManifestError(f"Expected string list for '{key}'.")
    return list(value)
