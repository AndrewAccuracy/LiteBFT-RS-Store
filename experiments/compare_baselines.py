from __future__ import annotations

import argparse
import csv
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from litebft_rs_store.benchmark.models import (
    model_hfin_meta,
    model_pbft,
    model_replication_storage,
    model_rs_storage,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="")
    args = parser.parse_args()

    rows: list[dict[str, object]] = []
    for node_count in (4, 7, 10):
        fault_tolerance = (node_count - 1) // 3
        for payload_bytes in (1024, 4096):
            hfin = model_hfin_meta(node_count, fault_tolerance, payload_bytes, batch_size=1)
            pbft = model_pbft(node_count, fault_tolerance, payload_bytes, batch_size=1)
            rows.append(
                {
                    "category": "consensus",
                    "node_count": node_count,
                    "fault_tolerance": fault_tolerance,
                    "payload_bytes": payload_bytes,
                    "scheme_a": hfin.protocol,
                    "scheme_b": pbft.protocol,
                    "metric": "message_count_reduction",
                    "value": f"{1 - (hfin.message_count / pbft.message_count):.4f}",
                }
            )
            rows.append(
                {
                    "category": "consensus",
                    "node_count": node_count,
                    "fault_tolerance": fault_tolerance,
                    "payload_bytes": payload_bytes,
                    "scheme_a": hfin.protocol,
                    "scheme_b": pbft.protocol,
                    "metric": "message_bytes_reduction",
                    "value": f"{1 - (hfin.message_bytes / pbft.message_bytes):.4f}",
                }
            )

    for file_size_mb in (100, 1024, 5120):
        file_size_bytes = file_size_mb * 1024 * 1024
        rs_model = model_rs_storage(file_size_bytes)
        replica_model = model_replication_storage(file_size_bytes)
        rows.append(
            {
                "category": "storage",
                "node_count": 10,
                "fault_tolerance": 3,
                "payload_bytes": file_size_bytes,
                "scheme_a": rs_model.scheme,
                "scheme_b": replica_model.scheme,
                "metric": "storage_overhead_reduction",
                "value": f"{1 - (rs_model.overhead_ratio / replica_model.overhead_ratio):.4f}",
            }
        )

    if args.output:
        output_path = pathlib.Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    for row in rows:
        print(",".join(f"{key}={value}" for key, value in row.items()))


if __name__ == "__main__":
    main()
