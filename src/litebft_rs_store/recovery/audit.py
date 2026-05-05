from __future__ import annotations

from dataclasses import dataclass

from litebft_rs_store.metadata.descriptor import FileDescriptor
from litebft_rs_store.storage.node import StorageNode


@dataclass
class AuditIssue:
    stripe_index: int
    shard_index: int
    node_id: str
    reason: str


class Auditor:
    def audit_descriptor(
        self,
        descriptor: FileDescriptor,
        nodes: dict[str, StorageNode],
    ) -> list[AuditIssue]:
        issues: list[AuditIssue] = []
        placement_by_key = {
            (entry.stripe_index, entry.shard_index): entry
            for entry in descriptor.placement_table
        }
        for key, entry in placement_by_key.items():
            node = nodes[entry.node_id]
            payload = node.read_committed(
                descriptor.file_id,
                descriptor.version,
                key[0],
                key[1],
            )
            if payload is None:
                issues.append(
                    AuditIssue(
                        stripe_index=key[0],
                        shard_index=key[1],
                        node_id=entry.node_id,
                        reason="missing_or_invalid_shard",
                    )
                )
        return issues
