# LiteBFT-RS Store

LiteBFT-RS Store is a prototype implementation of the design described in `LiteBFT_RS_Store_项目详细设计方案.docx`.

The current version focuses on an end-to-end single-process prototype with:

- `H-FIN-Meta` style metadata consensus skeleton
- `FileDescriptor` state machine and version management
- `RS(6,4)` erasure coding with decode-from-any-6 support
- shard hashing and Merkle root generation
- persistent storage nodes with `pending` / `committed` shard lifecycle
- audit and repair workflow
- REST API for course-demo presentation
- benchmark entrypoints and baseline comparison scripts

## Project layout

```text
config/                 Cluster examples for n=4/7/10
docs/                   Project notes and next-step guidance
experiments/            Benchmark and fault injection scripts
scripts/                Local demo and benchmark launchers
src/litebft_rs_store/   Runtime package
```

## Quick start

```bash
cd "/Users/andrew/LiteBFT-RS Store"
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
python experiments/demo_flow.py
```

Without installing the package first, you can also run:

```bash
PYTHONPATH=src python3 experiments/demo_flow.py
```

## REST API demo

Start the local demo API:

```bash
./scripts/run_api.sh
```

Main endpoints:

- `GET /health`
- `GET /cluster`
- `GET /files`
- `POST /files`
- `GET /files/{file_id}`
- `GET /files/{file_id}/descriptor`
- `GET /files/{file_id}/audit`
- `POST /files/{file_id}/repair`
- `POST /nodes/{node_id}/activate`

Example upload:

```bash
curl -sS -X POST http://127.0.0.1:8080/files \
  -H "Content-Type: application/json" \
  -d '{"owner":"demo-user","encoding":"text","content":"hello litebft"}'
```

## Benchmarks

Run the bundled benchmark suite:

```bash
./scripts/run_benchmarks.sh
```

This generates CSV outputs under `results/` for:

- consensus latency and throughput
- storage read/write throughput
- modeled comparison against PBFT and 3-replica storage

## Prototype scope

This repository is intentionally a faithful course-project implementation, not a production distributed system yet.

- Consensus is still modeled in-process to validate the protocol objects and metadata flow.
- Storage nodes and metadata now persist to the local filesystem.
- The Reed-Solomon path is implemented over GF(256) and supports reconstruction from any 6 shards.
- Cluster configs are provided as deployment references; network transport and YAML loading can be added next.

## Suggested next steps

1. Replace the in-process protocol driver with real replica RPC/network transport.
2. Add authentication, request deduplication, and access control.
3. Extend the benchmark harness to multi-process and injected network delay.
4. Build a report-ready chart pipeline from the generated CSV files.
