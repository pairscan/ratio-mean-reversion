"""No-lookahead invariant tests for the walk-forward backtest.

This file is **gate** before any PR landing on ``backtest.py``. The tests
catch the single most common bug class in backtest engines: information
from the future leaking into the decision at time ``t``.

The principle: if the algorithm is correctly causal, replacing every
price after some midpoint with garbage cannot change the trades it
fires before that midpoint. We run the backtest twice — once on clean
data, once with the tail corrupted — and require byte-identical trades
up to the corruption boundary.

A second test corrupts the *past* and asserts the trade list *does*
change. That's a sanity check that the test itself is functional —
without it, a backtest that ignored its inputs entirely would also
"pass" the no-lookahead test.
"""

from __future__ import annotations

import numpy as np

from pairscan_rmr import walk_forward_backtest


def _ou_pair(n: int, seed_a: int, seed_b: int) -> tuple[np.ndarray, np.ndarray]:
    """Build two OU-style positive series — long enough for a real run."""

    def _ou(n_local: int, seed: int) -> np.ndarray:
        rng = np.random.default_rng(seed)
        x = np.zeros(n_local)
        for t in range(1, n_local):
            x[t] = x[t - 1] + 0.1 * (-x[t - 1]) + rng.standard_normal()
        return np.exp(x)

    return _ou(n, seed_a), _ou(n, seed_b)


def test_walk_forward_no_lookahead_at_t_independent_of_future() -> None:
    """Corrupting prices after a midpoint must not change pre-midpoint trades.

    This is the canonical lookahead probe. We replace every price from
    ``midpoint`` onward with absurd values (huge for A, tiny for B) and
    expect the trades fired *before* ``midpoint`` to be byte-identical
    between clean and corrupted runs.
    """
    n = 1500
    price_a, price_b = _ou_pair(n, seed_a=42, seed_b=43)

    midpoint = 1000  # well past the lookback_days=540 default
    price_a_corrupted = price_a.copy()
    price_b_corrupted = price_b.copy()
    price_a_corrupted[midpoint:] = 999_999.0
    price_b_corrupted[midpoint:] = 0.0001

    result_clean = walk_forward_backtest(price_a, price_b)
    result_corrupted = walk_forward_backtest(price_a_corrupted, price_b_corrupted)

    trades_clean_before = [
        trade for trade in result_clean.trades if trade.day_index < midpoint
    ]
    trades_corrupted_before = [
        trade for trade in result_corrupted.trades if trade.day_index < midpoint
    ]
    assert trades_clean_before == trades_corrupted_before, (
        "LOOKAHEAD BIAS: trades before midpoint changed when future "
        "data was corrupted. Inspect rolling-window slicing in "
        "walk_forward_backtest()."
    )


def test_walk_forward_corrupting_past_does_change_future_trades() -> None:
    """Sanity check the test itself.

    A backtest that ignored its inputs would pass the lookahead probe
    above for the wrong reason. To catch that, we corrupt *past* data
    and require the post-corruption trades to differ — confirming that
    the algorithm actually depends on the rolling window.
    """
    n = 1500
    price_a, price_b = _ou_pair(n, seed_a=42, seed_b=43)

    # Corrupt early prices that fall inside the rolling window for any
    # decision day in the second half.
    cutoff = 600
    price_a_corrupted = price_a.copy()
    price_b_corrupted = price_b.copy()
    rng = np.random.default_rng(99)
    price_a_corrupted[:cutoff] = (
        price_a[:cutoff] * (1.0 + rng.standard_normal(cutoff) * 0.5)
    )
    price_a_corrupted[:cutoff] = np.maximum(price_a_corrupted[:cutoff], 0.01)
    price_b_corrupted[:cutoff] = (
        price_b[:cutoff] * (1.0 + rng.standard_normal(cutoff) * 0.5)
    )
    price_b_corrupted[:cutoff] = np.maximum(price_b_corrupted[:cutoff], 0.01)

    result_clean = walk_forward_backtest(price_a, price_b)
    result_corrupted = walk_forward_backtest(price_a_corrupted, price_b_corrupted)

    # Decisions whose rolling window OVERLAPS the corrupted region must
    # differ. For lookback=540, that's any t in (540, 540 + cutoff].
    # Anything earlier has a fully-corrupted window (drives different
    # output too), anything later has a fully-clean window (would not
    # be affected — that's expected).
    overlap_lo = 540
    overlap_hi = 540 + cutoff
    trades_clean_overlap = [
        t for t in result_clean.trades
        if overlap_lo <= t.day_index <= overlap_hi
    ]
    trades_corrupted_overlap = [
        t for t in result_corrupted.trades
        if overlap_lo <= t.day_index <= overlap_hi
    ]
    assert trades_clean_overlap != trades_corrupted_overlap, (
        "Suspicious: corrupting the rolling window had zero effect on "
        "trades whose decision used that window. Either the backtest "
        "ignores its inputs (broken) or the perturbation was too small "
        "to change any threshold crossing."
    )


def test_thresholds_at_t_use_only_data_before_t() -> None:
    """Recompute the percentiles externally and verify the backtest's
    trade decisions are consistent with a window that excludes day ``t``.

    We don't have a direct hook into the backtest's internal state, so
    we instead check the contract: at any trade ``T``, the percentile
    bounds reconstructable from ``log_ratio[T.day_index - lookback_days
    : T.day_index]`` must be the ones the engine used. We verify by
    asserting that *moving the trade decision one day earlier* would
    have produced different signals when the previous-day position
    crosses the threshold cleanly.

    Practically: we use the public ``log_ratio`` we can compute, slice
    the same window the engine claims to use, and assert that
    ``log_ratio[T.day_index - 1]`` (the engine's "current" observation)
    crossed the threshold computed from
    ``log_ratio[T.day_index - lookback_days : T.day_index]``.
    """
    n = 1500
    price_a, price_b = _ou_pair(n, seed_a=42, seed_b=43)

    lookback = 540
    entry_low = 0.2
    entry_high = 0.8
    p_low_pct = 5.0
    p_high_pct = 95.0

    result = walk_forward_backtest(
        price_a, price_b,
        lookback_days=lookback,
        entry_low=entry_low,
        entry_high=entry_high,
        p_low_pct=p_low_pct,
        p_high_pct=p_high_pct,
    )

    log_ratio = np.log(price_a / price_b)
    for trade in result.trades:
        t = trade.day_index
        window = log_ratio[t - lookback : t]  # exclusive upper bound
        p_low = float(np.percentile(window, p_low_pct))
        p_high = float(np.percentile(window, p_high_pct))
        width = p_high - p_low
        assert width > 0, (
            f"Degenerate window at t={t} — test setup issue, "
            f"not lookahead."
        )
        position = (log_ratio[t - 1] - p_low) / width

        if trade.direction == "B_to_A":
            assert position <= entry_low, (
                f"B_to_A at t={t} but position={position:.3f} > "
                f"entry_low={entry_low} when computed from window "
                f"[t-{lookback}:t]. Engine is using a different window."
            )
        else:
            assert position >= entry_high, (
                f"A_to_B at t={t} but position={position:.3f} < "
                f"entry_high={entry_high} when computed from window "
                f"[t-{lookback}:t]. Engine is using a different window."
            )
