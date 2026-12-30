from __future__ import annotations

import gzip
import hashlib
import json
import random

from banking_test_data.artifact import DATASET_VERSION, package_artifact
from banking_test_data.schema import SCHEMA_VERSION

from kontext.runtime.local.sample_project import DATASET_SCHEMA_VERSION
from kontext.runtime.local.sample_project import DATASET_VERSION as RUNTIME_DATASET_VERSION


def test_package_artifact_chunks_and_round_trips(tmp_path) -> None:
    database = tmp_path / "banking.duckdb"
    payload = random.Random(42).randbytes(10_000)
    database.write_bytes(payload)
    manifest = tmp_path / "banking.manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "dataset": "kontext-synthetic-banking-test-dataset",
                "schema_version": SCHEMA_VERSION,
                "generator_version": "0.1.0",
                "geography_edition": "ASGS_2026_ED4",
                "profile": "smoke",
                "seed": 20261130,
                "as_of_date": "2026-11-30",
                "history_start": "2025-12-01",
                "duckdb_version": "2.0.1",
                "logical_hash": "abc123",
                "row_counts": {"account": 1},
                "invariants": {"ledger_daily_reconciliation": 0},
            }
        ),
        encoding="utf-8",
    )
    out_dir = tmp_path / "release"
    result = package_artifact(database, manifest, out_dir, chunk_bytes=1024)

    artifact_manifest = json.loads(
        (out_dir / "synthetic-banking-test-smoke.manifest.json").read_text(encoding="utf-8")
    )
    assert artifact_manifest["dataset_version"] == DATASET_VERSION
    assert artifact_manifest["schema_version"] == SCHEMA_VERSION
    assert artifact_manifest["generator_version"] == "0.1.0"
    assert artifact_manifest["geography_edition"] == "ASGS_2026_ED4"
    assert DATASET_VERSION == RUNTIME_DATASET_VERSION
    assert SCHEMA_VERSION == DATASET_SCHEMA_VERSION
    assert artifact_manifest["logical_hash"] == "abc123"
    assert artifact_manifest["uncompressed_sha256"] == hashlib.sha256(payload).hexdigest()
    assert len(artifact_manifest["chunks"]) > 1
    assert (
        sum(chunk["size"] for chunk in artifact_manifest["chunks"])
        == artifact_manifest["compressed_size"]
    )
    compressed = b"".join(
        (out_dir / chunk["name"]).read_bytes() for chunk in artifact_manifest["chunks"]
    )
    assert hashlib.sha256(compressed).hexdigest() == artifact_manifest["compressed_sha256"]
    assert gzip.decompress(compressed) == payload
    assert result["chunks"]
