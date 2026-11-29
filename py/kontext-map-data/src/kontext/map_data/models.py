from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SpatialContract:
    schema_version: int
    output_crs: str
    required_properties: tuple[str, ...]
    payload_target_kb: int


@dataclass(frozen=True)
class ArchiveSpec:
    key: str
    mode: str
    filename: str
    required_members: tuple[str, ...]
    url: str | None = None
    sha256: str | None = None
    instructions: str | None = None


@dataclass(frozen=True)
class LevelSpec:
    name: str
    archive_key: str
    source_id_field: str
    source_name_field: str
    kv_parent_strategy: str
    source_parent_id_field: str | None = None
    kv_parent_constant: str | None = None


@dataclass(frozen=True)
class SourceSpec:
    code: str
    provider: str
    version: str
    description: str
    archives: tuple[ArchiveSpec, ...]
    levels: tuple[LevelSpec, ...]
    manual_review_required: bool = False

    def get_archive(self, archive_key: str) -> ArchiveSpec:
        for archive in self.archives:
            if archive.key == archive_key:
                return archive
        raise KeyError(f"Unknown archive '{archive_key}' for source '{self.code}'.")


@dataclass(frozen=True)
class Manifest:
    contract: SpatialContract
    sources: tuple[SourceSpec, ...]

    def get_source(self, code: str) -> SourceSpec:
        for source in self.sources:
            if source.code == code:
                return source
        raise KeyError(f"Unknown source '{code}'.")
