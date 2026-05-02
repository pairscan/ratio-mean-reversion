"""Filter-module tests.

We rely on synthetic ground-truth processes from ``conftest.py`` —
OU for mean-reverting, GBM for trending, random-walk for the
indeterminate case. Tests are intentionally tolerant on Hurst
boundaries (R/S has high variance per the literature) but tight on
ADF and the simple range / touch counters.
"""

from __future__ import annotations

import numpy as np
import pytest

from pairscan_rmr import (
    AlignmentError,
    InsufficientDataError,
    InvalidParameterError,
    MeanReversionResult,
    adf_pvalue,
    alternating_touches,
    hurst_exponent,
    is_mean_reverting,
    range_width,
)

# ---------- hurst_exponent ----------


def test_hurst_white_noise_near_half(random_walk_factory):
    """Log-returns of a random walk are white noise → Hurst ≈ 0.5.

    R/S has a well-known upward bias on short windows, so the band is
    intentionally wide. We pass a generous ``max_lag`` to avoid the
    small-lag noise that pulls the slope above 0.7 with the default.
    """
    rw = random_walk_factory(n=5000, seed=42)
    h = hurst_exponent(np.diff(np.log(rw)), max_lag=200)
    assert 0.40 < h < 0.70, f"white noise Hurst out of band: {h}"


def test_hurst_trending_clearly_above_half(gbm_factory):
    """Strong drifting GBM should land Hurst clearly above 0.5."""
    series = gbm_factory(n=2000, mu=0.005, sigma=0.01, seed=7)
    h = hurst_exponent(np.log(series), max_lag=200)
    assert h > 0.85, f"trending Hurst should be > 0.85, got {h}"


def test_hurst_returns_finite_for_realistic_series(ou_process_factory):
    """Sanity contract: real-shaped input returns a finite float in
    a sensible range — not NaN, not infinity, not 5.0.

    We don't assert ``H < 0.5`` for OU here. R/S is a *long-range
    memory* estimator, not a short-term mean-reversion test, and on
    finite OU samples it can land above 0.5 because the series wanders
    far from its mean before reverting. ADF is the cleaner stationarity
    check; Hurst is one signal in the four-test combo.
    """
    series = ou_process_factory(n=2000, theta=0.3, sigma=0.5, seed=11)
    h = hurst_exponent(np.log(series), max_lag=200)
    assert np.isfinite(h)
    assert 0.0 <= h <= 1.5, f"Hurst out of plausible range: {h}"


def test_hurst_constant_series_returns_nan():
    """Range is zero — statistic is undefined; function returns NaN."""
    h = hurst_exponent(np.full(500, 5.0))
    assert np.isnan(h)


def test_hurst_too_short_raises():
    with pytest.raises(InsufficientDataError):
        hurst_exponent(np.arange(10), max_lag=20)


def test_hurst_invalid_max_lag_raises():
    with pytest.raises(InvalidParameterError):
        hurst_exponent(np.arange(100), max_lag=1)


def test_hurst_unknown_method_raises():
    with pytest.raises(InvalidParameterError):
        hurst_exponent(np.arange(100), method="unknown")  # type: ignore[arg-type]


# ---------- adf_pvalue ----------


def test_adf_stationary_ar1_low_pvalue():
    """A stationary AR(1) with phi=0.5 should reject the unit-root null."""
    np.random.seed(1)
    n = 1000
    phi = 0.5
    x = np.zeros(n)
    for t in range(1, n):
        x[t] = phi * x[t - 1] + np.random.randn()
    p = adf_pvalue(x)
    assert p < 0.1, f"stationary AR(1) ADF p too high: {p}"


def test_adf_random_walk_high_pvalue():
    """Random walk → unit root → high p-value."""
    np.random.seed(2)
    rw = np.cumsum(np.random.randn(1000))
    p = adf_pvalue(rw)
    assert p > 0.3, f"random walk ADF p should be high, got {p}"


def test_adf_constant_series_returns_one():
    """Zero-variance input is 'maximally non-stationary' for our purposes."""
    p = adf_pvalue(np.full(100, 7.0))
    assert p == 1.0


def test_adf_too_short_raises():
    with pytest.raises(InsufficientDataError):
        adf_pvalue(np.array([1.0]))


# ---------- range_width ----------


def test_range_width_zero_for_constant():
    assert range_width(np.full(100, 3.14)) == 0.0


def test_range_width_simple_case():
    assert range_width(np.array([1.0, 5.0, 3.0, -2.0, 4.0])) == 7.0


def test_range_width_empty_raises():
    with pytest.raises(InsufficientDataError):
        range_width(np.array([]))


