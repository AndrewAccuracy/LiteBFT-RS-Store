#!/bin/zsh
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

mkdir -p results

PYTHONPATH=src python3 experiments/bench_consensus.py --requests 100 --payload-bytes 1024 --node-count 4 --output results/consensus_n4.csv
PYTHONPATH=src python3 experiments/bench_consensus.py --requests 100 --payload-bytes 1024 --node-count 7 --output results/consensus_n7.csv
PYTHONPATH=src python3 experiments/bench_consensus.py --requests 100 --payload-bytes 1024 --node-count 10 --output results/consensus_n10.csv
PYTHONPATH=src python3 experiments/bench_storage.py --size-mb 10 --output results/storage_10mb.csv
PYTHONPATH=src python3 experiments/compare_baselines.py --output results/baseline_comparison.csv

