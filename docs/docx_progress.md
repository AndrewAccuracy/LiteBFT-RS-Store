# Docx alignment

This file tracks how the current repository maps to `LiteBFT_RS_Store_项目详细设计方案.docx`.

## Already implemented

- Control plane / data plane separation
  - `gateway`, `bft_core`, `metadata`, `coding`, `storage`, `recovery`
- `H-FIN-Meta` metadata consensus skeleton
  - fast path and safe-path fallback modeling
  - quorum certificate and view manager objects
- `FileDescriptor` as the consensus object
  - version, owner, size, RS parameters, shard hashes, Merkle root, placement, state
- RS(6,4) data path
  - stripe splitting, shard generation, decode from any 6 shards
- Integrity verification
  - per-shard hash and Merkle root generation
- Pending / committed shard lifecycle
- Recovery and audit
  - missing shard detection and shard repair
- Experiment support
  - consensus benchmark
  - storage benchmark
  - fault injection demo
  - PBFT and 3-replica comparison models
- Course-demo engineering
  - REST API
  - local filesystem persistence
  - local startup and benchmark scripts

## Partially implemented

- Mixed network model
  - protocol paths are modeled, but not distributed across real processes or sockets yet
- View change
  - leader rotation object exists, but full replica-to-replica view-change exchange is not implemented
- Batch request path
  - benchmark keeps `batch_size` as an input and comparison metric, but upload flow is still single-request
- Cluster configs for `n=4/7/10`
  - config files exist and the gateway can run with these node counts, but the configs are not loaded automatically

## Still to implement for full docx coverage

- Real multi-node transport and timeout scheduling
- Explicit `FileDescriptorBatch`
- Fault injector for delayed/conflicting leader behavior
- Richer audit challenge / proof protocol
- More complete benchmark automation for network delay and concurrent clients

## Report guidance

The strongest current evidence aligns with the docx goal statement:

- compare `H-FIN-Meta` modeled metadata message cost against a PBFT-style baseline
- compare `RS(6,4)` storage overhead against 3-replica storage
- show end-to-end write/read/repair correctness under node failures

