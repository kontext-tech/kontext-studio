from __future__ import annotations

import gzip
import hashlib
import json
import uuid
from pathlib import Path
from unittest.mock import patch

import duckdb
import pytest
from sqlalchemy import func, select

from kontext.catalog import CatalogManagementService
from kontext.data import FileDataService
from kontext.data.database import get_engine, get_session_factory, get_sync_db_session
from kontext.data.models import Project, ProjectFile
from kontext.okf import OkfConceptStore
from kontext.project.local import delete_project_service, get_project_by_code_service
from kontext.runtime.local.bootstrap import complete_local_setup, initialize_local_mode
from kontext.runtime.local.sample_project import (
    SAMPLE_PROJECT_CODE,
    download_dataset,
    seed_sample_project,
)
from kontext.storage import clear_storage_provider_cache


def _clear_caches() -> None:
    get_engine.cache_clear()
    get_session_factory.cache_clear()
    clear_storage_provider_cache()


def _tiny_dataset_gz(path: Path) -> bytes:
    raw_path = path.with_suffix("")
    connection = duckdb.connect(str(raw_path))
    connection.execute("CREATE TABLE customer (customer_id INTEGER)")
    connection.execute("INSERT INTO customer VALUES (1)")
    connection.close()
    payload = raw_path.read_bytes()
    path.write_bytes(gzip.compress(payload, mtime=0))
    return payload


def test_first_run_seeds_one_sample_project(tmp_path, monkeypatch) -> None:
    database_url = f"sqlite:///{tmp_path / 'kontext.db'}"
    storage = tmp_path / "storage"
    local_data = tmp_path / "local"
    sample_gz = tmp_path / "sample.duckdb.gz"
    _tiny_dataset_gz(sample_gz)
    monkeypatch.setenv("FILE_STORAGE_PATH", str(storage))
    monkeypatch.setenv("KONTEXT_LOCAL_STORAGE_PATH", str(storage))
    monkeypatch.setenv("KONTEXT_LAKE_PATH", str(tmp_path / "lake"))
    monkeypatch.setenv("KONTEXT_SAMPLE_DATASET_PATH", str(sample_gz))

    with (
        patch(
            "kontext.runtime.local.config.get_local_database_url",
            return_value=database_url,
        ),
        patch(
            "kontext.runtime.local.auth.get_local_jwt_secret",
            return_value="test-local-secret",
        ),
        patch(
            "kontext.runtime.local.sample_project.get_local_data_dir",
            return_value=local_data,
        ),
    ):
        _clear_caches()
        try:
            initialize_local_mode()
            complete_local_setup(
                first_name="Sample",
                last_name="User",
                email="sample@example.com",
            )
            project = get_project_by_code_service(SAMPLE_PROJECT_CODE)
            assert seed_sample_project() is None

            async def inspect() -> None:
                catalog = CatalogManagementService(project.id)
                connections = await catalog.list_connections()
                entity_names = {entity.entity_name for entity in await catalog.list_entities()}
                assert any(
                    connection.display_name == "Synthetic Banking Test Dataset"
                    for connection in connections
                )
                assert "customer" in entity_names
                files = await FileDataService(project.id).get_paginated_files_by_project_id_async(
                    uuid.UUID(project.id), 1, 50
                )
                names = {item.name for item in files.items}
                assert "Synthetic Banking Test Dataset.md" in names
                assert "Synthetic Banking Test Dataset overview.kontext" in names

            import asyncio

            asyncio.run(inspect())
            concepts = OkfConceptStore.for_project(project.id).list_concepts()
            assert {concept.id for concept in concepts} == {
                "entities/account",
                "entities/customer",
                "metrics/available-balance",
            }
            dataset = storage / "datasets" / "synthetic-banking-test" / "smoke" / "banking.duckdb"
            assert dataset.is_file()
            markers = list((local_data / "sample_projects").glob("*.json"))
            assert len(markers) == 1
            with get_sync_db_session() as session:
                project_count = session.execute(
                    select(func.count())
                    .select_from(Project)
                    .where(
                        Project.project_code == SAMPLE_PROJECT_CODE,
                        Project.is_deleted.is_(False),
                    )
                ).scalar()
                assert project_count == 1
                file_count = session.execute(
                    select(func.count())
                    .select_from(ProjectFile)
                    .where(ProjectFile.project_id == uuid.UUID(project.id))
                ).scalar()
                assert file_count == 2

            delete_project_service(project.id)
            assert seed_sample_project() is None
            restored = seed_sample_project(force=True)
            assert restored is not None
            assert restored["project_id"] != project.id
            assert get_project_by_code_service(SAMPLE_PROJECT_CODE).id == restored["project_id"]
        finally:
            _clear_caches()


def test_download_dataset_verifies_chunks(tmp_path) -> None:
    release = tmp_path / "release"
    release.mkdir()
    raw = b"synthetic-banking-test-download-payload" * 200
    compressed = gzip.compress(raw, mtime=0)
    chunks = [compressed[:257], compressed[257:513], compressed[513:]]
    chunk_entries = []
    for index, chunk in enumerate(chunks):
        name = f"synthetic-banking-test-smoke.{index:03d}.duckdb.gz.part"
        (release / name).write_bytes(chunk)
        chunk_entries.append(
            {"name": name, "size": len(chunk), "sha256": hashlib.sha256(chunk).hexdigest()}
        )
    manifest = {
        "artifact": "synthetic-banking-test",
        "profile": "smoke",
        "compressed_size": len(compressed),
        "compressed_sha256": hashlib.sha256(compressed).hexdigest(),
        "uncompressed_size": len(raw),
        "uncompressed_sha256": hashlib.sha256(raw).hexdigest(),
        "chunks": chunk_entries,
    }
    (release / "synthetic-banking-test-smoke.manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    destination = tmp_path / "out" / "banking.duckdb"
    result = download_dataset(
        "smoke",
        base_url=release.as_uri(),
        destination=destination,
    )
    assert result["path"] == destination.resolve()
    assert destination.read_bytes() == raw

    (release / chunk_entries[0]["name"]).write_bytes(b"corrupt")
    with pytest.raises(ValueError, match=r"chunk size mismatch|chunk checksum mismatch"):
        download_dataset("smoke", base_url=release.as_uri(), destination=destination)
