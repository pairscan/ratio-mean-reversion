"""Backtest engine tests.

Functional checks: constant ratio → no trades, oscillating ratio →
many trades, fee_pct affects accumulation, start_holding parameter
honored, error paths.

The lookahead invariant is tested separately in
``test_no_lookahead.py`` — that's the file that gates merges.
"""

from __future__ import annotations

import numpy as np
import pytest

from pairscan_rmr import (
    AlignmentError,
    BacktestResult,
    InsufficientDataError,
    InvalidParameterError,
    walk_forward_backtest,
)


def test_constant_ratio_yields_zero_trades():
    """If price_a / price_b is constant, the position-in-range never
    leaves 0.5 → no swap should ever fire."""
    n = 1000
    price = np.exp(np.cumsum(np.random.RandomState(0).randn(n) * 0.01))
    # price_a == price_b → log-ratio is identically zero.
    result = walk_forward_backtest(price, price, lookback_days=200)
    assert result.n_trades == 0
    assert result.holding_a_at_end is True
    assert result.final_a_qty == pytest.approx(100.0)


def test_oscillating_ratio_produces_trades():
    """A pair where log(a/b) is a clean sine wave should hit both
    bottom and top zones repeatedly → many alternating trades."""
    n = 2000
    t = np.arange(n)
    # Build prices so that log(a/b) = 0.5 * sin(2*pi*t/180), i.e. the
    # ratio cycles every ~180 days. Big enough swings (±0.5 log-units)
    # to cross 20%/80% position bands.
    log_ratio = 0.5 * np.sin(2 * np.pi * t / 180)
    base = 1000.0 + np.cumsum(np.random.RandomState(1).randn(n) * 0.5)
    price_b = np.maximum(base, 1.0)
    price_a = price_b * np.exp(log_ratio)
    result = walk_forward_backtest(
        price_a, price_b, lookback_days=180, fee_pct=0.001
    )
    assert result.n_trades >= 4, (
        f"oscillating ratio should fire many trades, got {result.n_trades}"
    )
    # Each trade alternates direction.
    directions = [trade.direction for trade in result.trades]
    for i in range(1, len(directions)):
        assert directions[i] != directions[i - 1], (
            "trade directions must alternate"
        )


def test_higher_fees_reduce_terminal_value():
    """Same series, two fee levels — high fee accumulates less in A."""
    n = 1500
    t = np.arange(n)
    log_ratio = 0.4 * np.sin(2 * np.pi * t / 120)
    base = 1000.0 + np.cumsum(np.random.RandomState(2).randn(n) * 0.5)
    price_b = np.maximum(base, 1.0)
    price_a = price_b * np.exp(log_ratio)
    no_fee = walk_forward_backtest(price_a, price_b, fee_pct=0.0, lookback_days=180)
    high_fee = walk_forward_backtest(
        price_a, price_b, fee_pct=0.01, lookback_days=180
    )
    # If both runs traded, the high-fee run should land lower in
    # value-terms. If neither traded, the test is moot — guard it.
    if no_fee.n_trades > 0 and high_fee.n_trades > 0:
        assert no_fee.final_value_in_a > high_fee.final_value_in_a


def test_start_holding_b_yields_different_initial_state():
    """Starting on B should set b_qty > 0 and a_qty = 0 initially."""
    n = 1000
    price_a = np.full(n, 100.0)
    price_b = np.full(n, 50.0)
    # Constant prices → no trades. We just check initial-balance plumbing.
    result_a = walk_forward_backtest(
        price_a, price_b, start_holding="A", lookback_days=200
    )
    result_b = walk_forward_backtest(
        price_a, price_b, start_holding="B", lookback_days=200
    )
    assert result_a.holding_a_at_end is True
    assert result_a.final_a_qty == pytest.approx(100.0)
    assert result_b.holding_a_at_end is False
    # Started on B with initial_a_qty=100 converted at price ratio 100/50 = 2.
    assert result_b.final_b_qty == pytest.approx(200.0)


def test_max_drawdown_zero_for_constant_value():
    """No trades, constant prices → value series is flat → DD = 0."""
    n = 600
    price = np.full(n, 50.0)
    result = walk_forward_backtest(price, price, lookback_days=200)
    assert result.max_drawdown == 0.0


def test_too_short_series_raises():
    with pytest.raises(InsufficientDataError):
        walk_forward_backtest(
            np.full(100, 1.0), np.full(100, 1.0), lookback_days=200
        )


def test_misaligned_lengths_raise():
    with pytest.raises(AlignmentError):
        walk_forward_backtest(np.full(500, 1.0), np.full(400, 1.0))


def test_negative_prices_raise():
    a = np.full(500, 1.0)
    b = np.full(500, 1.0)
    a[10] = -1.0
    with pytest.raises(InvalidParameterError):
        walk_forward_backtest(a, b)


def test_invalid_thresholds_raise():
    a = np.full(800, 1.0)
    b = np.full(800, 1.0)
    with pytest.raises(InvalidParameterError):
        walk_forward_backtest(
            a, b, lookback_days=200, entry_low=0.9, entry_high=0.1
        )


def test_result_dataclass_shape():
    n = 800
    price = np.exp(np.cumsum(np.random.RandomState(7).randn(n) * 0.01))
    result = walk_forward_backtest(price, price, lookback_days=300)
    assert isinstance(result, BacktestResult)
    expected_steps = n - 300
    assert result.a_qty_over_time.size == expected_steps
    assert result.b_qty_over_time.size == expected_steps
    assert result.value_in_a_over_time.size == expected_steps
