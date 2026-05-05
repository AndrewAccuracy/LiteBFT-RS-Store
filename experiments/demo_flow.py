from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from litebft_rs_store.gateway.client import GatewayClient
from litebft_rs_store.gateway.server import build_gateway


def main() -> None:
    gateway = build_gateway()
    client = GatewayClient(gateway=gateway, owner="demo-user")
    content = (b"LiteBFT-RS Store demo payload." * 2048)[:200_000]
    descriptor = client.put(content)
    restored = client.get(descriptor.file_id)
    print("uploaded:", descriptor.file_id, "version:", descriptor.version)
    print("restored bytes:", len(restored), "match:", restored == content)

    damaged_node = gateway.nodes["node-0"]
    damaged_node.delete_version(descriptor.file_id, descriptor.version)
    print("audit issues before repair:", gateway.audit(descriptor.file_id))
    gateway.repair(descriptor.file_id)
    repaired = client.get(descriptor.file_id)
    print("audit issues after repair:", gateway.audit(descriptor.file_id))
    print("repaired match:", repaired == content)


if __name__ == "__main__":
    main()
