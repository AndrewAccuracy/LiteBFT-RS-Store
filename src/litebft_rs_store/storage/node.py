from __future__ import annotations

from dataclasses import dataclass

from litebft_rs_store.coding.merkle import hash_bytes
from litebft_rs_store.storage.shard_store import ShardRecord, ShardStore


@dataclass
class StorageProof:
    node_id: str
    stripe_index: int
    shard_index: int
    shard_hash: str
    state: str


class StorageNode:
    def __init__(self, node_id: str, root_dir: str | None = None) -> None:
        self.node_id = node_id
        self.store = ShardStore(root_dir=root_dir)
        self.active = True

    def write_pending(
        self,
        file_id: str,
        version: int,
        stripe_index: int,
        shard_index: int,
        payload: bytes,
    ) -> StorageProof:
        shard_hash = hash_bytes(payload)
        self.store.put(
            ShardRecord(
                file_id=file_id,
                version=version,
                stripe_index=stripe_index,
                shard_index=shard_index,
                payload=payload,
                shard_hash=shard_hash,
                state="pending",
            )
        )
        return StorageProof(
            node_id=self.node_id,
            stripe_index=stripe_index,
            shard_index=shard_index,
            shard_hash=shard_hash,
            state="pending",
        )

    def read_committed(
        self,
        file_id: str,
        version: int,
        stripe_index: int,
        shard_index: int,
    ) -> bytes | None:
        if not self.active:
            return None
        record = self.store.get(file_id, version, stripe_index, shard_index)
        if record is None or record.state != "committed":
            return None
        if hash_bytes(record.payload) != record.shard_hash:
            return None
        return record.payload

    def commit_version(self, file_id: str, version: int) -> None:
        self.store.mark_committed(file_id, version)

    def delete_version(self, file_id: str, version: int) -> None:
        self.store.delete_version(file_id, version)

    def clone_version(self, file_id: str, source_version: int, target_version: int) -> None:
        self.store.clone_version(file_id, source_version, target_version)

    def shard_count(self) -> int:
        return len(self.store.all_records())
