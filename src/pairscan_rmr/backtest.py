"""Walk-forward backtest engine for ratio rebalancing on a single pair.

CRITICAL: this module must NOT use any data after time ``t`` when making
the decision at time ``t``. Lookahead bias is the most common bug in
backtest implementations — and the easiest to introduce by accident
(off-by-one in slicing, full-sample percentiles, etc.). The
``tests/test_no_lookahead.py`` suite exists specifically to catch
regressions: it runs the backtest with future prices replaced by
garbage and asserts the trades-up-to-midpoint are byte-identical to
the clean run. **Do not change the slicing in this file without
re-running that test.**

The execution model is intentionally simple. At each daily decision
point ``t``:

1. Compute the rolling log-ratio over ``[t - lookback_days, t)``.
   That window deliberately stops *before* ``t`` — both the
   percentile bounds and the "current" log-ratio used for position-
   in-range come from the open of day ``t`` (in practice, from the
   close at ``t-1``, since daily candles label by their close).
2. Recompute ``P_low``, ``P_high`` percentiles on that window.
3. Compute the current position-in-range using ``log_ratio[t-1]``.
4. If position ≤ ``entry_low`` and currently holding B → swap B → A.
   If position ≥ ``entry_high`` and currently holding A → swap A → B.
5. Apply ``fee_pct`` on each swap (taker fee, both sides).

We swap at the same-day price ``price[t]``. That introduces a one-bar
delay between observation and execution, which is roughly what you'd
get in a real overnight rebalance: see the close, place the order
before next open, get filled at next-day price.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import numpy as np

from .exceptions import (
    AlignmentError,
    InsufficientDataError,
    InvalidParameterError,
)


@dataclass(frozen=True)
class Trade:
    """One executed swap.

    ``direction="B_to_A"`` means we sold the entire B position to buy A
    at the day-``day_index`` price. ``log_ratio`` is the ``log(a / b)``
    at the *decision* moment (close of ``t-1``), not the execution
    moment — useful when reconstructing why the trade fired.
    """

    day_index: int
    direction: Literal["B_to_A", "A_to_B"]
    log_ratio: float
    fee_pct: float


@dataclass(frozen=True)
class BacktestResult:
    """Final state + per-day series after a walk-forward run.

    Attributes
    ----------
    final_a_qty, final_b_qty:
        Quantity held in each leg at the end of the simulation.
        Exactly one of these is zero — we're always fully in A or
        fully in B by construction.
    holding_a_at_end:
        ``True`` if the strategy ended on the A leg.
    trades:
        Ordered list of executed swaps.
    initial_a_qty:
        Starting quantity. Echoed back so callers can compute returns
        without hanging onto the original config.
    a_qty_over_time, b_qty_over_time:
        Per-day quantity series over the simulation window. Same
        length as the decision range, useful for plotting.
    """

    final_a_qty: float
    final_b_qty: float
    holding_a_at_end: bool
    trades: list[Trade]
    initial_a_qty: float = 100.0
    a_qty_over_time: np.ndarray = field(default_factory=lambda: np.array([]))
    b_qty_over_time: np.ndarray = field(default_factory=lambda: np.array([]))
    # Total-value-in-A series, recorded daily, used for max-drawdown.
    value_in_a_over_time: np.ndarray = field(
        default_factory=lambda: np.array([])
    )

    @property
    def n_trades(self) -> int:
        """Number of executed swaps."""
        return len(self.trades)

    @property
    def final_value_in_a(self) -> float:
        """End-of-run value expressed in A units.

        If we ended holding A, the value is just ``final_a_qty``. If
        we ended holding B, we mark-to-market via the last log-ratio
        recorded in the simulation: ``b_qty * exp(last_log_ratio)``.
        Real swap fees aren't taken on this conversion — it's an
        accounting gauge, not a forced rebalance.
        """
        if self.holding_a_at_end:
            return float(self.final_a_qty)
        if self.value_in_a_over_time.size == 0:
            return 0.0
        return float(self.value_in_a_over_time[-1])

    @property
    def max_drawdown(self) -> float:
        """Maximum peak-to-trough drawdown of ``value_in_a_over_time``.

        Returned as a positive fraction (e.g. ``0.16`` = 16% drawdown).
        Returns ``0.0`` for an empty / monotonically-increasing series.
        """
        series = self.value_in_a_over_time
        if series.size == 0:
            return 0.0
        running_max = np.maximum.accumulate(series)
        # Guard against zero peaks (shouldn't happen with positive
        # initial qty, but defend against pathological inputs).
        with np.errstate(divide="ignore", invalid="ignore"):
            drawdowns = np.where(
                running_max > 0,
                (running_max - series) / running_max,
                0.0,
            )
        return float(drawdowns.max())


def walk_forward_backtest(
    price_a: np.ndarray,
    price_b: np.ndarray,
    *,
    lookback_days: int = 540,
    entry_low: float = 0.2,
    entry_high: float = 0.8,
    p_low_pct: float = 5.0,
    p_high_pct: float = 95.0,
    fee_pct: float = 0.001,
    initial_a_qty: float = 100.0,
    start_holding: Literal["A", "B"] = "A",
) -> BacktestResult:
    """Run a walk-forward ratio-rebalance simulation on one pair.

    The simulation iterates ``t`` from ``lookback_days`` to
    ``len(price_a) - 1`` inclusive. At each ``t`` we look at
    ``log_ratio[t - lookback_days : t]`` (note the **exclusive** upper
    bound — that's the no-lookahead invariant) to recompute
    percentile thresholds, then compare ``log_ratio[t-1]`` (the most
    recent observation) to those thresholds. A swap, if triggered,
    executes at ``price_a[t]`` / ``price_b[t]``.

    Parameters
    ----------
    price_a, price_b:
        Aligned daily price series, both length ``n``. Must have the
        same shape and contain only positive prices.
    lookback_days:
        Length of the rolling percentile window. Production default is
        540 (~18 months), which spans a full BTC halving-related
        regime. Smaller windows react faster but overfit to recent
        regimes.
    entry_low, entry_high:
        Position-in-range thresholds for swap triggers. Defaults match
        :func:`pairscan_rmr.signals.classify_zone`.
    p_low_pct, p_high_pct:
        Percentile bounds in ``[0, 100]``.
    fee_pct:
        Per-swap taker fee, applied symmetrically. ``0.001`` ≈ Binance
        spot taker. Set to ``0`` if you want a fee-free baseline for
        comparison.
    initial_a_qty:
        Starting balance, in units of the leg you start on (see
        ``start_holding``).
    start_holding:
        ``"A"`` (default) or ``"B"`` — which leg the simulation begins
        on. The starting balance is converted to the other leg using
        the first day's price ratio if needed.

    Returns
    -------
    BacktestResult
        Trades, final balances, and per-day series.

    Raises
    ------
    InsufficientDataError
        ``len(price_a) <= lookback_days`` (no decision days available).
    AlignmentError
        ``price_a`` and ``price_b`` differ in length.
    InvalidParameterError
        Invalid percentile / threshold / fee combinations or non-
        positive prices.
    """
    a = np.asarray(price_a, dtype=float).ravel()
    b = np.asarray(price_b, dtype=float).ravel()
    if a.size != b.size:
        raise AlignmentError(
            f"price_a length {a.size} != price_b length {b.size}"
        )
    if np.any(a <= 0) or np.any(b <= 0):
        raise InvalidParameterError(
            "walk_forward_backtest: prices must be strictly positive"
        )
    if lookback_days < 2:
        raise InvalidParameterError(
            f"lookback_days must be >= 2, got {lookback_days}"
        )
    if a.size <= lookback_days:
        raise InsufficientDataError(
            f"Need len(price) > lookback_days={lookback_days}, got {a.size}"
        )
    if not entry_low < entry_high:
        raise InvalidParameterError(
            f"Need entry_low < entry_high, got {entry_low}, {entry_high}"
        )
    if not (0.0 <= p_low_pct < p_high_pct <= 100.0):
        raise InvalidParameterError(
            f"Need 0 <= p_low_pct < p_high_pct <= 100, "
            f"got {p_low_pct}, {p_high_pct}"
        )
    if fee_pct < 0:
        raise InvalidParameterError(f"fee_pct must be >= 0, got {fee_pct}")
    if start_holding not in ("A", "B"):
        raise InvalidParameterError(
            f"start_holding must be 'A' or 'B', got {start_holding!r}"
        )

    log_ratio = np.log(a / b)

    # State.
    if start_holding == "A":
        a_qty = float(initial_a_qty)
        b_qty = 0.0
        holding_a = True
    else:
        # Convert the initial A balance to B at day-0 price ratio so
        # the two start states have comparable economic value.
        a_qty = 0.0
        b_qty = float(initial_a_qty) * (a[0] / b[0])
        holding_a = False

    trades: list[Trade] = []
    n_steps = a.size - lookback_days
    a_series = np.empty(n_steps, dtype=float)
    b_series = np.empty(n_steps, dtype=float)
    value_in_a = np.empty(n_steps, dtype=float)

    for step, t in enumerate(range(lookback_days, a.size)):
        # No-lookahead: percentile window is strictly before t.
        # Decision uses log_ratio[t-1] as "current" — that's also < t.
        window = log_ratio[t - lookback_days : t]
        current_lr = float(log_ratio[t - 1])
        p_low = float(np.percentile(window, p_low_pct))
        p_high = float(np.percentile(window, p_high_pct))
        width = p_high - p_low
        position = 0.5 if width == 0 else (current_lr - p_low) / width

        # Swap logic. We execute at day-t prices.
        if position <= entry_low and not holding_a:
            # B → A: a_new = (b_qty * b_price / a_price) * (1 - fee)
            new_a = b_qty * (b[t] / a[t]) * (1.0 - fee_pct)
            trades.append(
                Trade(
                    day_index=int(t),
                    direction="B_to_A",
                    log_ratio=current_lr,
                    fee_pct=fee_pct,
                )
            )
            a_qty = new_a
            b_qty = 0.0
            holding_a = True
        elif position >= entry_high and holding_a:
            # A → B: b_new = (a_qty * a_price / b_price) * (1 - fee)
            new_b = a_qty * (a[t] / b[t]) * (1.0 - fee_pct)
            trades.append(
                Trade(
                    day_index=int(t),
                    direction="A_to_B",
                    log_ratio=current_lr,
                    fee_pct=fee_pct,
                )
            )
            b_qty = new_b
            a_qty = 0.0
            holding_a = False

        # Record post-decision state for this day.
        a_series[step] = a_qty
        b_series[step] = b_qty
        # Total value-in-A: if holding A it's a_qty; if holding B,
        # mark-to-market at the day-t ratio.
        value_in_a[step] = a_qty if holding_a else b_qty * (b[t] / a[t])

    return BacktestResult(
        final_a_qty=float(a_qty),
        final_b_qty=float(b_qty),
        holding_a_at_end=holding_a,
        trades=trades,
        initial_a_qty=float(initial_a_qty),
        a_qty_over_time=a_series,
        b_qty_over_time=b_series,
        value_in_a_over_time=value_in_a,
    )
