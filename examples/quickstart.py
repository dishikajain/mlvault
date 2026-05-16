#!/usr/bin/env python3
"""
examples/quickstart.py
======================
End-to-end demo of MLVault Python API.

Run from the project root:
    python examples/quickstart.py
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from mlvault.core.registry import Registry

# ─────────────────────────────────────────────
# 1. Setup: create a temporary vault + fake data
# ─────────────────────────────────────────────
vault_dir = tempfile.mkdtemp(prefix="mlvault_demo_")
registry = Registry(vault_dir)

data_dir = Path(tempfile.mkdtemp(prefix="ml_data_"))

# Fake "v1" data
v1_dir = data_dir / "v1"
v1_dir.mkdir()
(v1_dir / "train.csv").write_text(
    "id,feature1,feature2,label\n"
    "1,0.5,1.2,0\n"
    "2,1.1,0.8,1\n"
    "3,0.3,2.0,0\n",
    encoding="utf-8",
)
(v1_dir / "test.csv").write_text(
    "id,feature1,feature2,label\n"
    "4,0.7,1.5,1\n",
    encoding="utf-8",
)

# Fake "v2" data — added a row, changed a label
v2_dir = data_dir / "v2"
v2_dir.mkdir()
(v2_dir / "train.csv").write_text(
    "id,feature1,feature2,label\n"
    "1,0.5,1.2,0\n"
    "2,1.1,0.8,1\n"
    "3,0.3,2.0,1\n"   # label changed!
    "5,0.9,0.4,0\n",  # new row
    encoding="utf-8",
)
(v2_dir / "test.csv").write_text(
    "id,feature1,feature2,label\n"
    "4,0.7,1.5,1\n"
    "6,0.2,3.1,0\n",  # new row
    encoding="utf-8",
)
(v2_dir / "val.csv").write_text(   # new file
    "id,feature1,feature2,label\n"
    "7,1.0,1.0,1\n",
    encoding="utf-8",
)

print("=" * 60)
print("  MLVault Quickstart Demo")
print("=" * 60)

# ─────────────────────────────────────────────
# 2. Commit v1
# ─────────────────────────────────────────────
print("\n[1] Committing initial dataset (v1) …")
v1 = registry.commit(
    dataset_name="iris_experiment",
    data_path=str(v1_dir),
    tag="v1.0",
    message="Initial training split",
    author="alice",
    metadata={"rows": 3, "source": "synthetic"},
)
print(f"    → Version ID : {v1.version_id}")
print(f"    → Tag        : {v1.tag}")
print(f"    → Files      : {v1.num_files}")
print(f"    → Hash       : {v1.file_hash[:16]}…")

# ─────────────────────────────────────────────
# 3. Commit v2
# ─────────────────────────────────────────────
print("\n[2] Committing updated dataset (v2) …")
v2 = registry.commit(
    dataset_name="iris_experiment",
    data_path=str(v2_dir),
    tag="v1.1",
    message="Added validation split, fixed label in row 3",
    author="bob",
    metadata={"rows": 4, "source": "synthetic", "changes": "label fix + val set"},
)
print(f"    → Version ID : {v2.version_id}")
print(f"    → Tag        : {v2.tag}")
print(f"    → Files      : {v2.num_files}")

# ─────────────────────────────────────────────
# 4. History
# ─────────────────────────────────────────────
print("\n[3] Version history:")
for v in registry.history("iris_experiment"):
    print(f"    {v.short_id}  [{v.tag}]  {v.created_at[:19]}  {v.message}")

# ─────────────────────────────────────────────
# 5. Diff
# ─────────────────────────────────────────────
print("\n[4] Diff v1.0 → v1.1:")
result = registry.diff("iris_experiment", "v1.0", "v1.1")
print(f"    Added    : {result['added']}")
print(f"    Removed  : {result['removed']}")
print(f"    Modified : {result['modified']}")
print(f"    Unchanged: {result['unchanged_count']} file(s)")
print(f"    Size Δ   : +{result['size_diff_bytes']} bytes")

# ─────────────────────────────────────────────
# 6. Checkout v1
# ─────────────────────────────────────────────
print("\n[5] Checking out v1.0 …")
out = data_dir / "restored_v1"
registry.checkout("iris_experiment", "v1.0", str(out))
restored_files = list(out.rglob("*"))
print(f"    Restored {len([f for f in restored_files if Path(f).is_file()])} file(s) to {out}")

# ─────────────────────────────────────────────
# 7. List datasets
# ─────────────────────────────────────────────
print("\n[6] All datasets in vault:")
for name in registry.list_datasets():
    count = len(registry.history(name))
    print(f"    • {name}  ({count} version(s))")

# ─────────────────────────────────────────────
# Cleanup
# ─────────────────────────────────────────────
shutil.rmtree(vault_dir)
shutil.rmtree(str(data_dir))
print("\n✓ Demo complete — temp files cleaned up.\n")
