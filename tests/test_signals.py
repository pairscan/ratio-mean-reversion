"""Signals module tests — position-in-range + zone classification."""

from __future__ import annotations

import numpy as np
import pytest

from pairscan_rmr import (
    InsufficientDataError,
    InvalidParameterError,
    SignalState,
    classify_zone,
    current_signal,
    position_in_range,
)


def test_position_in_range_at_p5_is_zero():
    """A value sitting exactly at the P5 boundary should map to 0.0."""
    window = np.linspace(0.0, 100.0, 1001)  # P5 = 5.0, P95 = 95.0
    assert position_in_range(window, 5.0, 5.0, 95.0) == pytest.approx(0.0)


def test_position_in_range_at_p95_is_one():
    window = np.linspace(0.0, 100.0, 1001)
    assert position_in_range(window, 95.0, 5.0, 95.0) == pytest.approx(1.0)


def test_position_in_range_can_exceed_unit_interval():
    """Values outside the historical band push position past [0, 1]."""
    window = np.linspace(0.0, 100.0, 1001)
    # Far above P95 — should be > 1.
    assert position_in_range(window, 200.0, 5.0, 95.0) > 1.0
    # Far below P5 — should be < 0.
    assert position_in_range(window, -50.0, 5.0, 95.0) < 0.0


def test_position_in_range_constant_window_returns_half():
    window = np.full(100, 7.0)
    assert position_in_range(window, 7.0) == 0.5


def test_position_in_range_invalid_percentiles():
    window = np.arange(100, dtype=float)
    with pytest.raises(InvalidParameterError):
        position_in_range(window, 50.0, p_low_pct=95.0, p_high_pct=5.0)


def test_position_in_range_short_window():
    with pytest.raises(InsufficientDataError):
        position_in_range(np.array([1.0]), 1.0)


def test_classify_zone_buckets():
    assert classify_zone(0.1) == "bottom"
    assert classify_zone(0.5) == "neutral"
    assert classify_zone(0.9) == "top"


def test_classify_zone_boundary_inclusive():
    """Boundary values resolve toward the named zone, not neutral."""
    assert classify_zone(0.2, entry_low=0.2, entry_high=0.8) == "bottom"
    assert classify_zone(0.8, entry_low=0.2, entry_high=0.8) == "top"


def test_classify_zone_invalid_thresholds():
    with pytest.raises(InvalidParameterError):
        classify_zone(0.5, entry_low=0.8, entry_high=0.2)


def test_current_signal_returns_full_snapshot():
    history = np.linspace(0.0, 1.0, 100)  # ascending log-ratio
    snapshot = current_signal(history)
    assert isinstance(snapshot, SignalState)
    # Last value (1.0) is above almost the entire window → top-zone.
    assert snapshot.zone == "top"
    assert snapshot.position > 0.8
    assert snapshot.current_log_ratio == pytest.approx(1.0)


def test_current_signal_too_short():
    with pytest.raises(InsufficientDataError):
        current_signal(np.array([1.0, 2.0]))
