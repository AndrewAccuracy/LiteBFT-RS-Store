from __future__ import annotations

import json
from pathlib import Path

from litebft_rs_store.metadata.descriptor import FileDescriptor


class JsonMetadataRepository:
    def __init__(self, root_dir: str | Path) -> None:
        self.root_dir = Path(root_dir)
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.root_dir / "metadata_state.json"

    def load(self) -> dict[str, FileDescriptor]:
        if not self.path.exists():
            return {}
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        return {
            file_id: FileDescriptor.from_dict(descriptor)
            for file_id, descriptor in raw.items()
        }

    def save(self, descriptors: dict[str, FileDescriptor]) -> None:
        serializable = {
            file_id: descriptor.to_dict()
            for file_id, descriptor in descriptors.items()
        }
        self.path.write_text(
            json.dumps(serializable, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )
