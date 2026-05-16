"""
Unit tests for MLVault core logic.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

import pytest

from mlvault.core.registry import Registry
from mlvault.utils.hashing import compute_hash, compute_file_hash


# ------------------------------------------------------------------ #
#  Fixtures                                                            #
# ------------------------------------------------------------------ #


@pytest.fixture
def tmp_vault(tmp_path):
    """A fresh Registry backed by a temp directory."""
    return Registry(str(tmp_path / "vault"))


@pytest.fixture
def sample_csv(tmp_path) -> Path:
    """Write a small CSV and return its path."""
    p = tmp_path / "data.csv"
    p.write_text("id,label\n1,cat\n2,dog\n3,bird\n", encoding="utf-8")
    return p


@pytest.fixture
def sample_dir(tmp_path) -> Path:
    """Create a small directory of files."""
    d = tmp_path / "dataset"
    d.mkdir()
    (d / "train.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    (d / "test.csv").write_text("a,b\n3,4\n", encoding="utf-8")
    sub = d / "images"
    sub.mkdir()
    (sub / "img1.txt").write_text("fake_image_data_1", encoding="utf-8")
    return d


# ------------------------------------------------------------------ #
#  Hashing utilities                                                   #
# ------------------------------------------------------------------ #


def test_compute_hash_deterministic():
    assert compute_hash("hello") == compute_hash("hello")


def test_compute_hash_differs():
    assert compute_hash("hello") != compute_hash("world")


def test_compute_file_hash(sample_csv):
    h1 = compute_file_hash(sample_csv)
    h2 = compute_file_hash(sample_csv)
    assert h1 == h2
    assert len(h1) == 64  # sha256 hex


# ------------------------------------------------------------------ #
#  Registry & Dataset                                                  #
# ------------------------------------------------------------------ #


def test_commit_single_file(tmp_vault, sample_csv):
    version = tmp_vault.commit("animals", str(sample_csv), tag="v1", message="init")
    assert version.tag == "v1"
    assert version.num_files == 1
    assert version.dataset_name == "animals"
    assert version.size_bytes > 0


def test_commit_directory(tmp_vault, sample_dir):
    version = tmp_vault.commit("img_data", str(sample_dir), tag="v1")
    assert version.num_files == 3  # train.csv + test.csv + img1.txt


def test_duplicate_tag_raises(tmp_vault, sample_csv):
    tmp_vault.commit("ds", str(sample_csv), tag="v1")
    with pytest.raises(ValueError, match="already exists"):
        tmp_vault.commit("ds", str(sample_csv), tag="v1")


def test_history_ordered(tmp_vault, sample_csv):
    tmp_vault.commit("ds", str(sample_csv), tag="v1")
    tmp_vault.commit("ds", str(sample_csv), tag="v2")
    versions = tmp_vault.history("ds")
    assert [v.tag for v in versions] == ["v1", "v2"]


def test_checkout_restores_file(tmp_vault, sample_csv, tmp_path):
    tmp_vault.commit("ds", str(sample_csv), tag="v1")
    out = tmp_path / "restored"
    tmp_vault.checkout("ds", "v1", str(out))
    restored = out / "data.csv"
    assert restored.exists()
    assert restored.read_text() == sample_csv.read_text()


def test_checkout_by_short_id(tmp_vault, sample_csv, tmp_path):
    v = tmp_vault.commit("ds", str(sample_csv), tag="v1")
    out = tmp_path / "out"
    tmp_vault.checkout("ds", v.short_id, str(out))
    assert (out / "data.csv").exists()


def test_diff(tmp_vault, tmp_path):
    d1 = tmp_path / "d1"
    d1.mkdir()
    (d1 / "a.csv").write_text("x\n1\n")
    (d1 / "b.csv").write_text("y\n2\n")
    tmp_vault.commit("ds", str(d1), tag="v1")

    d2 = tmp_path / "d2"
    d2.mkdir()
    (d2 / "a.csv").write_text("x\n99\n")   # modified
    (d2 / "c.csv").write_text("z\n3\n")    # added  (b.csv removed)
    tmp_vault.commit("ds", str(d2), tag="v2")

    result = tmp_vault.diff("ds", "v1", "v2")
    assert "a.csv" in result["modified"]
    assert "b.csv" in result["removed"]
    assert "c.csv" in result["added"]


def test_delete_version(tmp_vault, sample_csv):
    tmp_vault.commit("ds", str(sample_csv), tag="v1")
    tmp_vault.commit("ds", str(sample_csv), tag="v2")
    tmp_vault.dataset("ds").delete_version("v1")
    tags = [v.tag for v in tmp_vault.history("ds")]
    assert "v1" not in tags
    assert "v2" in tags


def test_delete_dataset(tmp_vault, sample_csv):
    tmp_vault.commit("ds", str(sample_csv), tag="v1")
    tmp_vault.delete_dataset("ds")
    assert "ds" not in tmp_vault.list_datasets()


def test_list_datasets(tmp_vault, sample_csv):
    tmp_vault.commit("alpha", str(sample_csv), tag="v1")
    tmp_vault.commit("beta", str(sample_csv), tag="v1")
    names = tmp_vault.list_datasets()
    assert "alpha" in names
    assert "beta" in names


def test_unknown_tag_raises(tmp_vault, sample_csv):
    tmp_vault.commit("ds", str(sample_csv), tag="v1")
    with pytest.raises(KeyError):
        tmp_vault.dataset("ds").get_version("does_not_exist")


def test_metadata_roundtrip(tmp_vault, sample_csv):
    meta = {"source": "kaggle", "rows": 1000, "split": "train"}
    v = tmp_vault.commit("ds", str(sample_csv), tag="v1", metadata=meta)
    retrieved = tmp_vault.dataset("ds").get_version("v1")
    assert retrieved.metadata == meta
