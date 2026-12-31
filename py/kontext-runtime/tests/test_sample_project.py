from __future__ import annotations

import gzip
import hashlib
import json
import time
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
from kontext.project.local import (
    delete_project_service,
    ensure_local_project_configuration,
    get_project_by_code_service,
    migrate_local_project_configurations_to_lake,
)
from kontext.runtime.local import sample_project
from kontext.runtime.local.bootstrap import complete_local_setup, initialize_local_mode
from kontext.runtime.local.sample_project import (
    DATASET_RELEASE_TAG,
    DATASET_SCHEMA_VERSION,
    DATASET_VERSION,
    SAMPLE_PROJECT_CODE,
    dataset_release_base_url,
    dataset_status,
    download_dataset,
    seed_sample_project,
    start_dataset_download,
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


def _tiny_dataset_db(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = duckdb.connect(str(path))
    connection.execute("CREATE TABLE customer (customer_id INTEGER)")
    connection.execute("INSERT INTO customer VALUES (1)")
    connection.close()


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
            project_config_path = tmp_path / "lake" / "projects" / project.id / "project.json"
            assert project_config_path.is_file()
            project_config_path.unlink()
            migrate_local_project_configurations_to_lake()
            assert project_config_path.is_file()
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
            restored_config_path = (
                tmp_path / "lake" / "projects" / restored["project_id"] / "project.json"
            )
            assert restored_config_path.is_file()
            restored_config_path.unlink()
            ensure_local_project_configuration(restored["project_id"])
            assert restored_config_path.is_file()
        finally:
            _clear_caches()


def test_sample_project_falls_back_to_installed_standard(tmp_path, monkeypatch) -> None:
    database_url = f"sqlite:///{tmp_path / 'kontext.db'}"
    storage = tmp_path / "storage"
    local_data = tmp_path / "local"
    monkeypatch.setenv("FILE_STORAGE_PATH", str(storage))
    monkeypatch.setenv("KONTEXT_LOCAL_STORAGE_PATH", str(storage))
    monkeypatch.setenv("KONTEXT_LAKE_PATH", str(tmp_path / "lake"))
    monkeypatch.delenv("KONTEXT_SAMPLE_DATASET_PATH", raising=False)
    monkeypatch.setattr(
        sample_project,
        "_BUNDLED_SAMPLE",
        tmp_path / "missing-bundled-smoke.duckdb.gz",
    )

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
            standard = (
                storage / "datasets" / "synthetic-banking-test" / "standard" / "banking.duckdb"
            )
            _tiny_dataset_db(standard)
            marker = seed_sample_project(force=True)
            assert marker is not None
            assert marker["dataset_profile"] == "standard"
            assert marker["dataset_path"] == str(standard.resolve())
            smoke = storage / "datasets" / "synthetic-banking-test" / "smoke" / "banking.duckdb"
            assert not smoke.exists()

            async def inspect() -> None:
                project = get_project_by_code_service(SAMPLE_PROJECT_CODE)
                catalog = CatalogManagementService(project.id)
                connections = await catalog.list_connections()
                sample_connection = next(
                    connection
                    for connection in connections
                    if connection.display_name == "Synthetic Banking Test Dataset"
                )
                assert sample_connection.config.database_path == str(standard.resolve())
                assert "customer" in {
                    entity.entity_name for entity in await catalog.list_entities()
                }

            import asyncio

            asyncio.run(inspect())
            restored = seed_sample_project(force=True)
            assert restored is not None
            assert restored["catalog_connection_id"] == marker["catalog_connection_id"]

            assert seed_sample_project(force=True, dataset_profile="smoke") is None
            smoke = storage / "datasets" / "synthetic-banking-test" / "smoke" / "banking.duckdb"
            _tiny_dataset_db(smoke)
            smoke_marker = seed_sample_project(force=True, dataset_profile="smoke")
            assert smoke_marker is not None
            assert smoke_marker["dataset_profile"] == "smoke"
            assert smoke_marker["dataset_path"] == str(smoke.resolve())
            standard_marker = seed_sample_project(force=True, dataset_profile="standard")
            assert standard_marker is not None
            assert standard_marker["dataset_profile"] == "standard"
            assert standard_marker["dataset_path"] == str(standard.resolve())
        finally:
            _clear_caches()


def _write_release_bundle(
    release: Path,
    *,
    dataset_version: str = DATASET_VERSION,
    schema_version: str = DATASET_SCHEMA_VERSION,
) -> tuple[bytes, dict[str, object]]:
    release.mkdir(parents=True, exist_ok=True)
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
    manifest: dict[str, object] = {
        "artifact": "synthetic-banking-test",
        "profile": "smoke",
        "dataset_version": dataset_version,
        "schema_version": schema_version,
        "compressed_size": len(compressed),
        "compressed_sha256": hashlib.sha256(compressed).hexdigest(),
        "uncompressed_size": len(raw),
        "uncompressed_sha256": hashlib.sha256(raw).hexdigest(),
        "chunks": chunk_entries,
    }
    (release / "synthetic-banking-test-smoke.manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    return raw, manifest


def test_download_dataset_verifies_chunks(tmp_path) -> None:
    release = tmp_path / "release"
    raw, _ = _write_release_bundle(release)
    destination = tmp_path / "out" / "banking.duckdb"
    result = download_dataset(
        "smoke",
        base_url=release.as_uri(),
        destination=destination,
    )
    assert result["path"] == destination.resolve()
    assert destination.read_bytes() == raw
    sidecar = json.loads(destination.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert sidecar["dataset_version"] == DATASET_VERSION
    assert sidecar["schema_version"] == DATASET_SCHEMA_VERSION

    (release / "synthetic-banking-test-smoke.000.duckdb.gz.part").write_bytes(b"corrupt")
    with pytest.raises(ValueError, match=r"chunk size mismatch|chunk checksum mismatch"):
        download_dataset("smoke", base_url=release.as_uri(), destination=destination)


def test_download_dataset_rejects_version_and_schema_mismatches(tmp_path) -> None:
    release = tmp_path / "release"
    _write_release_bundle(release, dataset_version="9.9.9")
    with pytest.raises(ValueError, match="does not match expected"):
        download_dataset("smoke", base_url=release.as_uri(), destination=tmp_path / "out.duckdb")

    _write_release_bundle(release, schema_version="9.9.9")
    with pytest.raises(ValueError, match="schema version"):
        download_dataset("smoke", base_url=release.as_uri(), destination=tmp_path / "out.duckdb")


def test_download_dataset_rejects_chunk_path_traversal(tmp_path) -> None:
    release = tmp_path / "release"
    _, manifest = _write_release_bundle(release)
    chunks = manifest["chunks"]
    assert isinstance(chunks, list)
    chunks[0]["name"] = "../outside.part"
    (release / "synthetic-banking-test-smoke.manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="Invalid dataset chunk name"):
        download_dataset("smoke", base_url=release.as_uri(), destination=tmp_path / "out.duckdb")


def test_dataset_release_url_is_pinned() -> None:
    assert dataset_release_base_url().endswith(f"/releases/download/{DATASET_RELEASE_TAG}")
    assert dataset_release_base_url("2.0.0").endswith("/releases/download/banking-test-data-v2.0.0")


def test_dataset_status_requires_existing_bundled_file(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(
        sample_project,
        "dataset_storage_path",
        lambda profile="smoke": tmp_path / "datasets" / profile / "banking.duckdb",
    )
    monkeypatch.setenv("KONTEXT_SAMPLE_DATASET_PATH", str(tmp_path / "missing.duckdb.gz"))
    assert dataset_status("smoke")["bundled"] is False


def test_start_dataset_download_rejects_manifest_phase(monkeypatch) -> None:
    monkeypatch.setattr(
        sample_project,
        "_download_states",
        {"standard": sample_project._DownloadState(state="manifest")},
    )
    with pytest.raises(ValueError, match="already in progress"):
        start_dataset_download("standard")


def test_background_download_updates_dataset_status(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(
        sample_project,
        "dataset_storage_path",
        lambda profile="smoke": tmp_path / "datasets" / profile / "banking.duckdb",
    )
    monkeypatch.setattr(sample_project, "_download_states", {})
    release = tmp_path / "release"
    raw, _ = _write_release_bundle(release)

    initial = start_dataset_download("smoke", base_url=release.as_uri())
    assert initial["profile"] == "smoke"
    assert initial["path"] == str(tmp_path / "datasets" / "smoke" / "banking.duckdb")

    deadline = time.monotonic() + 5
    status = dataset_status("smoke")
    while status["state"] not in ("ready", "error") and time.monotonic() < deadline:
        time.sleep(0.02)
        status = dataset_status("smoke")
    assert status["state"] == "ready", status.get("error")
    assert status["installed"] is True
    assert status["installed_version"] == DATASET_VERSION
    assert status["size_bytes"] == len(raw)
    assert Path(status["path"]).read_bytes() == raw
