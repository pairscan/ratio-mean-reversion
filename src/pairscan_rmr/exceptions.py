"""Custom exception types for pairscan-rmr.

Kept narrow on purpose — callers can catch :class:`PairscanError` to
treat any library-level failure as a single category, or catch the
specific subclass when they want to react differently to e.g. short
input vs misaligned arrays.
"""

from __future__ import annotations


class PairscanError(Exception):
    """Base exception for pairscan-rmr."""


class InsufficientDataError(PairscanError):
    """Series too short for the requested operation.

    Raised by Hurst / ADF / backtest when ``len(series)`` is below the
    minimum implied by the requested ``max_lag`` or ``lookback_days``.
    """


class AlignmentError(PairscanError):
    """Two series have incompatible shapes or alignment.

    The library never tries to silently re-index — callers are expected
    to feed in two arrays with the same length (typically aligned daily
    closes). If they don't match, this is a programmer error, not data.
    """


class InvalidParameterError(PairscanError):
    """A parameter is out of valid range.

    Used for percentile bounds outside ``[0, 100]``, negative ``fee_pct``,
    ``entry_low >= entry_high``, etc. — any precondition the public API
    documents but can't express in the type system.
    """
