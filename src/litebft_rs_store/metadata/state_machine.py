from __future__ import annotations

from dataclasses import replace

from litebft_rs_store.metadata.descriptor import FileDescriptor


class MetadataStateMachine:
    def __init__(self, repository: object | None = None) -> None:
        self.repository = repository
        self._descriptors: dict[str, FileDescriptor] = {}
        if self.repository is not None:
            self._descriptors = dict(self.repository.load())

    def latest(self, file_id: str) -> FileDescriptor | None:
        return self._descriptors.get(file_id)

    def apply_commit(self, descriptor: FileDescriptor, voters: list[str]) -> FileDescriptor:
        current = self._descriptors.get(descriptor.file_id)
        if current is not None and descriptor.version <= current.version:
            raise ValueError("descriptor version must increase monotonically")
        committed = replace(descriptor, state="committed", commit_voters=list(voters))
        self._descriptors[descriptor.file_id] = committed
        if self.repository is not None:
            self.repository.save(self._descriptors)
        return committed

    def all_descriptors(self) -> list[FileDescriptor]:
        return list(self._descriptors.values())
