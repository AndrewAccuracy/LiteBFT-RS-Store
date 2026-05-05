from __future__ import annotations

from litebft_rs_store.coding.merkle import hash_bytes
from litebft_rs_store.coding.rs_codec import RSCodec
from litebft_rs_store.metadata.descriptor import FileDescriptor
from litebft_rs_store.storage.node import StorageNode


class RepairEngine:
    def __init__(self, codec: RSCodec) -> None:
        self.codec = codec

    def repair_shard(
        self,
        descriptor: FileDescriptor,
        nodes: dict[str, StorageNode],
        stripe_index: int,
        shard_index: int,
        target_node_id: str,
    ) -> str:
        stripe_descriptor = descriptor.stripe_descriptors[stripe_index]
        shards: list[bytes | None] = [None] * self.codec.total_shards
        for placement in descriptor.placement_table:
            if placement.stripe_index != stripe_index:
                continue
            payload = nodes[placement.node_id].read_committed(
                descriptor.file_id,
                descriptor.version,
                stripe_index,
                placement.shard_index,
            )
            shards[placement.shard_index] = payload
        original = self.codec.decode(shards, stripe_descriptor.size)
        rebuilt = self.codec.encode(original).shards[shard_index]
        nodes[target_node_id].write_pending(
            descriptor.file_id,
            descriptor.version,
            stripe_index,
            shard_index,
            rebuilt,
        )
        nodes[target_node_id].commit_version(descriptor.file_id, descriptor.version)
        return hash_bytes(rebuilt)

