from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path
from urllib.request import urlopen

from .models import ArchiveSpec, Manifest, SourceSpec
from .paths import DataPaths, ensure_directories
from .processing import build_source


class AcquisitionError(RuntimeError):
    """Raised when source acquisition or staging fails."""


def prepare_workspace(paths: DataPaths) -> None:
    ensure_directories(paths)


def download_source(paths: DataPaths, manifest: Manifest, source_code: str) -> list[Path]:
    source = manifest.get_source(source_code)
    prepare_workspace(paths)
    downloads_dir = paths.downloads_dir(source.code)
    downloads_dir.mkdir(parents=True, exist_ok=True)

    downloaded: list[Path] = []
    for archive in source.archives:
        if archive.mode == "manual":
            continue
        downloaded.append(_download_archive(downloads_dir, archive))
    return downloaded


def stage_source(paths: DataPaths, manifest: Manifest, source_code: str) -> list[Path]:
    source = manifest.get_source(source_code)
    prepare_workspace(paths)

    staged_paths: list[Path] = []
    for archive in source.archives:
        archive_path = paths.downloads_dir(source.code) / archive.filename
        if not archive_path.exists():
            if archive.mode == "manual":
                message = archive.instructions or (
                    f"Place {archive.filename} in {paths.downloads_dir(source.code)}."
                )
                raise AcquisitionError(message)
            raise AcquisitionError(
                f"Missing archive {archive.filename} for source '{source.code}'. Run download first."
            )

        staged_paths.append(
            _extract_archive(
                archive_path, paths.staged_archive_dir(source.code, archive.key), archive
            )
        )
    return staged_paths


def build_plan(paths: DataPaths, manifest: Manifest, source_code: str) -> dict[str, object]:
    source = manifest.get_source(source_code)
    levels: list[dict[str, object]] = []
    for level in source.levels:
        archive = source.get_archive(level.archive_key)
        levels.append(
            {
                "level": level.name,
                "archive": archive.filename,
                "staged_dir": str(paths.staged_archive_dir(source.code, archive.key)),
                "processed_dir": str(paths.processed_level_dir(source.code, level.name)),
                "source_fields": {
                    "id": level.source_id_field,
                    "name": level.source_name_field,
                    "parent_id": level.source_parent_id_field,
                },
                "kv_parent_strategy": level.kv_parent_strategy,
                "kv_parent_constant": level.kv_parent_constant,
                "target_contract": {
                    "output_crs": manifest.contract.output_crs,
                    "required_properties": list(manifest.contract.required_properties),
                    "payload_target_kb": manifest.contract.payload_target_kb,
                },
            }
        )

    return {
        "source": source.code,
        "provider": source.provider,
        "version": source.version,
        "manual_review_required": source.manual_review_required,
        "levels": levels,
    }


def run_all_steps(paths: DataPaths, manifest: Manifest, source_code: str) -> dict[str, object]:
    prepare_workspace(paths)
    downloaded = download_source(paths, manifest, source_code)
    staged = stage_source(paths, manifest, source_code)
    processed = build_source(paths, manifest, source_code)
    plan = build_plan(paths, manifest, source_code)

    return {
        "source": source_code,
        "downloaded": [str(path) for path in downloaded],
        "staged": [str(path) for path in staged],
        "processed": [str(path) for path in processed],
        "plan": plan,
    }


def source_summary(source: SourceSpec) -> dict[str, object]:
    return {
        "code": source.code,
        "provider": source.provider,
        "version": source.version,
        "levels": [level.name for level in source.levels],
        "archives": [archive.filename for archive in source.archives],
        "manual_review_required": source.manual_review_required,
    }


def _download_archive(downloads_dir: Path, archive: ArchiveSpec) -> Path:
    if not archive.url:
        raise AcquisitionError(f"Archive '{archive.key}' is missing a download URL.")

    destination = downloads_dir / archive.filename
    if destination.exists():
        try:
            _validate_archive_file(destination, archive)
            return destination
        except (AcquisitionError, zipfile.BadZipFile):
            destination.unlink()

    with urlopen(archive.url) as response, destination.open("wb") as target:
        while chunk := response.read(65536):
            target.write(chunk)
    _validate_archive_file(destination, archive)
    return destination


def _extract_archive(archive_path: Path, destination: Path, archive: ArchiveSpec) -> Path:
    _validate_archive_file(archive_path, archive)
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive_path) as bundle:
        bundle.extractall(destination)

    return destination


def sha256_for_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validate_checksum(path: Path, archive: ArchiveSpec) -> None:
    if not archive.sha256:
        return

    observed = sha256_for_file(path)
    if observed != archive.sha256:
        raise AcquisitionError(
            f"Checksum mismatch for '{archive.filename}': expected {archive.sha256}, got {observed}."
        )


def _validate_archive_file(path: Path, archive: ArchiveSpec) -> None:
    _validate_checksum(path, archive)
    _validate_archive_members(path, archive)


def _validate_archive_members(path: Path, archive: ArchiveSpec) -> None:
    if not archive.required_members:
        return

    with zipfile.ZipFile(path) as bundle:
        members = set(bundle.namelist())

    missing_members = [member for member in archive.required_members if member not in members]
    if missing_members:
        missing = ", ".join(sorted(missing_members))
        raise AcquisitionError(
            f"Archive '{archive.filename}' is missing required members: {missing}"
        )
