"""pairscan-rmr — Ratio mean-reversion testing for asset pairs.

Public API in three groups:

* **Filters**: :func:`is_mean_reverting` (the combined predicate) plus
  the four individual statistics — :func:`hurst_exponent`,
  :func:`adf_pvalue`, :func:`range_width`, :func:`alternating_touches`.
* **Signals**: :func:`current_signal`, :func:`position_in_range`,
  :func:`classify_zone` for live signal-state computation.
* **Backtest**: :func:`walk_forward_backtest` — a single-pair, no-
  lookahead simulation that returns trades, balances, and a value-in-A
  series for plotting.

See https://pairscan.io/methodology for a full mathematical walkthrough
and limitations.
"""

from __future__ import annotations

from .backtest import BacktestResult, Trade, walk_forward_backtest
from .exceptions import (
    AlignmentError,
    InsufficientDataError,
    InvalidParameterError,
    PairscanError,
)
from .filters import (
    MeanReversionResult,
    adf_pvalue,
    alternating_touches,
    hurst_exponent,
    is_mean_reverting,
    range_width,
)
from .signals import (
    SignalState,
    Zone,
    classify_zone,
    current_signal,
    position_in_range,
)

__version__ = "0.1.0"

__all__ = [
    # Filters
    "is_mean_reverting",
    "hurst_exponent",
    "adf_pvalue",
    "range_width",
    "alternating_touches",
    "MeanReversionResult",
    # Signals
    "current_signal",
    "position_in_range",
    "classify_zone",
    "SignalState",
    "Zone",
    # Backtest
    "walk_forward_backtest",
    "BacktestResult",
    "Trade",
    # Exceptions
    "PairscanError",
    "InsufficientDataError",
    "AlignmentError",
    "InvalidParameterError",
]
