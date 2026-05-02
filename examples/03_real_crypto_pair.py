"""03 — End-to-end on a real crypto pair (ETH/BTC via ccxt).

Fetches 540 days of daily candles from Binance, runs the full
pipeline, prints the verdict and a summary of the simulated strategy.

Requires the ``examples`` extras::

    pip install pairscan-rmr[examples]

Run with::

    python examples/03_real_crypto_pair.py

If you don't have ccxt or hit a rate-limit, comment out the fetch
block and substitute your own arrays — the rest of the script is
generic.
"""

from __future__ import annotations

import sys

import numpy as np

from pairscan_rmr import is_mean_reverting, walk_forward_backtest

DAYS = 540
SYMBOL_A = "ETH/USDT"
SYMBOL_B = "BTC/USDT"


def fetch_daily_closes(symbol: str, days: int) -> np.ndarray:
    """Fetch ``days`` of daily closes from Binance via ccxt."""
    try:
        import ccxt  # type: ignore[import-not-found]
    except ImportError:
        sys.stderr.write(
            "ccxt not installed. Run `pip install pairscan-rmr[examples]` "
            "or substitute your own data arrays.\n"
        )
        sys.exit(1)

    exchange = ccxt.binance()
    # `since=None` lets ccxt pick a sensible default — we slice to `days`.
    candles = exchange.fetch_ohlcv(symbol, timeframe="1d", limit=days)
    closes = np.array([c[4] for c in candles], dtype=float)
    return closes


def main() -> None:
    print(f"Fetching {DAYS} days of {SYMBOL_A} and {SYMBOL_B} daily closes...")
    a = fetch_daily_closes(SYMBOL_A, DAYS)
    b = fetch_daily_closes(SYMBOL_B, DAYS)

    # Align lengths defensively in case Binance had a missing candle.
    n = min(a.size, b.size)
    a = a[-n:]
    b = b[-n:]
    print(f"  aligned length: {n} days")

    print("\nis_mean_reverting():")
    result = is_mean_reverting(a, b)
    print(f"  passed:           {result.passed}")
    print(f"  hurst:            {result.hurst:.3f}")
    print(f"  adf_pvalue:       {result.adf_pvalue:.3f}")
    print(f"  range_width:      {result.range_width:.3f}")
    print(f"  low_touches:      {result.low_touches}")
    print(f"  high_touches:     {result.high_touches}")
    if result.rejection_reason:
        print(f"  rejection_reason: {result.rejection_reason}")

    if not result.passed:
        print(
            "\nFilter rejected — would not normally backtest a pair that "
            "fails screening, but running it anyway for the example output."
        )

    print("\nwalk_forward_backtest():")
    backtest = walk_forward_backtest(
        a,
        b,
        lookback_days=min(DAYS - 30, 540),
        entry_low=0.2,
        entry_high=0.8,
        fee_pct=0.001,
        initial_a_qty=100.0,
    )
    print(f"  trades:        {backtest.n_trades}")
    print(f"  final A qty:   {backtest.final_a_qty:.2f}")
    print(f"  final B qty:   {backtest.final_b_qty:.4f}")
    print(f"  ended on:      {'A (' + SYMBOL_A.split('/')[0] + ')' if backtest.holding_a_at_end else 'B (' + SYMBOL_B.split('/')[0] + ')'}")
    print(f"  value-in-A:    {backtest.final_value_in_a:.2f}")
    print(f"  max drawdown:  {backtest.max_drawdown:.1%}")

    # HODL benchmark: 100 ETH held the whole period — value at end is 100.
    # The strategy's "value in A" is comparable.
    print(
        f"  vs. HODL ETH:  "
        f"{(backtest.final_value_in_a / 100.0 - 1.0):+.1%}"
    )


if __name__ == "__main__":
    main()
