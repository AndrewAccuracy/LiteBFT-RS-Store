from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ViewChange:
    replica_id: str
    old_view: int
    new_view: int
    reason: str


class ViewManager:
    def __init__(self, replica_ids: list[str]) -> None:
        self.replica_ids = replica_ids
        self.current_view = 0

    def current_leader(self) -> str:
        return self.replica_ids[self.current_view % len(self.replica_ids)]

    def advance(self, reason: str) -> ViewChange:
        old_view = self.current_view
        self.current_view += 1
        return ViewChange(
            replica_id=self.current_leader(),
            old_view=old_view,
            new_view=self.current_view,
            reason=reason,
        )
