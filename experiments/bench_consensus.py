from __future__ import annotations

import argparse
import csv
import pathlib
import statistics
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from litebft_rs_store.benchmark.models import model_hfin_meta, model_pbft
from litebft_rs_store.gateway.server import build_gateway


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--payload-bytes", type=int, default=1024)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--node-count", type=int, default=10)
    parser.add_argument("--fault-tolerance", type=int, default=None)
    parser.add_argument("--output", default="")
    args = parser.parse_args()

    gateway = build_gateway(node_count=args.node_count, fault_tolerance=args.fault_tolerance)
    payload = b"x" * args.payload_bytes
    durations: list[float] = []
    message_counts: list[int] = []
    message_bytes: list[int] = []
    for index in range(args.requests):
        start = time.perf_counter()
        gateway.upload_bytes(payload=payload, owner="bench", file_id=f"bench-{index}")
        durations.append(time.perf_counter() - start)
        if gateway.last_protocol_result is not None:
            message_counts.append(gateway.last_protocol_result.metrics.message_count)
            message_bytes.append(gateway.last_protocol_result.metrics.message_bytes)

    total_seconds = sum(durations)
    tps = args.requests / total_seconds if total_seconds else 0.0
    avg_ms = statistics.mean(durations) * 1000
    p95_ms = statistics.quantiles(durations, n=20)[18] * 1000 if len(durations) >= 20 else max(durations) * 1000
    fault_tolerance = gateway.protocol.fault_tolerance
    hfin_model = model_hfin_meta(args.node_count, fault_tolerance, args.payload_bytes, args.batch_size)
    pbft_model = model_pbft(args.node_count, fault_tolerance, args.payload_bytes, args.batch_size)

    row = {
        "node_count": args.node_count,
        "fault_tolerance": fault_tolerance,
        "requests": args.requests,
        "payload_bytes": args.payload_bytes,
        "batch_size": args.batch_size,
        "throughput_tps": f"{tps:.4f}",
        "avg_latency_ms": f"{avg_ms:.4f}",
        "p95_latency_ms": f"{p95_ms:.4f}",
        "observed_message_count": f"{statistics.mean(message_counts):.2f}" if message_counts else "0",
        "observed_message_bytes": f"{statistics.mean(message_bytes):.2f}" if message_bytes else "0",
        "hfin_modeled_message_count": hfin_model.message_count,
        "hfin_modeled_message_bytes": hfin_model.message_bytes,
        "pbft_modeled_message_count": pbft_model.message_count,
        "pbft_modeled_message_bytes": pbft_model.message_bytes,
        "message_count_reduction_vs_pbft": f"{1 - (hfin_model.message_count / pbft_model.message_count):.4f}",
        "message_bytes_reduction_vs_pbft": f"{1 - (hfin_model.message_bytes / pbft_model.message_bytes):.4f}",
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
