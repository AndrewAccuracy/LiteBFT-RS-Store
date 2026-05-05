from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
from typing import Iterable


def digest_payload(payload: str) -> str:
    return sha256(payload.encode("utf-8")).hexdigest()


@dataclass
class Proposal:
    view: int
    sequence: int
    leader_id: str
    payload: str
    payload_digest: str = field(init=False)

    def __post_init__(self) -> None:
        self.payload_digest = digest_payload(self.payload)


@dataclass
class Vote:
    replica_id: str
    view: int
    sequence: int
    payload_digest: str
    accepted: bool = True


@dataclass
class CommitCertificate:
    view: int
    sequence: int
    payload_digest: str
    voters: tuple[str, ...]

    @property
    def quorum_size(self) -> int:
        return len(self.voters)

    @classmethod
    def from_votes(cls, votes: Iterable[Vote]) -> "CommitCertificate":
        ordered = tuple(sorted(v.replica_id for v in votes if v.accepted))
        votes = tuple(votes)
        if not votes:
            raise ValueError("cannot build a certificate from zero votes")
        first = votes[0]
        return cls(
            view=first.view,
            sequence=first.sequence,
            payload_digest=first.payload_digest,
            voters=ordered,
        )
