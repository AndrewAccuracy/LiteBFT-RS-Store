from __future__ import annotations

import argparse
import csv
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from litebft_rs_store.benchmark.models import model_replication_storage, model_rs_storage
from litebft_rs_store.gateway.server import build_gateway


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--size-mb", type=int, default=10)
    parser.add_argument("--node-count", type=int, default=10)
    parser.add_argument("--fault-tolerance", type=int, default=None)
    parser.add_argument("--output", default="")
    args = parser.parse_args()

    gateway = build_gateway(node_count=args.node_count, fault_tolerance=args.fault_tolerance)
    payload = (b"storage-benchmark-" * 65_536)[: args.size_mb * 1024 * 1024]

    start = time.perf_counter()
    descriptor = gateway.upload_bytes(payload=payload, owner="bench")
    write_seconds = time.perf_counter() - start

    start = time.perf_counter()
    restored = gateway.download_bytes(descriptor.file_id)
    read_seconds = time.perf_counter() - start

    rs_model = model_rs_storage(len(payload))
    replica_model = model_replication_storage(len(payload))
    row = {
        "node_count": args.node_count,
        "fault_tolerance": gateway.protocol.fault_tolerance,
        "file_size_mb": args.size_mb,
        "write_MBps": f"{(len(payload) / 1024 / 1024 / write_seconds):.4f}",
        "read_MBps": f"{(len(restored) / 1024 / 1024 / read_seconds):.4f}",
        "restored_ok": restored == payload,
        "rs_overhead_ratio": f"{rs_model.overhead_ratio:.4f}",
        "replica_overhead_ratio": f"{replica_model.overhead_ratio:.4f}",
        "storage_saving_vs_3replica": f"{1 - (rs_model.overhead_ratio / replica_model.overhead_ratio):.4f}",
    }

    if args.output:
        output_path = pathlib.Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(row.keys()))
            writer.writeheader()
            writer.writerow(row)

    print(",".join(f"{key}={value}" for key, value in row.items()))


if __name__ == "__main__":
    main()
