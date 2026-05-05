from __future__ import annotations

from dataclasses import dataclass
from math import ceil


GF_MOD = 0x11D


def _build_tables() -> tuple[list[int], list[int]]:
    exp = [0] * 512
    log = [0] * 256
    x = 1
    for i in range(255):
        exp[i] = x
        log[x] = i
        x <<= 1
        if x & 0x100:
            x ^= GF_MOD
    for i in range(255, 512):
        exp[i] = exp[i - 255]
    return exp, log


GF_EXP, GF_LOG = _build_tables()


def gf_add(a: int, b: int) -> int:
    return a ^ b


def gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return GF_EXP[GF_LOG[a] + GF_LOG[b]]


def gf_pow(a: int, power: int) -> int:
    if power == 0:
        return 1
    if a == 0:
        return 0
    return GF_EXP[(GF_LOG[a] * power) % 255]


def gf_inv(a: int) -> int:
    if a == 0:
        raise ZeroDivisionError("0 has no inverse in GF(256)")
    return GF_EXP[255 - GF_LOG[a]]


def matrix_mul(left: list[list[int]], right: list[list[int]]) -> list[list[int]]:
    rows = len(left)
    cols = len(right[0])
    inner = len(right)
    result = [[0 for _ in range(cols)] for _ in range(rows)]
    for r in range(rows):
        for c in range(cols):
            value = 0
            for i in range(inner):
                value = gf_add(value, gf_mul(left[r][i], right[i][c]))
            result[r][c] = value
    return result


def matrix_vector_mul(matrix: list[list[int]], vector: list[int]) -> list[int]:
    result: list[int] = []
    for row in matrix:
        value = 0
        for coefficient, item in zip(row, vector):
            value = gf_add(value, gf_mul(coefficient, item))
        result.append(value)
    return result


def invert_matrix(matrix: list[list[int]]) -> list[list[int]]:
    size = len(matrix)
    augmented = [row[:] + [1 if i == j else 0 for j in range(size)] for i, row in enumerate(matrix)]
    for pivot in range(size):
        if augmented[pivot][pivot] == 0:
            swap_index = next((idx for idx in range(pivot + 1, size) if augmented[idx][pivot] != 0), None)
            if swap_index is None:
                raise ValueError("matrix is not invertible")
            augmented[pivot], augmented[swap_index] = augmented[swap_index], augmented[pivot]
        pivot_inv = gf_inv(augmented[pivot][pivot])
        augmented[pivot] = [gf_mul(value, pivot_inv) for value in augmented[pivot]]
        for row_index in range(size):
            if row_index == pivot:
                continue
            factor = augmented[row_index][pivot]
            if factor == 0:
                continue
            augmented[row_index] = [
                gf_add(current, gf_mul(factor, pivot_value))
                for current, pivot_value in zip(augmented[row_index], augmented[pivot])
            ]
    return [row[size:] for row in augmented]


def build_systematic_generator(total_shards: int, data_shards: int) -> list[list[int]]:
    vandermonde = [
        [gf_pow(row + 1, col) for col in range(data_shards)]
        for row in range(total_shards)
    ]
    top = [row[:] for row in vandermonde[:data_shards]]
    top_inv = invert_matrix(top)
    return matrix_mul(vandermonde, top_inv)


@dataclass
class EncodedStripe:
    shards: list[bytes]
    original_size: int
    padded_size: int


class RSCodec:
    def __init__(self, data_shards: int = 6, parity_shards: int = 4) -> None:
        self.data_shards = data_shards
        self.parity_shards = parity_shards
        self.total_shards = data_shards + parity_shards
        self.generator = build_systematic_generator(self.total_shards, self.data_shards)

    def encode(self, payload: bytes) -> EncodedStripe:
        shard_size = ceil(len(payload) / self.data_shards) if payload else 1
        padded_size = shard_size * self.data_shards
        padded = payload + bytes(padded_size - len(payload))
        data_shard_bytes = [
            bytearray(padded[index * shard_size : (index + 1) * shard_size])
            for index in range(self.data_shards)
        ]
        parity_shards = [bytearray(shard_size) for _ in range(self.parity_shards)]
        for byte_index in range(shard_size):
            column = [shard[byte_index] for shard in data_shard_bytes]
            coded = matrix_vector_mul(self.generator, column)
            for parity_index in range(self.parity_shards):
                parity_shards[parity_index][byte_index] = coded[self.data_shards + parity_index]
        shards = [bytes(shard) for shard in data_shard_bytes] + [bytes(shard) for shard in parity_shards]
        return EncodedStripe(shards=shards, original_size=len(payload), padded_size=padded_size)

    def decode(self, shards: list[bytes | None], original_size: int) -> bytes:
        available = [(index, shard) for index, shard in enumerate(shards) if shard is not None]
        if len(available) < self.data_shards:
            raise ValueError("not enough shards to reconstruct stripe")
        selected = available[: self.data_shards]
        shard_size = len(selected[0][1])
        decode_matrix = [self.generator[index] for index, _ in selected]
        inverse = invert_matrix(decode_matrix)
        restored_data = [bytearray(shard_size) for _ in range(self.data_shards)]
        for byte_index in range(shard_size):
            column = [shard[byte_index] for _, shard in selected]
            restored = matrix_vector_mul(inverse, column)
            for shard_index, value in enumerate(restored):
                restored_data[shard_index][byte_index] = value
        payload = b"".join(bytes(shard) for shard in restored_data)
        return payload[:original_size]
