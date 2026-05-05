from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class PlacementEntry:
    stripe_index: int
    shard_index: int
    node_id: str
    shard_hash: str


@dataclass
class StripeDescriptor:
    stripe_index: int
    shard_hashes: list[str]
    merkle_root: str
    size: int


@dataclass
class FileDescriptor:
    file_id: str
    version: int
    owner: str
    file_size: int
    stripe_size: int
    rs_parameter: str
    shard_hashes: list[str]
    merkle_root: str
    placement_table: list[PlacementEntry]
    timestamp: float
    state: str
    stripe_descriptors: list[StripeDescriptor] = field(default_factory=list)
    commit_voters: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "FileDescriptor":
        placement_table = [
            PlacementEntry(**entry)
            for entry in payload.get("placement_table", [])
        ]
        stripe_descriptors = [
            StripeDescriptor(**entry)
            for entry in payload.get("stripe_descriptors", [])
        ]
        return cls(
            file_id=payload["file_id"],
            version=payload["version"],
            owner=payload["owner"],
            file_size=payload["file_size"],
            stripe_size=payload["stripe_size"],
            rs_parameter=payload["rs_parameter"],
            shard_hashes=list(payload.get("shard_hashes", [])),
            merkle_root=payload["merkle_root"],
            placement_table=placement_table,
            timestamp=payload["timestamp"],
            state=payload["state"],
            stripe_descriptors=stripe_descriptors,
            commit_voters=list(payload.get("commit_voters", [])),
        )
