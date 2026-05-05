# Project notes

## Current implementation

This codebase establishes the architecture proposed in the design document:

- control plane: metadata consensus, versioning, commit certificates
- data plane: chunking, RS encoding, shard validation, parallel placement
- recovery plane: audit and repair of missing or corrupted shards

## What is already working

- upload bytes into stripes and shards
- compute shard hashes and Merkle roots
- commit `FileDescriptor` objects through an in-process quorum flow
- read back a committed file by reconstructing from any 6 available shards
- audit shard health and repair a missing or bad shard

## What remains for a full course-project implementation

- multi-replica network transport
- view change under independent replica processes
- durable metadata and shard persistence
- byzantine fault injection with delayed/conflicting messages
- larger-scale benchmark automation

