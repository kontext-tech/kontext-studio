from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DataPaths:
    root: Path
    data: Path
    raw: Path
    staged: Path
    processed: Path

    @classmethod
    def from_root(cls, root: Path) -> DataPaths:
        return cls(
            root=root,
            data=root / "data",
            raw=root / "data" / "raw",
            staged=root / "data" / "staged",
            processed=root / "data" / "processed",
        )

    def raw_source_dir(self, source_code: str) -> Path:
        return self.raw / source_code

    def downloads_dir(self, source_code: str) -> Path:
        return self.raw_source_dir(source_code) / "downloads"

    def staged_source_dir(self, source_code: str) -> Path:
        return self.staged / source_code

    def staged_archive_dir(self, source_code: str, archive_key: str) -> Path:
        return self.staged_source_dir(source_code) / archive_key

    def processed_source_dir(self, source_code: str) -> Path:
        return self.processed / source_code

    def processed_level_dir(self, source_code: str, level_name: str) -> Path:
        return self.processed_source_dir(source_code) / level_name

    def processed_parent_dir(self, source_code: str, level_name: str) -> Path:
        return self.processed_level_dir(source_code, level_name) / "parents"


def ensure_directories(paths: DataPaths) -> None:
    for directory in (paths.data, paths.raw, paths.staged, paths.processed):
        directory.mkdir(parents=True, exist_ok=True)
