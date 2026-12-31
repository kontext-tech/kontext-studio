"""Package generated datasets into chunked, verifiable release artifacts."""

from __future__ import annotations

import gzip
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

ARTIFACT_PREFIX = "synthetic-banking-test"
DATASET_VERSION = "1.0.1"
DATASET_RELEASE_TAG_PREFIX = "banking-test-data-v"
DEFAULT_CHUNK_BYTES = 1_500_000_000


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class _ChunkWriter:
    """File-like sink that splits a byte stream into bounded chunk files."""

    def __init__(self, out_dir: Path, prefix: str, chunk_bytes: int) -> None:
        if chunk_bytes <= 0:
            raise ValueError("chunk_bytes must be positive")
        self._out_dir = out_dir
        self._prefix = prefix
        self._chunk_bytes = chunk_bytes
        self._digest = hashlib.sha256()
        self._size = 0
        self._chunks: list[dict[str, Any]] = []
        self._handle = None
        self._current_digest = None
        self._current_size = 0
        self._index = 0

    @property
    def size(self) -> int:
        return self._size

    @property
    def sha256(self) -> str:
        return self._digest.hexdigest()

    @property
    def chunks(self) -> list[dict[str, Any]]:
        return list(self._chunks)

    def write(self, data: bytes | bytearray | memoryview) -> int:
        view = memoryview(data)
        written = 0
        while written < len(view):
            if self._handle is None:
                self._open_chunk()
            remaining = self._chunk_bytes - self._current_size
            piece = view[written : written + remaining]
            assert self._handle is not None
            assert self._current_digest is not None
            self._handle.write(piece)
            self._current_digest.update(piece)
            self._current_size += len(piece)
            self._size += len(piece)
            self._digest.update(piece)
            written += len(piece)
            if self._current_size >= self._chunk_bytes:
                self._close_chunk()
        return written

    def close(self) -> None:
        if self._handle is not None:
            self._close_chunk()

    def flush(self) -> None:
        if self._handle is not None:
            self._handle.flush()

    def _open_chunk(self) -> None:
        name = f"{self._prefix}.{self._index:03d}.duckdb.gz.part"
        self._chunk_path = self._out_dir / name
        self._handle = self._chunk_path.open("wb")
        self._current_digest = hashlib.sha256()
        self._current_size = 0

    def _close_chunk(self) -> None:
        assert self._handle is not None
        self._handle.close()
        assert self._current_digest is not None
        self._chunks.append(
            {
                "name": self._chunk_path.name,
                "size": self._current_size,
                "sha256": self._current_digest.hexdigest(),
            }
        )
        self._handle = None
        self._current_digest = None
        self._current_size = 0
        self._index += 1


def package_artifact(
    database_path: Path,
    manifest_path: Path,
    out_dir: Path,
    *,
    chunk_bytes: int = DEFAULT_CHUNK_BYTES,
) -> dict[str, Any]:
    """Compress, chunk, and hash a generated DuckDB artifact.

    The artifact manifest is the contract shared by the release workflow and
    the runtime downloader. Chunks are byte ranges of one gzip stream; the
    downloader concatenates them before decompressing.
    """
    database_path = database_path.resolve()
    manifest_path = manifest_path.resolve()
    out_dir = out_dir.resolve()
    if not database_path.is_file():
        raise FileNotFoundError(f"database not found: {database_path}")
    if not manifest_path.is_file():
        raise FileNotFoundError(f"manifest not found: {manifest_path}")

    source_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    profile = str(source_manifest.get("profile") or "")
    if not profile:
        raise ValueError("source manifest is missing profile")
    prefix = f"{ARTIFACT_PREFIX}-{profile}"
    out_dir.mkdir(parents=True, exist_ok=True)
    for stale in out_dir.glob(f"{prefix}.*.duckdb.gz.part"):
        stale.unlink()

    writer: _ChunkWriter | None = None
    try:
        writer = _ChunkWriter(out_dir, prefix, chunk_bytes)
        with (
            database_path.open("rb") as source,
            gzip.GzipFile(filename="", mode="wb", fileobj=writer, mtime=0) as gz,
        ):
            shutil.copyfileobj(source, gz, length=1024 * 1024)
        writer.close()
        compressed_size = writer.size
        compressed_sha256 = writer.sha256
        chunks = writer.chunks
    finally:
        if writer is not None:
            writer.close()

    artifact_manifest = {
        "dataset_version": DATASET_VERSION,
        "schema_version": source_manifest.get("schema_version"),
        "generator_version": source_manifest.get("generator_version"),
        "geography_edition": source_manifest.get("geography_edition"),
        "artifact": ARTIFACT_PREFIX,
        "dataset": source_manifest.get("dataset"),
        "profile": profile,
        "seed": source_manifest.get("seed"),
        "as_of_date": source_manifest.get("as_of_date"),
        "history_start": source_manifest.get("history_start"),
        "duckdb_version": source_manifest.get("duckdb_version"),
        "logical_hash": source_manifest.get("logical_hash"),
        "row_counts": source_manifest.get("row_counts", {}),
        "invariants": source_manifest.get("invariants", {}),
        "compression": "gzip",
        "compressed_size": compressed_size,
        "compressed_sha256": compressed_sha256,
        "uncompressed_size": database_path.stat().st_size,
        "uncompressed_sha256": _sha256_file(database_path),
        "chunks": chunks,
    }
    manifest_out = out_dir / f"{prefix}.manifest.json"
    manifest_out.write_text(
        json.dumps(artifact_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return {
        "manifest": str(manifest_out),
        "chunks": [str(out_dir / chunk["name"]) for chunk in chunks],
        "dataset_version": DATASET_VERSION,
        "compressed_size": compressed_size,
        "uncompressed_size": artifact_manifest["uncompressed_size"],
        "logical_hash": artifact_manifest["logical_hash"],
    }
