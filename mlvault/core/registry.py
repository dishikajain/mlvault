"""
Registry — the top-level entry point for MLVault.
Manages multiple named datasets backed by a storage layer.
"""
from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from ..storage.local import LocalStorage
from ..utils.logging import get_logger
from .dataset import Dataset
from .version import Version

logger = get_logger(__name__)

_DEFAULT_ROOT = Path.home() / ".mlvault"


class Registry:
    """
    The main MLVault registry.

    Usage::

        registry = Registry()                        # default ~/.mlvault
        registry = Registry("/path/to/vault")        # custom root

        ds = registry.dataset("my_dataset")
        version = ds.commit("./data/train.csv", tag="v1", message="Initial commit")
    """

    def __init__(self, root: Optional[str] = None):
        root_path = Path(root) if root else _DEFAULT_ROOT
        self.storage = LocalStorage(root_path)
        logger.info("MLVault registry at %s", root_path)

    # ------------------------------------------------------------------ #
    #  Dataset access                                                      #
    # ------------------------------------------------------------------ #

    def dataset(self, name: str) -> Dataset:
        """Return a :class:`Dataset` handle (creates it on first use)."""
        self.storage.init_dataset(name)
        return Dataset(name, self.storage)

    def list_datasets(self) -> List[str]:
        """Return the names of all datasets stored in this registry."""
        return self.storage.list_datasets()

    def delete_dataset(self, name: str) -> None:
        """Permanently remove *all* versions of a dataset."""
        self.storage.delete_dataset(name)
        logger.info("Deleted dataset '%s'", name)

    # ------------------------------------------------------------------ #
    #  Convenience pass-throughs                                          #
    # ------------------------------------------------------------------ #

    def commit(
        self,
        dataset_name: str,
        data_path: str,
        tag: str,
        message: str = "",
        author: str = "unknown",
        metadata=None,
    ) -> Version:
        return self.dataset(dataset_name).commit(
            data_path, tag, message, author, metadata
        )

    def checkout(self, dataset_name: str, tag_or_id: str, dest_path: str) -> Version:
        return self.dataset(dataset_name).checkout(tag_or_id, dest_path)

    def history(self, dataset_name: str):
        return self.dataset(dataset_name).history()

    def diff(self, dataset_name: str, tag_a: str, tag_b: str):
        return self.dataset(dataset_name).diff(tag_a, tag_b)

    