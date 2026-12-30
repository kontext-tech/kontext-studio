from __future__ import annotations

import math

from banking_test_data.rng import DeterministicRandom, derive_seed, stream


def test_seed_derivation_is_stable_and_namespaced() -> None:
    first = derive_seed(20261130, "party", "P-000001", "address")
    assert first == derive_seed(20261130, "party", "P-000001", "address")
    assert first != derive_seed(20261131, "party", "P-000001", "address")
    assert first != derive_seed(20261130, "party", "P-000002", "address")
    assert first != derive_seed(20261130, "account", "P-000001", "address")


def test_streams_are_independent_of_consumption_order() -> None:
    first = stream(7, "party", "a")
    other_stream = stream(7, "party", "b")
    reference = stream(7, "party", "a")

    first_value = first.random()
    other_stream.random()
    second_value = first.random()
    assert [first_value, second_value] == [reference.random(), reference.random()]


def test_random_values_and_weighted_choice() -> None:
    rng = DeterministicRandom(42)
    values = [rng.random() for _ in range(100)]
    assert all(0.0 <= value < 1.0 for value in values)
    assert rng.randint(3, 3) == 3
    assert rng.weighted_choice(["never", "always"], [0.0, 1.0]) == "always"
    assert sorted(rng.shuffle(list(range(10)))) == list(range(10))


def test_shuffle_and_sampling_are_deterministic() -> None:
    first = DeterministicRandom(123).shuffle(list(range(20)))
    second = DeterministicRandom(123).shuffle(list(range(20)))
    assert first == second
    assert sorted(first) == list(range(20))
    sample = DeterministicRandom(123).sample(list(range(20)), 5)
    assert len(sample) == 5
    assert len(set(sample)) == 5


def test_numeric_helpers() -> None:
    rng = DeterministicRandom(99)
    assert math.isfinite(rng.normal(10.0, 2.0))
    assert math.isfinite(rng.lognormal(0.0, 0.5))
    assert rng.poisson(0.0) == 0
    assert rng.poisson(5.0) >= 0
