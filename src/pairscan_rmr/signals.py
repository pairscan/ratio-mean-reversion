"""Signal generation: position-in-range and zone classification.

The "position-in-range" number maps the *current* log-ratio onto the
``[P_low, P_high]`` percentile band of its history. ``0`` means the
ratio is sitting at the lower percentile, ``1`` at the upper. The
backtest enters / exits when this number crosses configurable
``entry_low`` / ``entry_high`` thresholds (defaults: 0.2 / 0.8).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np

from .exceptions import InsufficientDataError, InvalidParameterError

Zone = Literal["bottom", "top", "neutral"]


@dataclass(frozen=True)
class SignalState:
    """Snapshot of where a pair currently sits in its historical range.

    Attributes
    ----------
    position:
        Position-in-range. ``0`` → at ``p_low`` boundary,
        ``1`` → at ``p_high`` boundary. Can fall outside ``[0, 1]``
        when the current value pushes through the historical extremes.
    zone:
        Discrete bucket — see :func:`classify_zone`.
    p_low, p_high:
        Absolute log-unit percentile bounds used to scale ``position``.
    current_log_ratio:
        Most recent log-ratio observation.
    """

    position: float
    zone: Zone
    p_low: float
    p_high: float
    current_log_ratio: float


def position_in_range(
    log_ratio_window: np.ndarray,
    current_log_ratio: float,
    p_low_pct: float = 5.0,
    p_high_pct: float = 95.0,
) -> float:
    """Map ``current_log_ratio`` to ``[0, 1]`` against a percentile window.

    ``0`` corresponds to the ``p_low_pct`` percentile of the window,
    ``1`` to the ``p_high_pct`` percentile. Linear interpolation in
    between, with no clamping — values can exceed ``[0, 1]`` when the
    current ratio is more extreme than anything in the window.

    A degenerate window (zero variance, e.g. all values identical) gets
    a ``0.5`` neutral position rather than dividing by zero.

    Parameters
    ----------
    log_ratio_window:
        1D array of historical log-ratios. Length ≥ 2.
    current_log_ratio:
        Current log-ratio value, scalar.
    p_low_pct, p_high_pct:
        Percentile boundaries in ``[0, 100]``, with ``p_low < p_high``.

    Raises
    ------
    InvalidParameterError
        Percentile bounds out of range or inverted.
    InsufficientDataError
        Window has fewer than 2 samples.
    """
    if not (0.0 <= p_low_pct < p_high_pct <= 100.0):
        raise InvalidParameterError(
            f"Need 0 <= p_low_pct < p_high_pct <= 100, "
            f"got p_low_pct={p_low_pct}, p_high_pct={p_high_pct}"
        )
    arr = np.asarray(log_ratio_window, dtype=float).ravel()
    if arr.size < 2:
        raise InsufficientDataError(
            f"position_in_range needs at least 2 samples, got {arr.size}"
        )
    p_low = float(np.percentile(arr, p_low_pct))
    p_high = float(np.percentile(arr, p_high_pct))
    width = p_high - p_low
    if width == 0:
        return 0.5
    return float((current_log_ratio - p_low) / width)


def classify_zone(
    position: float,
    entry_low: float = 0.2,
    entry_high: float = 0.8,
) -> Zone:
    """Bucket a position number into ``bottom`` / ``top`` / ``neutral``.

    ``position <= entry_low`` → ``bottom`` (buy A side).
    ``position >= entry_high`` → ``top`` (sell A side).
    Anything in between → ``neutral`` (no action).

    Raises
    ------
    InvalidParameterError
        ``entry_low`` not strictly less than ``entry_high``.
    """
    if not entry_low < entry_high:
        raise InvalidParameterError(
            f"Need entry_low < entry_high, got {entry_low}, {entry_high}"
        )
    if position <= entry_low:
        return "bottom"
    if position >= entry_high:
        return "top"
    return "neutral"


def current_signal(
    log_ratio_history: np.ndarray,
    *,
    entry_low: float = 0.2,
    entry_high: float = 0.8,
    p_low_pct: float = 5.0,
    p_high_pct: float = 95.0,
) -> SignalState:
    """Compute the live signal from the full log-ratio history.

    Treats the last element of ``log_ratio_history`` as "now" and
    everything before it as the lookback window for percentile
    computation. This matches how live pair-detail pages work — you
    have a stream of past observations plus the current quote.

    Raises
    ------
    InsufficientDataError
        History has fewer than 3 samples (need at least 2 for the
        window plus 1 for "now").
    """
    arr = np.asarray(log_ratio_history, dtype=float).ravel()
    if arr.size < 3:
        raise InsufficientDataError(
            f"current_signal needs at least 3 samples, got {arr.size}"
        )
    window = arr[:-1]
    current = float(arr[-1])
    p_low = float(np.percentile(window, p_low_pct))
    p_high = float(np.percentile(window, p_high_pct))
    pos = position_in_range(window, current, p_low_pct, p_high_pct)
    return SignalState(
        position=pos,
        zone=classify_zone(pos, entry_low=entry_low, entry_high=entry_high),
        p_low=p_low,
        p_high=p_high,
        current_log_ratio=current,
    )
