"""Deterministic keyed PRNG helpers.

The generator never uses a process-global random stream. Each entity/event
substream is derived from the master seed plus stable keys with BLAKE2b, then
expanded by a small pure-Python SplitMix64 implementation. The algorithm is
fixed in this module so library upgrades cannot silently change the dataset.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")

_MASK64 = (1 << 64) - 1
_GAMMA = 0x9E3779B97F4A7C15
_MIX1 = 0xBF58476D1CE4E5B9
_MIX2 = 0x94D049BB133111EB


def derive_seed(master_seed: int, namespace: str, *parts: object) -> int:
    payload = "|".join([str(master_seed), namespace, *(str(part) for part in parts)]).encode()
    digest = hashlib.blake2b(payload, digest_size=8).digest()
    return int.from_bytes(digest, "big")


class DeterministicRandom:
    """Small fixed-algorithm PRNG with weighted-choice helpers."""

    def __init__(self, seed: int) -> None:
        self._state = seed & _MASK64

    def next_u64(self) -> int:
        self._state = (self._state + _GAMMA) & _MASK64
        value = self._state
        value = ((value ^ (value >> 30)) * _MIX1) & _MASK64
        value = ((value ^ (value >> 27)) * _MIX2) & _MASK64
        return (value ^ (value >> 31)) & _MASK64

    def random(self) -> float:
        return (self.next_u64() >> 11) * (1.0 / (1 << 53))

    def uniform(self, low: float, high: float) -> float:
        return low + (high - low) * self.random()

    def randint(self, low: int, high: int) -> int:
        if high < low:
            raise ValueError("high must be >= low")
        return low + (self.next_u64() % (high - low + 1))

    def choice(self, items: Sequence[T]) -> T:
        if not items:
            raise ValueError("cannot choose from an empty sequence")
        return items[self.randint(0, len(items) - 1)]

    def weighted_choice(self, items: Sequence[T], weights: Sequence[float]) -> T:
        if len(items) != len(weights) or not items:
            raise ValueError("items and weights must be non-empty and the same length")
        total = sum(weights)
        if total <= 0:
            raise ValueError("weights must have a positive sum")
        target = self.random() * total
        running = 0.0
        for item, weight in zip(items, weights, strict=True):
            running += weight
            if target <= running:
                return item
        return items[-1]

    def shuffle(self, items: Sequence[T]) -> list[T]:
        result = list(items)
        for index in range(len(result) - 1, 0, -1):
            swap_with = self.randint(0, index)
            result[index], result[swap_with] = result[swap_with], result[index]
        return result

    def sample(self, items: Sequence[T], count: int) -> list[T]:
        if count > len(items):
            raise ValueError("sample larger than population")
        return self.shuffle(items)[:count]

    def normal(self, mu: float = 0.0, sigma: float = 1.0) -> float:
        first = ((self.next_u64() >> 11) + 0.5) / (1 << 53)
        second = (self.next_u64() >> 11) / (1 << 53)
        return mu + sigma * math.sqrt(-2.0 * math.log(first)) * math.cos(2.0 * math.pi * second)

    def lognormal(self, mu: float = 0.0, sigma: float = 1.0) -> float:
        return math.exp(self.normal(mu, sigma))

    def poisson(self, lam: float) -> int:
        if lam < 0:
            raise ValueError("lambda must be non-negative")
        if lam == 0:
            return 0
        limit = math.exp(-lam)
        count = 0
        product = 1.0
        while product > limit:
            count += 1
            product *= self.random()
        return count - 1


def stream(master_seed: int, namespace: str, *parts: object) -> DeterministicRandom:
    return DeterministicRandom(derive_seed(master_seed, namespace, *parts))
