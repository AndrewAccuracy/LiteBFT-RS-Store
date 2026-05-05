from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ShardRecord:
    file_id: str
    version: int
    stripe_index: int
    shard_index: int
    payload: bytes
    shard_hash: str
    state: str


class ShardStore:
    def __init__(self, root_dir: str | Path | None = None) -> None:
        self._records: dict[tuple[str, int, int, int], ShardRecord] = {}
        self.root_dir = Path(root_dir) if root_dir is not None else None
        if self.root_dir is not None:
            self.root_dir.mkdir(parents=True, exist_ok=True)
            self._load_existing()

    def _index_path(self) -> Path | None:
        if self.root_dir is None:
            return None
        return self.root_dir / "index.json"

    def _shard_path(self, file_id: str, version: int, stripe_index: int, shard_index: int) -> Path | None:
        if self.root_dir is None:
            return None
        return self.root_dir / file_id / f"v{version}" / f"stripe-{stripe_index}" / f"shard-{shard_index}.bin"

    def _persist(self) -> None:
        index_path = self._index_path()
        if index_path is None:
            return
        payload = []
        for record in self._records.values():
            shard_path = self._shard_path(
                record.file_id,
                record.version,
                record.stripe_index,
                record.shard_index,
            )
            if shard_path is None:
                continue
            shard_path.parent.mkdir(parents=True, exist_ok=True)
            shard_path.write_bytes(record.payload)
            payload.append(
                {
                    "file_id": record.file_id,
                    "version": record.version,
                    "stripe_index": record.stripe_index,
                    "shard_index": record.shard_index,
                    "shard_hash": record.shard_hash,
                    "state": record.state,
                    "path": str(shard_path.relative_to(self.root_dir)),
                }
            )
        index_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )

    def _load_existing(self) -> None:
        index_path = self._index_path()
        if index_path is None or not index_path.exists():
            return
        entries = json.loads(index_path.read_text(encoding="utf-8"))
        for entry in entries:
            shard_path = self.root_dir / entry["path"]
            self._records[
                (
                    entry["file_id"],
                    entry["version"],
                    entry["stripe_index"],
                    entry["shard_index"],
                )
            ] = ShardRecord(
                file_id=entry["file_id"],
                version=entry["version"],
                stripe_index=entry["stripe_index"],
                shard_index=entry["shard_index"],
                payload=shard_path.read_bytes(),
                shard_hash=entry["shard_hash"],
                state=entry["state"],
            )

    def put(self, record: ShardRecord) -> None:
        key = (record.file_id, record.version, record.stripe_index, record.shard_index)
        self._records[key] = record
        self._persist()

    def get(self, file_id: str, version: int, stripe_index: int, shard_index: int) -> ShardRecord | None:
        return self._records.get((file_id, version, stripe_index, shard_index))

    def mark_committed(self, file_id: str, version: int) -> None:
        for record in self._records.values():
            if record.file_id == file_id and record.version == version:
                record.state = "committed"
        self._persist()

    def delete_version(self, file_id: str, version: int) -> None:
        keys = [
            key
            for key, record in self._records.items()
            if record.file_id == file_id and record.version == version
        ]
        for key in keys:
            self._records.pop(key, None)
        self._persist()

    def clone_version(self, file_id: str, source_version: int, target_version: int) -> None:
        copies = [
            record
            for record in self._records.values()
            if record.file_id == file_id and record.version == source_version
        ]
        for record in copies:
            self.put(
                ShardRecord(
                    file_id=record.file_id,
                    version=target_version,
                    stripe_index=record.stripe_index,
                    shard_index=record.shard_index,
                    payload=record.payload,
                    shard_hash=record.shard_hash,
                    state=record.state,
                )
            )

    def all_records(self) -> list[ShardRecord]:
        return list(self._records.values())
