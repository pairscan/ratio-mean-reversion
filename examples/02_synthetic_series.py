"""02 — Synthetic series: classify ground-truth processes.

Generates four series with known mean-reversion properties and runs
``is_mean_reverting`` on each. The point is to show the filter
discriminates between cases the literature already classifies — it
should accept the OU pair and reject the trending GBM and random walk.

Run with::

    python examples/02_synthetic_series.py
"""

from __future__ import annotations

import numpy as np

from pairscan_rmr import is_mean_reverting

N = 1500


def ou(seed: int, theta: float = 0.2, sigma: float = 0.5) -> np.ndarray:
    rng = np.random.default_rng(seed)
    x = np.zeros(N)
    for t in range(1, N):
        x[t] = x[t - 1] + theta * (-x[t - 1]) + sigma * rng.standard_normal()
    return np.exp(x) * 100.0


def gbm(seed: int, mu: float = 0.001, sigma: float = 0.02) -> np.ndarray:
    rng = np.random.default_rng(seed)
    returns = rng.standard_normal(N) * sigma + mu
    return 100.0 * np.exp(np.cumsum(returns))


def random_walk(seed: int, sigma: float = 1.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return np.cumsum(rng.standard_normal(N) * sigma) + 1000.0


def main() -> None:
    cases = [
        ("OU pair (mean-reverting)", ou(1), ou(2)),
        ("GBM up vs GBM down (trending)", gbm(3, mu=0.005), gbm(4, mu=-0.003)),
        ("GBM up vs flat", gbm(5, mu=0.005), gbm(6, mu=0.0)),
        ("Random walk pair (no signal)", random_walk(7), random_walk(8)),
    ]

    header = (
        f"{'case':<35} | {'pass':<5} | {'hurst':>6} | "
        f"{'adf_p':>6} | {'range':>6} | {'rejection'}"
    )
    print(header)
    print("-" * len(header))
    for label, a, b in cases:
        result = is_mean_reverting(a, b)
        rejection = (result.rejection_reason or "").split("(")[0].strip()
        print(
            f"{label:<35} | {str(result.passed):<5} | "
            f"{result.hurst:>6.3f} | {result.adf_pvalue:>6.3f} | "
            f"{result.range_width:>6.3f} | {rejection}"
        )

    print(
        "\nNote: stochastic seeds — re-run for slightly different numbers. "
        "The OU pair should consistently land hurst < 0.5; the GBM and "
        "random-walk cases should consistently fail at least one filter."
    )


if __name__ == "__main__":
    main()