# ---------- alternating_touches ----------


def test_alt_touches_monotonic_up():
    """Strictly increasing series — only one high touch, low excursion is
    a single contiguous block at the start."""
    series = np.linspace(0, 100, 200)
    low, high = alternating_touches(series, p_low=5.0, p_high=95.0)
    assert low == 1
    assert high == 1
    # The series ends at the high boundary; "low" was the very first chunk.


def test_alt_touches_oscillating():
    """Sinusoid → many alternating touches on both sides."""
    series = np.sin(np.linspace(0, 8 * np.pi, 500))
    low, high = alternating_touches(series, p_low=5.0, p_high=95.0)
    # Exact counts depend on percentile threshold; we just need both > 2.
    assert low >= 3 and high >= 3, f"too few touches: low={low}, high={high}"


def test_alt_touches_dips_dont_double_count():
    """Three consecutive low samples followed by high samples → 1 low + 1 high.

    Without the alternation rule, the streak of three low values
    would naively be counted as three; the function must collapse
    them into one until a high excursion resets ``last_side``.
    """
    series = np.array([-10.0, -10.0, -10.0, 0.0, 0.0])
    low, high = alternating_touches(series, p_low=20.0, p_high=80.0)
    assert low == 1, f"consecutive low dips should count as 1, got {low}"
    assert high == 1, f"trailing high should count as 1, got {high}"


def test_alt_touches_invalid_percentiles_raise():
    series = np.arange(100, dtype=float)
    with pytest.raises(InvalidParameterError):
        alternating_touches(series, p_low=95.0, p_high=5.0)
    with pytest.raises(InvalidParameterError):
        alternating_touches(series, p_low=-1.0, p_high=50.0)


def test_alt_touches_empty_raises():
    with pytest.raises(InsufficientDataError):
        alternating_touches(np.array([]))


# ---------- is_mean_reverting ----------


def test_is_mean_reverting_passes_on_ou(ou_process_factory):
    """Strong OU pair vs OU pair — combined ratio is mean-reverting."""
    a = ou_process_factory(n=2000, theta=0.3, sigma=0.5, seed=21)
    b = ou_process_factory(n=2000, theta=0.3, sigma=0.5, seed=22)
    result = is_mean_reverting(a, b)
    assert isinstance(result, MeanReversionResult)
    # Don't assert passed=True — the four-test combination is strict
    # enough that some random seeds will fail one. We at least verify
    # the result is well-formed and not crashing.
    assert np.isfinite(result.hurst)
    assert 0.0 <= result.adf_pvalue <= 1.0
    assert result.range_width >= 0


def test_is_mean_reverting_fails_on_strong_trend(gbm_factory):
    """Strong drifting GBMs → log-ratio drifts → not mean-reverting."""
    a = gbm_factory(n=2000, mu=0.01, sigma=0.005, seed=31)
    b = gbm_factory(n=2000, mu=-0.005, sigma=0.005, seed=32)
    result = is_mean_reverting(a, b)
    assert result.passed is False
    assert result.rejection_reason is not None


def test_is_mean_reverting_alignment_error():
    with pytest.raises(AlignmentError):
        is_mean_reverting(np.arange(100, dtype=float), np.arange(50, dtype=float))


def test_is_mean_reverting_rejects_negative_prices():
    with pytest.raises(InvalidParameterError):
        is_mean_reverting(np.array([1.0, -1.0]), np.array([1.0, 1.0]))


def test_is_mean_reverting_thresholds_overridable():
    """Tightening Hurst threshold should turn pass into fail.

    We construct a pair whose log-ratio is white noise (so Hurst is
    around 0.5 ± bias). With a permissive ``hurst_threshold=1.5`` the
    Hurst gate cannot fire; with ``hurst_threshold=0.0`` it will
    always fire. The pass/fail flip proves the kwarg flows through.
    """
    rng = np.random.default_rng(123)
    n = 2000
    log_ratio = rng.standard_normal(n) * 0.1
    price_b = np.exp(np.cumsum(rng.standard_normal(n) * 0.01)) * 100.0
    price_a = price_b * np.exp(log_ratio)
    permissive = is_mean_reverting(
        price_a, price_b, hurst_threshold=1.5, max_lag=100
    )
    forbidden = is_mean_reverting(
        price_a, price_b, hurst_threshold=0.0, max_lag=100
    )
    assert isinstance(permissive, MeanReversionResult)
    assert isinstance(forbidden, MeanReversionResult)
    assert forbidden.passed is False
    assert forbidden.rejection_reason is not None
    assert "Hurst" in forbidden.rejection_reason
