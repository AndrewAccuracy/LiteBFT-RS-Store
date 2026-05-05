from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from litebft_rs_store.gateway.server import build_gateway


def main() -> None:
    gateway = build_gateway()
    payload = (b"fault-injection-demo" * 4096)[:512_000]
    descriptor = gateway.upload_bytes(payload=payload, owner="fault-test")

    gateway.nodes["node-0"].active = False
    gateway.nodes["node-1"].active = False
    gateway.nodes["node-2"].active = False

    restored = gateway.download_bytes(descriptor.file_id)
    print("restored_with_3_failures:", restored == payload)


if __name__ == "__main__":
    main()
