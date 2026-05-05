from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ConsensusModelResult:
    protocol: str
    node_count: int
    fault_tolerance: int
    payload_bytes: int
    batch_size: int
    phases: int
    message_count: int
    message_bytes: int
    estimated_network_delay_ms: float


def model_hfin_meta(node_count: int, fault_tolerance: int, payload_bytes: int, batch_size: int) -> ConsensusModelResult:
    proposal_messages = max(node_count - 1, 0)
    vote_messages = node_count
    certificate_messages = node_count
    message_count = proposal_messages + vote_messages + certificate_messages
    message_bytes = proposal_messages * payload_bytes + vote_messages * 128 + certificate_messages * 160
    return ConsensusModelResult(
        protocol="H-FIN-Meta",
        node_count=node_count,
        fault_tolerance=fault_tolerance,
        payload_bytes=payload_bytes,
        batch_size=batch_size,
        phases=2,
        message_count=message_count,
        message_bytes=message_bytes,
        estimated_network_delay_ms=2.0 * batch_size,
    )


def model_pbft(node_count: int, fault_tolerance: int, payload_bytes: int, batch_size: int) -> ConsensusModelResult:
    proposal_messages = max(node_count - 1, 0)
    prepare_messages = node_count * max(node_count - 1, 0)
    commit_messages = node_count * max(node_count - 1, 0)
    reply_messages = 1
    message_count = proposal_messages + prepare_messages + commit_messages + reply_messages
    message_bytes = (
        proposal_messages * payload_bytes
        + prepare_messages * 128
        + commit_messages * 128
        + reply_messages * 160
    )
    return ConsensusModelResult(
        protocol="PBFT-Baseline",
        node_count=node_count,
        fault_tolerance=fault_tolerance,
        payload_bytes=payload_bytes,
        batch_size=batch_size,
        phases=3,
        message_count=message_count,
        message_bytes=message_bytes,
        estimated_network_delay_ms=3.0 * batch_size,
    )


@dataclass
class StorageModelResult:
    scheme: str
    file_size_bytes: int
    total_stored_bytes: int
    overhead_ratio: float
    tolerance: int


def model_rs_storage(file_size_bytes: int, data_shards: int = 6, parity_shards: int = 4) -> StorageModelResult:
    ratio = float(data_shards + parity_shards) / float(data_shards)
    return StorageModelResult(
        scheme=f"RS({data_shards},{parity_shards})",
        file_size_bytes=file_size_bytes,
        total_stored_bytes=int(file_size_bytes * ratio),
        overhead_ratio=ratio,
        tolerance=parity_shards,
    )


def model_replication_storage(file_size_bytes: int, replica_count: int = 3) -> StorageModelResult:
    return StorageModelResult(
        scheme=f"{replica_count}-Replica",
        file_size_bytes=file_size_bytes,
        total_stored_bytes=file_size_bytes * replica_count,
        overhead_ratio=float(replica_count),
        tolerance=replica_count - 1,
    )
