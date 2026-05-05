from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Callable

from litebft_rs_store.bft_core.message import CommitCertificate, Proposal, Vote
from litebft_rs_store.bft_core.view_change import ViewManager


@dataclass
class ProtocolMetrics:
    protocol_name: str
    path: str
    phases: int
    message_count: int
    message_bytes: int
    quorum_size: int
    replica_count: int


@dataclass
class ProtocolResult:
    proposal: Proposal
    votes: list[Vote]
    certificate: CommitCertificate
    path: str
    metrics: ProtocolMetrics


class HFinMetaProtocol:
    """In-process H-FIN-Meta driver for metadata consensus."""

    def __init__(self, replica_ids: list[str], fault_tolerance: int) -> None:
        if len(replica_ids) < 3 * fault_tolerance + 1:
            raise ValueError("replica count does not satisfy n >= 3f + 1")
        self.replica_ids = replica_ids
        self.fault_tolerance = fault_tolerance
        self.view_manager = ViewManager(replica_ids)
        self.sequence = 0

    @property
    def quorum_size(self) -> int:
        return 2 * self.fault_tolerance + 1

    def _collect_votes(
        self,
        proposal: Proposal,
        validator: Callable[[str, Proposal], bool],
    ) -> list[Vote]:
        votes: list[Vote] = []
        for replica_id in self.replica_ids:
            accepted = validator(replica_id, proposal)
            if accepted:
                votes.append(
                    Vote(
                        replica_id=replica_id,
                        view=proposal.view,
                        sequence=proposal.sequence,
                        payload_digest=proposal.payload_digest,
                    )
                )
        return votes

    def _estimate_metrics(self, proposal: Proposal, path: str) -> ProtocolMetrics:
        payload_bytes = len(proposal.payload.encode("utf-8"))
        proposal_messages = max(len(self.replica_ids) - 1, 0)
        vote_messages = len(self.replica_ids)
        certificate_messages = len(self.replica_ids)
        message_count = proposal_messages + vote_messages + certificate_messages
        phases = 2 if path == "fast" else 3
        if path == "safe":
            message_count += len(self.replica_ids) * (len(self.replica_ids) - 1)
        vote_bytes = sum(
            len(
                json.dumps(
                    {
                        "replica_id": replica_id,
                        "view": proposal.view,
                        "sequence": proposal.sequence,
                        "payload_digest": proposal.payload_digest,
                    },
                    sort_keys=True,
                ).encode("utf-8")
            )
            for replica_id in self.replica_ids
        )
        certificate_payload = json.dumps(
            {
                "view": proposal.view,
                "sequence": proposal.sequence,
                "payload_digest": proposal.payload_digest,
                "quorum_size": self.quorum_size,
            },
            sort_keys=True,
        ).encode("utf-8")
        message_bytes = proposal_messages * payload_bytes + vote_bytes + certificate_messages * len(certificate_payload)
        if path == "safe":
            message_bytes += len(self.replica_ids) * (len(self.replica_ids) - 1) * len(certificate_payload)
        return ProtocolMetrics(
            protocol_name="H-FIN-Meta",
            path=path,
            phases=phases,
            message_count=message_count,
            message_bytes=message_bytes,
            quorum_size=self.quorum_size,
            replica_count=len(self.replica_ids),
        )

    def fast_path_commit(
        self,
        payload: str,
        validator: Callable[[str, Proposal], bool],
    ) -> ProtocolResult:
        leader = self.view_manager.current_leader()
        proposal = Proposal(
            view=self.view_manager.current_view,
            sequence=self.sequence,
            leader_id=leader,
            payload=payload,
        )
        votes = self._collect_votes(proposal, validator)
        if len(votes) < self.quorum_size:
            raise TimeoutError("fast path quorum not reached")
        cert = CommitCertificate.from_votes(votes[: self.quorum_size])
        self.sequence += 1
        return ProtocolResult(
            proposal=proposal,
            votes=votes,
            certificate=cert,
            path="fast",
            metrics=self._estimate_metrics(proposal, "fast"),
        )

    def safe_path_commit(
        self,
        payload: str,
        validator: Callable[[str, Proposal], bool],
    ) -> ProtocolResult:
        change = self.view_manager.advance("fast path failed")
        proposal = Proposal(
            view=change.new_view,
            sequence=self.sequence,
            leader_id=self.view_manager.current_leader(),
            payload=payload,
        )
        votes = self._collect_votes(proposal, validator)
        if len(votes) < self.quorum_size:
            raise TimeoutError("safe path quorum not reached")
        cert = CommitCertificate.from_votes(votes[: self.quorum_size])
        self.sequence += 1
        return ProtocolResult(
            proposal=proposal,
            votes=votes,
            certificate=cert,
            path="safe",
            metrics=self._estimate_metrics(proposal, "safe"),
        )

    def commit(
        self,
        payload: str,
        validator: Callable[[str, Proposal], bool],
    ) -> ProtocolResult:
        try:
            return self.fast_path_commit(payload, validator)
        except TimeoutError:
            return self.safe_path_commit(payload, validator)
