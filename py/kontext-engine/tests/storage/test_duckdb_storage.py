"""
Tests for DuckDB Storage Manager.

Tests the DuckDBStorageManager class which handles local storage path resolution.
"""

from kontext.engine.storage.duckdb_storage import DuckDBStorageManager
from kontext.storage import StorageConfig, StorageProvider


class TestDuckDBStorageManagerStorageUri:
    """Tests for storage URI generation."""

    def test_get_storage_uri_absolute_path_passthrough(self):
        """Absolute local paths should be returned as-is."""
        config = StorageConfig(provider=StorageProvider.LOCAL)
        manager = DuckDBStorageManager(config)
        uri = manager.get_storage_uri("project-123", "/data/file.parquet")
        assert uri == "/data/file.parquet"

    def test_get_storage_uri_relative_path_with_base(self):
        """Relative paths should be resolved against local_base_path."""
        config = StorageConfig(provider=StorageProvider.LOCAL, local_base_path="/tmp/storage")
        manager = DuckDBStorageManager(config)
        uri = manager.get_storage_uri("project-123", "data/file.parquet")
        assert uri == "/tmp/storage/data/file.parquet"
