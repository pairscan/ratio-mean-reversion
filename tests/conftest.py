"""Synthetic-data fixtures shared across the test suite.

The three factories generate processes with known mean-reversion
properties so individual filter tests can assert "Hurst < 0.5 on OU"
or "ADF p > 0.5 on a random walk" without depending on real market
data. Seed every call when you want determinism.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pytest

# Type aliases for fixture return values — keeps test signatures readable.
SeriesFactory = Callable[..., np.ndarray]


@pytest.fixture
def ou_process_factory() -> SeriesFactory:
    """Build Ornstein-Uhlenbeck (mean-reverting) price-like series.

    The factory returns ``exp(x)`` of an OU process so the resulting
    array is positive and behaves like a price (geometric scale, log
    transforms back to a stationary series). Defaults give a
    moderately mean-reverting signal — Hurst typically lands in
    ``[0.30, 0.45]`` on n=1000.
    """

    def _make(
        n: int = 1000,
        theta: float = 0.1,
        mu: float = 0.0,
        sigma: float = 1.0,
        seed: int | None = None,
    ) -> np.ndarray:
        if seed is not None:
            np.random.seed(seed)
        x = np.zeros(n)
        for t in range(1, n):
            x[t] = x[t - 1] + theta * (mu - x[t - 1]) + sigma * np.random.randn()
        return np.exp(x)

    return _make


@pytest.fixture
def gbm_factory() -> SeriesFactory:
    """Geometric Brownian Motion (trending) — Hurst typically > 0.5."""

    def _make(
        n: int = 1000,
        mu: float = 0.001,
        sigma: float = 0.02,
        seed: int | None = None,
    ) -> np.ndarray:
        if seed is not None:
            np.random.seed(seed)
        returns = np.random.randn(n) * sigma + mu
        return 100.0 * np.exp(np.cumsum(returns))

    return _make


@pytest.fixture
def random_walk_factory() -> SeriesFactory:
    """Random walk on a positive base — Hurst ≈ 0.5."""

    def _make(
        n: int = 1000,
        sigma: float = 1.0,
        seed: int | None = None,
    ) -> np.ndarray:
        if seed is not None:
            np.random.seed(seed)
        return np.cumsum(np.random.randn(n) * sigma) + 1000.0

    return _make
