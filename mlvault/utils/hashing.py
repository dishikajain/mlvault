"""
Hashing utilities for dataset versioning.
"""
import hashlib
import os
from pathlib import Path
from typing import Union


def compute_hash(data: Union[str, bytes], algorithm: str = "sha256") -> str:
    """Compute hash of string or bytes data."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    h = hashlib.new(algorithm)
    h.update(data)
    return h.hexdigest()


def compute_file_hash(filepath: Union[str, Path], algorithm: str = "sha256") -> str:
    """Compute hash of a file in chunks (memory efficient)."""
    h = hashlib.new(algorithm)
    filepath = Path(filepath)
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_directory_hash(dirpath: Union[str, Path], algorithm: str = "sha256") -> str:
    """
    Compute a deterministic hash of a directory by hashing all file
    contents and relative paths in sorted order.
    """
    dirpath = Path(dirpath)
    h = hashlib.new(algorithm)
    for fpath in sorted(dirpath.rglob("*")):
        if fpath.is_file():
            rel = str(fpath.relative_to(dirpath))
            h.update(rel.encode("utf-8"))
            file_hash = compute_file_hash(fpath, algorithm)
            h.update(file_hash.encode("utf-8"))
    return h.hexdigest()
