#  MLVault — Data Versioning Tool for ML Datasets

A lightweight, Git-inspired data versioning tool for machine learning datasets.
Track every change to your training data, restore any historical snapshot, and compare
dataset versions — all from the command line or Python API.

---

##  Project Structure

```
mlvault/
├── mlvault/                  ← Python package
│   ├── __init__.py
│   ├── cli/
│   │   ├── __init__.py
│   │   └── app.py            ← Click CLI entry point
│   ├── core/
│   │   ├── __init__.py
│   │   ├── dataset.py        ← Dataset operations (commit, checkout, diff)
│   │   ├── registry.py       ← Top-level registry managing all datasets
│   │   └── version.py        ← Version data model
│   ├── storage/
│   │   ├── __init__.py
│   │   └── local.py          ← Local filesystem storage backend
│   └── utils/
│       ├── __init__.py
│       ├── hashing.py        ← SHA-256 file/directory hashing
│       └── logging.py        ← Logging configuration
├── tests/
│   ├── __init__.py
│   └── test_core.py          ← Pytest unit tests
├── examples/
│   └── quickstart.py         ← End-to-end Python API demo
├── pyproject.toml
├── requirements.txt
└── README.md
```

---

##  Setup in VS Code (Step-by-Step)

### Step 1 — Open the project folder

1. Launch **VS Code**.
2. **File → Open Folder** → select the `mlvault/` directory.
3. VS Code will load the workspace.

### Step 2 — Create a virtual environment

Open the integrated terminal:

- **View → Terminal** (or `` Ctrl+` ``).

```bash
# Create the virtual environment
python -m venv .venv
```

Activate it:

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

> **VS Code tip:** When prompted *"We noticed a new environment…"*, click
> **Yes** to use `.venv` as the workspace interpreter. Or press
> **Ctrl+Shift+P → Python: Select Interpreter → .venv**.

### Step 3 — Install dependencies

```bash
pip install -e ".[dev]"
# OR using requirements.txt:
pip install -r requirements.txt
pip install -e .
```

### Step 4 — Verify the install

```bash
mlvault --version
# mlvault, version 1.0.0
```

---

##  CLI Quick Reference

All commands accept an optional `--vault` flag to point at a custom vault
directory. The default vault is `~/.mlvault`.

### Initialise a vault

```bash
mlvault init
mlvault init --vault ./my_project_vault
```

### Commit a dataset snapshot

```bash
# Single file
mlvault commit my_dataset ./data/train.csv --tag v1.0 --message "Initial dataset" --author alice

# Directory of files
mlvault commit my_dataset ./data/processed/ --tag v2.0 --message "Cleaned + normalised"

# With extra JSON metadata
mlvault commit my_dataset ./data/train.csv --tag v1.1 \
  --metadata '{"rows": 5000, "source": "kaggle", "split": "train"}'
```

### View version history

```bash
mlvault history my_dataset
```

### Show detailed info about a version

```bash
mlvault info my_dataset v1.0
mlvault info my_dataset ab12cd34      # short ID also works
```

### Compare two versions

```bash
mlvault diff my_dataset v1.0 v2.0
```

### Restore a snapshot

```bash
mlvault checkout my_dataset v1.0 ./restored_data/
mlvault checkout my_dataset ab12cd34 ./restored_data/
```

### List all datasets

```bash
mlvault datasets
```

### Delete a version

```bash
mlvault delete my_dataset --tag v1.0
mlvault delete my_dataset --tag v1.0 --yes     # skip confirmation
```

### Delete an entire dataset

```bash
mlvault delete my_dataset --all
```

---

##  Python API

```python
from mlvault.core.registry import Registry

# Open (or create) a vault
registry = Registry()                       # default: ~/.mlvault
registry = Registry("/path/to/my_vault")    # custom path

# Get a dataset handle
ds = registry.dataset("my_dataset")

# ── Commit ──────────────────────────────────────────────────────────
version = ds.commit(
    data_path="./data/train.csv",
    tag="v1.0",
    message="Initial training data",
    author="alice",
    metadata={"rows": 5000, "source": "kaggle"},
)
print(version.short_id, version.tag)

# ── History ─────────────────────────────────────────────────────────
for v in ds.history():
    print(v.short_id, v.tag, v.created_at)

# ── Checkout ────────────────────────────────────────────────────────
ds.checkout("v1.0", "./restored/")

# ── Diff ────────────────────────────────────────────────────────────
diff = ds.diff("v1.0", "v2.0")
print(diff["added"], diff["modified"], diff["removed"])

# ── Delete ──────────────────────────────────────────────────────────
ds.delete_version("v1.0")
registry.delete_dataset("my_dataset")
```

---

##  Running Tests

```bash
# Run all tests
pytest

# With coverage report
pytest --cov=mlvault --cov-report=term-missing

# Run a single test file
pytest tests/test_core.py -v
```

> **VS Code tip:** Install the **Python** extension (ms-python.python), then
> open the **Testing** panel (beaker icon in the Activity Bar) and click
> **Configure Python Tests → pytest → tests/**. You can then run or debug
> individual tests with a single click.

---

##  Example Workflow

```bash
# 1. Initialise
mlvault init --vault ./vault

# 2. First data version
mlvault commit iris --vault ./vault \
  ./data/raw/iris.csv --tag v1.0 --message "Raw Iris dataset" --author alice

# 3. After cleaning
mlvault commit iris --vault ./vault \
  ./data/clean/iris_clean.csv --tag v1.1 --message "Removed duplicates" --author alice

# 4. After feature engineering
mlvault commit iris --vault ./vault \
  ./data/features/ --tag v2.0 --message "Added polynomial features" --author bob

# 5. Review history
mlvault history iris --vault ./vault

# 6. Compare cleaning vs features
mlvault diff iris --vault ./vault v1.1 v2.0

# 7. Restore the clean version for training
mlvault checkout iris --vault ./vault v1.1 ./model_input/

# 8. List datasets
mlvault datasets --vault ./vault
```

---

##  Vault Storage Layout

```
~/.mlvault/
└── datasets/
    └── my_dataset/
        └── versions/
            └── <uuid>/
                ├── meta.json   ← version metadata (tag, hash, files, …)
                └── data/       ← exact snapshot of committed files
```

---

## Dependencies

| Package | Purpose |
|---------|---------|
| `click` | CLI framework |
| `rich`  | Terminal formatting & tables |

No external database or cloud service required — everything is stored locally.

---

## Roadmap Ideas

- Remote storage backends (S3, GCS, Azure Blob)
- Dataset lineage graph visualisation
- Integration with MLflow / DVC
- Compression of stored snapshots
- `mlvault push` / `mlvault pull` for team sharing
