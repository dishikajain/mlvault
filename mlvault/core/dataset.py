"""
Dataset — high-level operations on a named dataset.

New in v2.0
-----------
- Row-level diff for CSV files: shows exactly which rows were added,
  removed, or modified, and which columns changed in each row.
- Summary statistics on every diff (row counts, column changes).
- Non-CSV files still get file-level diff (hash comparison).
"""
from __future__ import annotations

import csv
import io
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..utils.hashing import compute_file_hash, compute_directory_hash
from ..utils.logging import get_logger
from .version import Version

logger = get_logger(__name__)


def _collect_files(path: Path) -> List[Dict[str, str]]:
    entries: List[Dict[str, str]] = []
    if path.is_file():
        entries.append({"path": path.name, "hash": compute_file_hash(path)})
    else:
        for fpath in sorted(path.rglob("*")):
            if fpath.is_file():
                entries.append({
                    "path": str(fpath.relative_to(path)),
                    "hash": compute_file_hash(fpath),
                })
    return entries


def _dir_size(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


# ──────────────────────────────────────────────────────────────────────────────
#  CSV row-level diff engine
# ──────────────────────────────────────────────────────────────────────────────

def _read_csv(path: Path) -> Tuple[List[str], List[Dict[str, str]]]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        headers = list(reader.fieldnames or [])
        rows = [dict(row) for row in reader]
        return headers, rows
    except Exception:
        return [], []


def _row_key(row: Dict[str, str], headers: List[str]) -> str:
    if headers:
        return str(row.get(headers[0], ""))
    return "|".join(str(v) for v in row.values())


def csv_diff(path_a: Path, path_b: Path) -> Dict[str, Any]:
    """Deep row-level diff between two CSV files."""
    headers_a, rows_a = _read_csv(path_a)
    headers_b, rows_b = _read_csv(path_b)

    set_a, set_b = set(headers_a), set(headers_b)
    cols_added   = [c for c in headers_b if c not in set_a]
    cols_removed = [c for c in headers_a if c not in set_b]

    index_a: Dict[str, Dict[str, str]] = {}
    for row in rows_a:
        k = _row_key(row, headers_a)
        index_a.setdefault(k, row)

    index_b: Dict[str, Dict[str, str]] = {}
    for row in rows_b:
        k = _row_key(row, headers_b)
        index_b.setdefault(k, row)

    keys_a, keys_b = set(index_a), set(index_b)
    rows_added_list   = [index_b[k] for k in sorted(keys_b - keys_a)]
    rows_removed_list = [index_a[k] for k in sorted(keys_a - keys_b)]

    rows_modified: List[Dict[str, Any]] = []
    rows_unchanged = 0
    common_cols = [c for c in headers_a if c in set_b]

    for k in sorted(keys_a & keys_b):
        ra, rb = index_a[k], index_b[k]
        changes = []
        for col in common_cols:
            old_val, new_val = ra.get(col, ""), rb.get(col, "")
            if old_val != new_val:
                changes.append({"column": col, "old": old_val, "new": new_val})
        if changes:
            rows_modified.append({"row_id": k, "column_changes": changes})
        else:
            rows_unchanged += 1

    parts = []
    if rows_added_list:   parts.append(f"{len(rows_added_list)} row(s) added")
    if rows_removed_list: parts.append(f"{len(rows_removed_list)} row(s) removed")
    if rows_modified:     parts.append(f"{len(rows_modified)} row(s) modified")
    if cols_added:        parts.append(f"{len(cols_added)} column(s) added")
    if cols_removed:      parts.append(f"{len(cols_removed)} column(s) removed")
    summary = ", ".join(parts) if parts else "No changes detected"

    return {
        "columns_a": headers_a, "columns_b": headers_b,
        "columns_added": cols_added, "columns_removed": cols_removed,
        "rows_added": rows_added_list, "rows_removed": rows_removed_list,
        "rows_modified": rows_modified,
        "rows_unchanged_count": rows_unchanged,
        "total_rows_a": len(rows_a), "total_rows_b": len(rows_b),
        "summary": summary,
    }


# ──────────────────────────────────────────────────────────────────────────────
#  Dataset class
# ──────────────────────────────────────────────────────────────────────────────

class Dataset:
    """Represents a versioned ML dataset."""

    def __init__(self, name: str, storage):
        self.name = name
        self.storage = storage

    def commit(self, data_path: str, tag: str, message: str = "",
               author: str = "unknown", metadata: Optional[Dict[str, Any]] = None) -> Version:
        src = Path(data_path).resolve()
        if not src.exists():
            raise FileNotFoundError(f"Data path does not exist: {src}")
        if self._tag_exists(tag):
            raise ValueError(f"Tag '{tag}' already exists for dataset '{self.name}'.")

        logger.info("Hashing data at %s …", src)
        file_hash  = compute_file_hash(src) if src.is_file() else compute_directory_hash(src)
        files      = _collect_files(src)
        size_bytes = _dir_size(src)
        history    = self.history()
        parent_id  = history[-1].version_id if history else None

        version = Version.create(
            dataset_name=self.name, tag=tag, file_hash=file_hash,
            size_bytes=size_bytes, num_files=len(files),
            message=message, author=author, parent_id=parent_id,
            metadata=metadata or {}, files=files,
        )
        self.storage.save_version_data(self.name, version.version_id, src)
        self.storage.save_version_meta(self.name, version)
        logger.info("Committed version %s  tag='%s'  %d file(s)  %s",
                    version.short_id, tag, len(files), version.size_human)
        return version

    def checkout(self, tag_or_id: str, dest_path: str) -> Version:
        version = self._resolve(tag_or_id)
        dest = Path(dest_path)
        dest.mkdir(parents=True, exist_ok=True)
        self.storage.load_version_data(self.name, version.version_id, dest)
        logger.info("Checked out version %s → %s", version.short_id, dest)
        return version

    def diff(self, tag_or_id_a: str, tag_or_id_b: str) -> Dict[str, Any]:
        va = self._resolve(tag_or_id_a)
        vb = self._resolve(tag_or_id_b)

        files_a = {f["path"]: f["hash"] for f in va.files}
        files_b = {f["path"]: f["hash"] for f in vb.files}

        added     = [p for p in files_b if p not in files_a]
        removed   = [p for p in files_a if p not in files_b]
        modified  = [p for p in files_a if p in files_b and files_a[p] != files_b[p]]
        unchanged = [p for p in files_a if p in files_b and files_a[p] == files_b[p]]

        csv_diffs: Dict[str, Any] = {}
        for file_path in modified:
            if file_path.lower().endswith(".csv"):
                pa = self._data_path(va.version_id, file_path)
                pb = self._data_path(vb.version_id, file_path)
                if pa and pb:
                    csv_diffs[file_path] = csv_diff(pa, pb)

        for file_path in added:
            if file_path.lower().endswith(".csv"):
                pb = self._data_path(vb.version_id, file_path)
                if pb:
                    headers, rows = _read_csv(pb)
                    csv_diffs[file_path] = {
                        "columns_a": [], "columns_b": headers,
                        "columns_added": headers, "columns_removed": [],
                        "rows_added": rows, "rows_removed": [],
                        "rows_modified": [], "rows_unchanged_count": 0,
                        "total_rows_a": 0, "total_rows_b": len(rows),
                        "summary": f"New file — {len(rows)} row(s)",
                    }

        return {
            "version_a": {"id": va.short_id, "tag": va.tag},
            "version_b": {"id": vb.short_id, "tag": vb.tag},
            "added": added, "removed": removed,
            "modified": modified, "unchanged_count": len(unchanged),
            "size_diff_bytes": vb.size_bytes - va.size_bytes,
            "csv_diffs": csv_diffs,
        }

    def _data_path(self, version_id: str, file_path: str) -> Optional[Path]:
        p = (self.storage.root / "datasets" / self.name
             / "versions" / version_id / "data" / file_path)
        return p if p.exists() else None

    def delete_version(self, tag_or_id: str) -> None:
        version = self._resolve(tag_or_id)
        self.storage.delete_version(self.name, version.version_id)
        logger.info("Deleted version %s (%s)", version.short_id, version.tag)

    def history(self) -> List[Version]:
        return self.storage.list_versions(self.name)

    def get_version(self, tag_or_id: str) -> Version:
        return self._resolve(tag_or_id)

    def _tag_exists(self, tag: str) -> bool:
        return any(v.tag == tag for v in self.history())

    def _resolve(self, tag_or_id: str) -> Version:
        versions = self.history()
        for v in versions:
            if v.tag == tag_or_id:
                return v
        for v in versions:
            if v.version_id == tag_or_id or v.version_id.startswith(tag_or_id):
                return v
        raise KeyError(f"No version found for tag/id '{tag_or_id}' in dataset '{self.name}'")
