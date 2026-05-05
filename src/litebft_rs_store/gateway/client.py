from __future__ import annotations

from dataclasses import dataclass

from litebft_rs_store.gateway.server import GatewayService
from litebft_rs_store.metadata.descriptor import FileDescriptor


@dataclass
class GatewayClient:
    gateway: GatewayService
    owner: str

    def put(self, payload: bytes, file_id: str | None = None) -> FileDescriptor:
        return self.gateway.upload_bytes(payload=payload, owner=self.owner, file_id=file_id)

    def get(self, file_id: str) -> bytes:
        return self.gateway.download_bytes(file_id)
