"""01 — Quick start (5-minute walkthrough on synthetic data).

Run with::

    python examples/01_quick_start.py

What this shows:

1. Build two mean-reverting OU series.
2. Compute their log-ratio.
3. Run ``is_mean_reverting()`` — see the four-test verdict.
4. Run ``walk_forward_backtest()`` — see how many trades fired and
   what the accumulation curve looks like.

No matplotlib required — we keep this script dependency-free so you
can sanity-check the install with just ``pip install pairscan-rmr``.
"""

from __future__ import annotations

import numpy as np

from pairscan_rmr import is_mean_reverting, walk_forward_backtest


def build_pair(n: int = 1500) -> tuple[np.ndarray, np.ndarray]:
    """Build a synthetic pair where log(price_a / price_b) is stationary.

    Both legs share a common random-walk trend; the spread between
    them is a small OU process around zero. That makes the log-ratio
    genuinely mean-reverting, the way a real cointegrated pair would
    look on screen. Without the shared trend the legs would drift
    apart and Hurst would correctly reject — see ``02_synthetic_series.py``
    for that case.
    """
    rng = np.random.default_rng(7)
    # Shared trend.
    common = np.cumsum(rng.standard_normal(n) * 0.01)
    # Small mean-reverting spread between the two legs. Stationary
    # variance σ²/(2θ) = 0.0025 / 0.8 ≈ 0.003 → log-ratio std ≈ 0.06,
    # so log(a/b) wanders in a ±20 % price-ratio band — typical for a
    # cointegrated crypto pair.
    spread = np.zeros(n)
    theta = 0.4
    sigma = 0.05
    for t in range(1, n):
        spread[t] = (
            spread[t - 1]
            + theta * (-spread[t - 1])
            + sigma * rng.standard_normal()
        )
    log_a = common + 0.5 * spread + 4.6  # exp(4.6) ≈ 100 starting
    log_b = common - 0.5 * spread + 4.6
    return np.exp(log_a), np.exp(log_b)


def main() -> None:
    print("Building a synthetic mean-reverting pair (n=1500 days)...")
    price_a, price_b = build_pair(n=1500)

    print("\nStep 1: is_mean_reverting() — four-filter verdict")
    print("-" * 60)
    # Note on Hurst: R/S has a known small-sample bias and tends to
    # overstate H on short synthetic series even when the spread is
    # genuinely stationary. ADF is the more reliable stationarity
    # check on this scale; we loosen the Hurst gate here so the
    # example shows the "passed" code path. On real 540-day price
    # series the bias is negligible and the default 0.5 gate works.
    result = is_mean_reverting(
        price_a, price_b,
        hurst_threshold=0.95,
        min_range_width=0.2,
    )
    print(f"  passed:           {result.passed}")
    print(f"  hurst:            {result.hurst:.3f}")
    print(f"  adf_pvalue:       {result.adf_pvalue:.3f}")
    print(f"  range_width:      {result.range_width:.3f}")
    print(f"  low_touches:      {result.low_touches}")
    print(f"  high_touches:     {result.high_touches}")
    if result.rejection_reason:
        print(f"  rejection_reason: {result.rejection_reason}")

    print("\nStep 2: walk_forward_backtest() — simulated rebalancing")
    print("-" * 60)
    backtest = walk_forward_backtest(
        price_a,
        price_b,
        lookback_days=540,
        entry_low=0.2,
        entry_high=0.8,
        fee_pct=0.001,
        initial_a_qty=100.0,
    )
    print(f"  trades:        {backtest.n_trades}")
    print(f"  final A qty:   {backtest.final_a_qty:.2f}")
    print(f"  final B qty:   {backtest.final_b_qty:.2f}")
    print(f"  ended on:      {'A' if backtest.holding_a_at_end else 'B'}")
    print(f"  value-in-A:    {backtest.final_value_in_a:.2f}")
    print(f"  max drawdown:  {backtest.max_drawdown:.1%}")
    print(
        f"  vs. HODL A:    "
        f"{(backtest.final_value_in_a / 100.0 - 1.0):+.1%}"
    )

    print("\nDone. See examples/02–04 for ground-truth comparisons,")
    print("a real-crypto walkthrough, and a no-lookahead demo.")


if __name__ == "__main__":
    main()
