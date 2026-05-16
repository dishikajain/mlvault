"""
Version model for dataset snapshots.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any


@dataclass
class Version:
    """Represents a single versioned snapshot of a dataset."""

    version_id: str
    dataset_name: str
    tag: str
    created_at: str
    file_hash: str
    size_bytes: int
    num_files: int
    message: str = ""
    author: str = "unknown"
    parent_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    files: List[Dict[str, str]] = field(default_factory=list)

    # ------------------------------------------------------------------ #
    #  Factories                                                           #
    # ------------------------------------------------------------------ #

    @classmethod
    def create(
        cls,
        dataset_name: str,
        tag: str,
        file_hash: str,
        size_bytes: int,
        num_files: int,
        message: str = "",
        author: str = "unknown",
        parent_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        files: Optional[List[Dict[str, str]]] = None,
    ) -> "Version":
        """Factory — generates a unique version_id and UTC timestamp."""
        import uuid

        return cls(
            version_id=str(uuid.uuid4()),
            dataset_name=dataset_name,
            tag=tag,
            created_at=datetime.now(timezone.utc).isoformat(),
            file_hash=file_hash,
            size_bytes=size_bytes,
            num_files=num_files,
            message=message,
            author=author,
            parent_id=parent_id,
            metadata=metadata or {},
            files=files or [],
        )

    # ------------------------------------------------------------------ #
    #  Serialisation                                                       #
    # ------------------------------------------------------------------ #

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Version":
        return cls(**data)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)

    @classmethod
    def from_json(cls, json_str: str) -> "Version":
        return cls.from_dict(json.loads(json_str))

    # ------------------------------------------------------------------ #
    #  Helpers                                                             #
    # ------------------------------------------------------------------ #

    @property
    def short_id(self) -> str:
        return self.version_id[:8]

    @property
    def size_human(self) -> str:
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if self.size_bytes < 1024:
                return f"{self.size_bytes:.1f} {unit}"
            self.size_bytes /= 1024
        return f"{self.size_bytes:.1f} PB"

    def __repr__(self) -> str:
        return (
            f"Version(id={self.short_id}, dataset={self.dataset_name}, "
            f"tag={self.tag}, created={self.created_at[:10]})"
        )
