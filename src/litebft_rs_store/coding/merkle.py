from __future__ import annotations

from hashlib import sha256


def hash_bytes(data: bytes) -> str:
    return sha256(data).hexdigest()


def merkle_root_from_hashes(hashes: list[str]) -> str:
    if not hashes:
        return hash_bytes(b"")
    level = [bytes.fromhex(item) for item in hashes]
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        next_level: list[bytes] = []
        for index in range(0, len(level), 2):
            next_level.append(sha256(level[index] + level[index + 1]).digest())
        level = next_level
    return level[0].hex()

