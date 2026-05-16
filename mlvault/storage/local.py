"""
Local filesystem storage backend.

Layout::

    <root>/
      datasets/
        <dataset_name>/
          versions/
            <version_id>/
              meta.json
              data/          ← snapshot of the committed files
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import List

from ..core.version import Version
from ..utils.logging import get_logger

logger = get_logger(__name__)


class LocalStorage:
    """Stores dataset versions on the local filesystem."""

    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "datasets").mkdir(exist_ok=True)

    # ------------------------------------------------------------------ #
    #  Dataset lifecycle                                                   #
    # ------------------------------------------------------------------ #

    def init_dataset(self, name: str) -> None:
        self._dataset_dir(name).mkdir(parents=True, exist_ok=True)
        self._versions_dir(name).mkdir(parents=True, exist_ok=True)

    def list_datasets(self) -> List[str]:
        ds_root = self.root / "datasets"
        return sorted(d.name for d in ds_root.iterdir() if d.is_dir())

    def delete_dataset(self, name: str) -> None:
        shutil.rmtree(self._dataset_dir(name), ignore_errors=True)

    # ------------------------------------------------------------------ #
    #  Version lifecycle                                                   #
    # ------------------------------------------------------------------ #

    def save_version_meta(self, dataset_name: str, version: Version) -> None:
        meta_path = self._version_dir(dataset_name, version.version_id) / "meta.json"
        meta_path.parent.mkdir(parents=True, exist_ok=True)
        meta_path.write_text(version.to_json(), encoding="utf-8")

    def save_version_data(
        self, dataset_name: str, version_id: str, src: Path
    ) -> None:
        data_dir = self._version_dir(dataset_name, version_id) / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        if src.is_file():
            shutil.copy2(src, data_dir / src.name)
        else:
            shutil.copytree(src, data_dir, dirs_exist_ok=True)

    def load_version_data(
        self, dataset_name: str, version_id: str, dest: Path
    ) -> None:
        data_dir = self._version_dir(dataset_name, version_id) / "data"
        if not data_dir.exists():
            raise FileNotFoundError(
                f"No data snapshot found for version {version_id}"
            )
        shutil.copytree(data_dir, dest, dirs_exist_ok=True)

    def list_versions(self, dataset_name: str) -> List[Version]:
        versions_dir = self._versions_dir(dataset_name)
        versions: List[Version] = []
        for vdir in versions_dir.iterdir():
            meta_path = vdir / "meta.json"
            if meta_path.exists():
                versions.append(
                    Version.from_json(meta_path.read_text(encoding="utf-8"))
                )
        # Sort by creation time
        versions.sort(key=lambda v: v.created_at)
        return versions

    def delete_version(self, dataset_name: str, version_id: str) -> None:
        shutil.rmtree(
            self._version_dir(dataset_name, version_id), ignore_errors=True
        )

    # ------------------------------------------------------------------ #
    #  Path helpers                                                        #
    # ------------------------------------------------------------------ #

    def _dataset_dir(self, name: str) -> Path:
        return self.root / "datasets" / name

    def _versions_dir(self, name: str) -> Path:
        return self._dataset_dir(name) / "versions"

    def _version_dir(self, name: str, version_id: str) -> Path:
        return self._versions_dir(name) / version_id
