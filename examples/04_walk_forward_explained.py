"""04 — Why walk-forward beats in-sample backtesting.

Side-by-side: an honest walk-forward backtest vs a naive in-sample
version that uses *full-sample* P5 / P95 percentiles to make every
decision. The naive version has lookahead bias — at each day it
"knows" the percentile bounds derived from the full series, including
the future. Real-world trading doesn't get that.

The naive numbers always look better because the percentile bounds
are perfectly calibrated to the historical extremes. Quants new to
backtesting often publish results that look like the naive numbers
without realising the bias is baked in. This script shows the gap.

Run with::

    python examples/04_walk_forward_explained.py
"""

from __future__ import annotations

import numpy as np

from pairscan_rmr import walk_forward_backtest


def ou(n: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    x = np.zeros(n)
    for t in range(1, n):
        x[t] = x[t - 1] + 0.15 * (-x[t - 1]) + 0.5 * rng.standard_normal()
    return np.exp(x) * 100.0


def naive_in_sample_backtest(
    price_a: np.ndarray,
    price_b: np.ndarray,
    *,
    entry_low: float = 0.2,
    entry_high: float = 0.8,
    p_low_pct: float = 5.0,
    p_high_pct: float = 95.0,
    fee_pct: float = 0.001,
    initial_a_qty: float = 100.0,
) -> dict[str, float | int]:
    """The same algorithm but with **full-sample** percentile bounds.

    This is the bug we want to make visible: ``p_low`` and ``p_high``
    are computed once over the entire series, so every decision day
    has access to information from the future. Comparable accumulation
    numbers will look 10–30 % better than honest walk-forward.
    """
    log_ratio = np.log(price_a / price_b)
    p_low = float(np.percentile(log_ratio, p_low_pct))
    p_high = float(np.percentile(log_ratio, p_high_pct))
    width = p_high - p_low

    a_qty = float(initial_a_qty)
    b_qty = 0.0
    holding_a = True
    n_trades = 0
    for t in range(1, price_a.size):
        position = 0.5 if width == 0 else (log_ratio[t - 1] - p_low) / width
        if position <= entry_low and not holding_a:
            a_qty = b_qty * (price_b[t] / price_a[t]) * (1.0 - fee_pct)
            b_qty = 0.0
            holding_a = True
            n_trades += 1
        elif position >= entry_high and holding_a:
            b_qty = a_qty * (price_a[t] / price_b[t]) * (1.0 - fee_pct)
            a_qty = 0.0
            holding_a = False
            n_trades += 1
    final_value_in_a = (
        a_qty if holding_a else b_qty * (price_b[-1] / price_a[-1])
    )
    return {
        "trades": n_trades,
        "final_value_in_a": final_value_in_a,
        "holding_a_at_end": holding_a,
    }


def main() -> None:
    n = 1500
    print(f"Generating {n}-day OU pair...")
    price_a = ou(n, seed=11)
    price_b = ou(n, seed=12)

    print("\nNaive in-sample backtest (uses FUTURE percentiles — biased):")
    naive = naive_in_sample_backtest(price_a, price_b)
    print(f"  trades:        {naive['trades']}")
    print(f"  value-in-A:    {naive['final_value_in_a']:.2f}")

    print("\nHonest walk-forward backtest (rolling 540-day window):")
    honest = walk_forward_backtest(price_a, price_b, lookback_days=540)
    print(f"  trades:        {honest.n_trades}")
    print(f"  value-in-A:    {honest.final_value_in_a:.2f}")
    print(f"  max drawdown:  {honest.max_drawdown:.1%}")

    naive_value = float(naive["final_value_in_a"])
    overstatement = (naive_value / honest.final_value_in_a - 1.0) * 100.0
    print(
        f"\nNaive overstatement: {overstatement:+.1f}% — that's the "
        f"lookahead bias you'd unknowingly publish if you skipped "
        f"the walk-forward step."
    )
    print(
        "\nIf your own backtest is closer to the naive number than the "
        "honest one, you have a bug. See tests/test_no_lookahead.py for "
        "the integration probe we use to catch this kind of regression."
    )


if __name__ == "__main__":
    main()
