from __future__ import annotations

import json
import time
import uuid
from dataclasses import replace
from pathlib import Path

from litebft_rs_store.bft_core.protocol import HFinMetaProtocol
from litebft_rs_store.coding.merkle import hash_bytes, merkle_root_from_hashes
from litebft_rs_store.coding.rs_codec import RSCodec
from litebft_rs_store.metadata.descriptor import FileDescriptor, PlacementEntry, StripeDescriptor
from litebft_rs_store.metadata.state_machine import MetadataStateMachine
from litebft_rs_store.persistence.filesystem import JsonMetadataRepository
from litebft_rs_store.recovery.audit import Auditor
from litebft_rs_store.recovery.repair import RepairEngine
from litebft_rs_store.storage.node import StorageNode


class GatewayService:
    def __init__(
        self,
        nodes: list[StorageNode],
        state_machine: MetadataStateMachine,
        protocol: HFinMetaProtocol,
        codec: RSCodec,
        stripe_size: int = 1024 * 1024,
    ) -> None:
        self.nodes = {node.node_id: node for node in nodes}
        self.node_order = [node.node_id for node in nodes]
        self.state_machine = state_machine
        self.protocol = protocol
        self.codec = codec
        self.stripe_size = stripe_size
        self.auditor = Auditor()
        self.repair_engine = RepairEngine(codec)
        self.last_protocol_result = None

    def _validator(self, _: str, proposal: object) -> bool:
        return bool(proposal.payload)

    def upload_bytes(self, payload: bytes, owner: str, file_id: str | None = None) -> FileDescriptor:
        file_id = file_id or str(uuid.uuid4())
        previous = self.state_machine.latest(file_id)
        version = 1 if previous is None else previous.version + 1
        stripes = [payload[index : index + self.stripe_size] for index in range(0, len(payload), self.stripe_size)]
        if not stripes:
            stripes = [b""]

        placement_table: list[PlacementEntry] = []
        stripe_descriptors: list[StripeDescriptor] = []
        global_hashes: list[str] = []

        for stripe_index, stripe in enumerate(stripes):
            encoded = self.codec.encode(stripe)
            shard_hashes = [hash_bytes(shard) for shard in encoded.shards]
            stripe_root = merkle_root_from_hashes(shard_hashes)
            stripe_descriptors.append(
                StripeDescriptor(
                    stripe_index=stripe_index,
                    shard_hashes=shard_hashes,
                    merkle_root=stripe_root,
                    size=len(stripe),
                )
            )
            global_hashes.extend(shard_hashes)
            for shard_index, shard in enumerate(encoded.shards):
                node_id = self.node_order[shard_index % len(self.node_order)]
                node = self.nodes[node_id]
                proof = node.write_pending(file_id, version, stripe_index, shard_index, shard)
                placement_table.append(
                    PlacementEntry(
                        stripe_index=stripe_index,
                        shard_index=shard_index,
                        node_id=node_id,
                        shard_hash=proof.shard_hash,
                    )
                )

        descriptor = FileDescriptor(
            file_id=file_id,
            version=version,
            owner=owner,
            file_size=len(payload),
            stripe_size=self.stripe_size,
            rs_parameter=f"RS({self.codec.data_shards},{self.codec.parity_shards})",
            shard_hashes=global_hashes,
            merkle_root=merkle_root_from_hashes(global_hashes),
            placement_table=placement_table,
            timestamp=time.time(),
            state="pending",
            stripe_descriptors=stripe_descriptors,
        )
        result = self.protocol.commit(json.dumps(descriptor.to_dict(), sort_keys=True), self._validator)
        self.last_protocol_result = result
        committed = self.state_machine.apply_commit(descriptor, list(result.certificate.voters))
        for node in self.nodes.values():
            node.commit_version(file_id, version)
        return committed

    def download_bytes(self, file_id: str) -> bytes:
        descriptor = self.state_machine.latest(file_id)
        if descriptor is None:
            raise FileNotFoundError(file_id)
        recovered: list[bytes] = []
        for stripe_descriptor in descriptor.stripe_descriptors:
            shards: list[bytes | None] = [None] * self.codec.total_shards
            for placement in descriptor.placement_table:
                if placement.stripe_index != stripe_descriptor.stripe_index:
                    continue
                payload = self.nodes[placement.node_id].read_committed(
                    descriptor.file_id,
                    descriptor.version,
                    placement.stripe_index,
                    placement.shard_index,
                )
                if payload is not None and hash_bytes(payload) == placement.shard_hash:
                    shards[placement.shard_index] = payload
            recovered.append(self.codec.decode(shards, stripe_descriptor.size))
        return b"".join(recovered)

    def audit(self, file_id: str) -> list[tuple[int, int, str, str]]:
        descriptor = self.state_machine.latest(file_id)
        if descriptor is None:
            raise FileNotFoundError(file_id)
        issues = self.auditor.audit_descriptor(descriptor, self.nodes)
        return [(issue.stripe_index, issue.shard_index, issue.node_id, issue.reason) for issue in issues]

    def repair(self, file_id: str) -> FileDescriptor:
        descriptor = self.state_machine.latest(file_id)
        if descriptor is None:
            raise FileNotFoundError(file_id)
        new_version = descriptor.version + 1
        for node in self.nodes.values():
            node.clone_version(file_id, descriptor.version, new_version)
        updated = replace(descriptor, version=new_version, timestamp=time.time())
        for stripe_index, shard_index, node_id, _ in self.audit(file_id):
            new_hash = self.repair_engine.repair_shard(
                descriptor=updated,
                nodes=self.nodes,
                stripe_index=stripe_index,
                shard_index=shard_index,
                target_node_id=node_id,
            )
            new_placement_table = []
            for entry in updated.placement_table:
                if (
                    entry.stripe_index == stripe_index
                    and entry.shard_index == shard_index
                    and entry.node_id == node_id
                ):
                    new_placement_table.append(
                        PlacementEntry(
                            stripe_index=entry.stripe_index,
                            shard_index=entry.shard_index,
                            node_id=entry.node_id,
                            shard_hash=new_hash,
                        )
                    )
                else:
                    new_placement_table.append(entry)
            updated = replace(updated, placement_table=new_placement_table, timestamp=time.time())
        committed = self.state_machine.apply_commit(updated, updated.commit_voters)
        for node in self.nodes.values():
            node.commit_version(file_id, committed.version)
        return committed

    def list_files(self) -> list[dict[str, object]]:
        return [
            {
                "file_id": descriptor.file_id,
                "version": descriptor.version,
                "owner": descriptor.owner,
                "file_size": descriptor.file_size,
                "state": descriptor.state,
                "timestamp": descriptor.timestamp,
            }
            for descriptor in sorted(
                self.state_machine.all_descriptors(),
                key=lambda item: (item.timestamp, item.file_id),
            )
        ]

    def get_descriptor(self, file_id: str) -> FileDescriptor:
        descriptor = self.state_machine.latest(file_id)
        if descriptor is None:
            raise FileNotFoundError(file_id)
        return descriptor

    def set_node_active(self, node_id: str, active: bool) -> dict[str, object]:
        if node_id not in self.nodes:
            raise KeyError(node_id)
        self.nodes[node_id].active = active
        return {
            "node_id": node_id,
            "active": self.nodes[node_id].active,
            "shard_count": self.nodes[node_id].shard_count(),
        }

    def cluster_status(self) -> dict[str, object]:
        latest_metrics = None
        if self.last_protocol_result is not None:
            latest_metrics = {
                "protocol_name": self.last_protocol_result.metrics.protocol_name,
                "path": self.last_protocol_result.metrics.path,
                "phases": self.last_protocol_result.metrics.phases,
                "message_count": self.last_protocol_result.metrics.message_count,
                "message_bytes": self.last_protocol_result.metrics.message_bytes,
                "quorum_size": self.last_protocol_result.metrics.quorum_size,
            }
        return {
            "node_count": len(self.nodes),
            "fault_tolerance": self.protocol.fault_tolerance,
            "quorum_size": self.protocol.quorum_size,
            "stripe_size": self.stripe_size,
            "rs": {
                "data_shards": self.codec.data_shards,
                "parity_shards": self.codec.parity_shards,
                "total_shards": self.codec.total_shards,
            },
            "files": len(self.state_machine.all_descriptors()),
            "nodes": [
                {
                    "node_id": node.node_id,
                    "active": node.active,
                    "shard_count": node.shard_count(),
                }
                for node in self.nodes.values()
            ],
            "latest_protocol_metrics": latest_metrics,
        }


def build_gateway(
    node_count: int = 10,
    fault_tolerance: int | None = None,
    stripe_size: int = 1024 * 1024,
    data_dir: str | None = None,
) -> GatewayService:
    resolved_fault_tolerance = fault_tolerance if fault_tolerance is not None else (node_count - 1) // 3
    node_ids = [f"node-{index}" for index in range(node_count)]
    root_path = Path(data_dir) if data_dir is not None else None
    metadata_repository = None
    if root_path is not None:
        root_path.mkdir(parents=True, exist_ok=True)
        metadata_repository = JsonMetadataRepository(root_path / "metadata")
    nodes = [
        StorageNode(
            node_id,
            root_dir=str(root_path / "nodes" / node_id) if root_path is not None else None,
        )
        for node_id in node_ids
    ]
    return GatewayService(
        nodes=nodes,
        state_machine=MetadataStateMachine(repository=metadata_repository),
        protocol=HFinMetaProtocol(replica_ids=node_ids, fault_tolerance=resolved_fault_tolerance),
        codec=RSCodec(),
        stripe_size=stripe_size,
    )
