"""Mean-reversion filters: Hurst exponent, ADF test, range width, alternating touches.

All four functions take numpy arrays of price data (or log-ratio) and return
either floats / ints (test statistics) or a :class:`MeanReversionResult`
dataclass when called via :func:`is_mean_reverting`.

The thresholds in :func:`is_mean_reverting` default to the values used in
production at https://pairscan.io and explained in the methodology page.
They are intentionally loose (e.g. ADF p < 0.7, not 0.05) — strict tests
reject too many genuinely mean-reverting crypto pairs because crypto
returns are noisier than equity returns. Loose thresholds combined with
range-width and alternating-touches filters give a much better signal-to-
noise ratio in practice. Tighten if you want, but do it deliberately.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np

from .exceptions import (
    AlignmentError,
    InsufficientDataError,
    InvalidParameterError,
)

# Hurst R/S regression needs at least this many distinct lag points to be
# statistically meaningful. Below it the slope estimate is dominated by
# numerical noise.
_MIN_HURST_LAG_POINTS = 4


@dataclass(frozen=True)
class MeanReversionResult:
    """Combined verdict + per-test metrics on a candidate pair.

    Attributes
    ----------
    passed:
        ``True`` if all four filters cleared their thresholds.
    hurst:
        Hurst exponent on the log-ratio. ``< 0.5`` is mean-reverting.
    adf_pvalue:
        ADF p-value on the log-ratio. Lower → more stationary.
    range_width:
        ``max(log_ratio) - min(log_ratio)``, in absolute log-units.
    low_touches, high_touches:
        Counts of alternating boundary touches at the configured low /
        high percentiles.
    rejection_reason:
        Human-readable string when ``passed=False``, else ``None``. Names
        the first filter that rejected the pair so callers can sort /
        bucket failures.
    """

    passed: bool
    hurst: float
    adf_pvalue: float
    range_width: float
    low_touches: int
    high_touches: int
    rejection_reason: str | None = None


def hurst_exponent(
    series: np.ndarray,
    max_lag: int = 100,
    method: Literal["rs"] = "rs",
) -> float:
    """Estimate the Hurst exponent of a 1D series via R/S analysis.

    The R/S statistic at lag ``n`` is the rescaled range of the cumulative
    deviations from the mean over each non-overlapping ``n``-sized chunk
    of the series. ``log(R/S)`` plotted against ``log(n)`` is linear with
    slope = Hurst — that's the regression we run.

    Parameters
    ----------
    series:
        1D array of length ``n``. Typically the log-ratio of two prices,
        but raw prices or log-returns work too.
    max_lag:
        Largest chunk size used in the regression. Must satisfy
        ``max_lag * 2 <= len(series)`` — the R/S estimate at lag ``L``
        needs at least 2 non-overlapping chunks for a stable mean.
        Default is 100 because R/S is biased high at small lags
        (see Lo, 1991); on a 540-day production window 100 gives
        well-behaved estimates. Bump it up for very long series
        (``max_lag=200`` for n>2000), or pass smaller values when
        you specifically want the small-lag bias for compatibility
        with legacy code.
    method:
        Estimation method. Only ``"rs"`` is implemented; the parameter
        exists so future ``"dfa"`` (detrended fluctuation analysis)
        wouldn't be a breaking change.

    Returns
    -------
    float
        Hurst estimate. ``< 0.5`` mean-reverting, ``≈ 0.5`` random walk,
        ``> 0.5`` trending. Returns ``nan`` for a constant series — the
        statistic is undefined (zero range) and raising would force every
        caller into a try/except just to handle pathological synthetic
        inputs.

    Raises
    ------
    InsufficientDataError
        ``len(series) < max_lag * 2``.
    InvalidParameterError
        ``max_lag < 2`` or unknown ``method``.

    References
    ----------
    Hurst, H.E. (1951). *Long-term storage capacity of reservoirs*. Trans. ASCE 116, 770–799.
    """
    if method != "rs":
        raise InvalidParameterError(f"Unknown Hurst method: {method!r}")
    if max_lag < 2:
        raise InvalidParameterError(f"max_lag must be >= 2, got {max_lag}")
    series = np.asarray(series, dtype=float).ravel()
    n = series.size
    if n < max_lag * 2:
        raise InsufficientDataError(
            f"Need at least {max_lag * 2} samples for max_lag={max_lag}, got {n}"
        )
    # Constant series — range is zero, Hurst is undefined. Return NaN
    # rather than raising so synthetic / degenerate inputs don't crash.
    if np.all(series == series[0]):
        return float("nan")

    # Lag selection. R/S has a well-known small-lag bias — the rescaled
    # range is dominated by noise when the chunk is shorter than ~10
    # samples, which pulls the regression slope upward. We start at
    # max(2, max_lag // 4) (capped at 10) for small max_lag, and at 10
    # otherwise. Reference: Mandelbrot (1972), Lo (1991).
    min_lag = max(2, min(10, max_lag // 4)) if max_lag < 30 else 10
    if min_lag >= max_lag:
        min_lag = 2
    lags = np.unique(np.geomspace(min_lag, max_lag, num=12).astype(int))
    if lags.size < _MIN_HURST_LAG_POINTS:
        # Geomspace collapses for very small ranges; fall back to linear.
        lags = np.arange(min_lag, max_lag + 1)

    rs_values: list[float] = []
    valid_lags: list[int] = []
    for lag in lags:
        n_chunks = n // lag
        if n_chunks < 2:
            continue
        # Reshape into (n_chunks, lag) and compute R/S per chunk.
        chunks = series[: n_chunks * lag].reshape(n_chunks, lag)
        means = chunks.mean(axis=1, keepdims=True)
        deviations = chunks - means
        cumdev = deviations.cumsum(axis=1)
        ranges = cumdev.max(axis=1) - cumdev.min(axis=1)
        stds = chunks.std(axis=1, ddof=1)
        # Avoid division by zero in chunks that are exactly constant.
        valid = stds > 0
        if not np.any(valid):
            continue
        rs_chunk = ranges[valid] / stds[valid]
        rs_values.append(float(np.mean(rs_chunk)))
        valid_lags.append(int(lag))

    if len(valid_lags) < _MIN_HURST_LAG_POINTS:
        return float("nan")

    log_lags = np.log(valid_lags)
    log_rs = np.log(rs_values)
    slope, _intercept = np.polyfit(log_lags, log_rs, 1)
    return float(slope)


def adf_pvalue(
    series: np.ndarray,
    autolag: Literal["AIC", "BIC", "t-stat"] = "AIC",
) -> float:
    """Augmented Dickey-Fuller test p-value.

    Thin wrapper over :func:`statsmodels.tsa.stattools.adfuller` that
    discards everything except the p-value. The test rejects the null
    of a unit root → low p-value means *more* stationary (≈ more mean-
    reverting). See methodology for why we use a loose threshold.

    Parameters
    ----------
    series:
        1D array. Length must be > 1 for adfuller to run; in practice
        you want ≥ 100 for the asymptotic p-value to be trustworthy.
    autolag:
        Information criterion forwarded to statsmodels. ``"AIC"`` is the
        statsmodels default and a sensible choice for daily price data.

    Returns
    -------
    float
        p-value in ``[0, 1]``.

    Raises
    ------
    InsufficientDataError
        ``len(series) < 2`` or all values identical (no variance).

    References
    ----------
    Dickey, D.A. & Fuller, W.A. (1979). *Distribution of the Estimators
    for Autoregressive Time Series with a Unit Root*. JASA 74, 427–431.
    """
    from statsmodels.tsa.stattools import adfuller  # heavy import — defer

    series = np.asarray(series, dtype=float).ravel()
    if series.size < 2:
        raise InsufficientDataError(
            f"ADF needs at least 2 samples, got {series.size}"
        )
    if np.all(series == series[0]):
        # statsmodels would error out — the test isn't defined on
        # zero-variance input. Treat as "non-stationary" → p ≈ 1.
        return 1.0
    result = adfuller(series, autolag=autolag)
    return float(result[1])


def range_width(log_ratio: np.ndarray) -> float:
    """Range width in absolute log-units: ``max - min``.

    Always non-negative. Returns ``0.0`` for a constant series.
    """
    arr = np.asarray(log_ratio, dtype=float).ravel()
    if arr.size == 0:
        raise InsufficientDataError("range_width: empty input")
    return float(arr.max() - arr.min())


def alternating_touches(
    log_ratio: np.ndarray,
    p_low: float = 5.0,
    p_high: float = 95.0,
) -> tuple[int, int]:
    """Count alternating boundary touches at low/high percentiles.

    A run of consecutive low-side excursions counts as a single low
    touch — only when the series moves to the high side and back does
    the next low excursion increment the counter. Same for high. This
    filters out series that visit an extreme once and then settle on
    one side.

    Parameters
    ----------
    log_ratio:
        1D series.
    p_low, p_high:
        Percentile boundaries in ``[0, 100]`` with ``p_low < p_high``.

    Returns
    -------
    (low_touches, high_touches)
        Both ``int >= 0``.

    Raises
    ------
    InvalidParameterError
        Percentile bounds out of range or inverted.
    InsufficientDataError
        Empty input.
    """
    if not (0.0 <= p_low < p_high <= 100.0):
        raise InvalidParameterError(
            f"Need 0 <= p_low < p_high <= 100, got p_low={p_low}, p_high={p_high}"
        )
    arr = np.asarray(log_ratio, dtype=float).ravel()
    if arr.size == 0:
        raise InsufficientDataError("alternating_touches: empty input")

    low_threshold = float(np.percentile(arr, p_low))
    high_threshold = float(np.percentile(arr, p_high))

    low_count = 0
    high_count = 0
    last_side: Literal["low", "high", "none"] = "none"
    for value in arr:
        if value <= low_threshold and last_side != "low":
            low_count += 1
            last_side = "low"
        elif value >= high_threshold and last_side != "high":
            high_count += 1
            last_side = "high"
        # In-between values don't change `last_side` — a single excursion
        # to the middle and back doesn't break the streak.

    return low_count, high_count


def _log_ratio(price_a: np.ndarray, price_b: np.ndarray) -> np.ndarray:
    """``log(a / b)`` with shape + positivity checks.

    Kept private — public callers go through :func:`is_mean_reverting`
    which validates the same things.
    """
    a = np.asarray(price_a, dtype=float).ravel()
    b = np.asarray(price_b, dtype=float).ravel()
    if a.size != b.size:
        raise AlignmentError(
            f"price_a length {a.size} != price_b length {b.size}"
        )
    if a.size == 0:
        raise InsufficientDataError("Empty price series")
    if np.any(a <= 0) or np.any(b <= 0):
        raise InvalidParameterError(
            "Prices must be strictly positive (we take log)"
        )
    return np.log(a / b)


def is_mean_reverting(
    price_a: np.ndarray,
    price_b: np.ndarray,
    *,
    hurst_threshold: float = 0.5,
    adf_threshold: float = 0.7,
    min_range_width: float = 0.4,
    min_alternating_touches: int = 2,
    p_low: float = 5.0,
    p_high: float = 95.0,
    max_lag: int = 100,
) -> MeanReversionResult:
    """Run all four filters on ``log(price_a / price_b)`` and return a verdict.

    Computes Hurst, ADF p-value, range width, and alternating touches,
    then applies the configured thresholds. ``passed=True`` only if
    every filter clears; the first failing test is reported in
    ``rejection_reason``.

    The defaults match production at https://pairscan.io. They're loose
    by design — see methodology / module docstring.

    Raises
    ------
    InsufficientDataError
        Too few samples for the chosen ``max_lag``.
    AlignmentError
        ``price_a`` and ``price_b`` have different lengths.
    InvalidParameterError
        Non-positive prices or out-of-range percentile bounds.
    """
    log_ratio = _log_ratio(price_a, price_b)

    hurst = hurst_exponent(log_ratio, max_lag=max_lag)
    adf_p = adf_pvalue(log_ratio)
    width = range_width(log_ratio)
    low_touches, high_touches = alternating_touches(
        log_ratio, p_low=p_low, p_high=p_high
    )

    # Order matters — first failing test wins as rejection_reason.
    rejection: str | None = None
    if not (np.isfinite(hurst) and hurst < hurst_threshold):
        rejection = (
            f"Hurst {hurst:.3f} >= {hurst_threshold} (not mean-reverting)"
        )
    elif adf_p >= adf_threshold:
        rejection = f"ADF p-value {adf_p:.3f} >= {adf_threshold} (non-stationary)"
    elif width < min_range_width:
        rejection = (
            f"Range width {width:.3f} < {min_range_width} "
            f"(swap fees would dominate)"
        )
    elif (
        low_touches < min_alternating_touches
        or high_touches < min_alternating_touches
    ):
        rejection = (
            f"Alternating touches {low_touches}/{high_touches} below "
            f"min {min_alternating_touches} (not genuinely oscillating)"
        )

    return MeanReversionResult(
        passed=rejection is None,
        hurst=float(hurst),
        adf_pvalue=float(adf_p),
        range_width=float(width),
        low_touches=int(low_touches),
        high_touches=int(high_touches),
        rejection_reason=rejection,
    )
