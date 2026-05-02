# Changelog

All notable changes to `pairscan-rmr` will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] — 2026-05-02

### Added

- `filters.py` — Hurst exponent (R/S analysis), ADF test, range width, alternating touches, and `is_mean_reverting()` combined predicate
- `signals.py` — `position_in_range`, `classify_zone`, `current_signal` for live signal-state computation
- `backtest.py` — `walk_forward_backtest` engine with no-lookahead guarantees (rolling-window percentiles, ≥ 1-bar execution lag)
- `exceptions.py` — `PairscanError` hierarchy: `InsufficientDataError`, `AlignmentError`, `InvalidParameterError`
- `tests/test_no_lookahead.py` — three integration probes that fail loudly when lookahead bias creeps back in
- `tests/test_filters.py`, `tests/test_signals.py`, `tests/test_backtest.py` — unit-level coverage for each module
- `examples/01_quick_start.py` — five-minute synthetic walkthrough
- `examples/02_synthetic_series.py` — OU vs GBM vs random-walk classifier check
- `examples/03_real_crypto_pair.py` — ETH/BTC end-to-end via `ccxt` (`[examples]` extras)
- `examples/04_walk_forward_explained.py` — side-by-side naive in-sample vs honest walk-forward to make lookahead bias concrete
- GitHub Actions CI: tests on Linux/macOS/Windows × Python 3.10/3.11/3.12; PyPI publish on release
- Full type hints throughout, ruff lint config, MIT license

### Notes

This is the first public release. The math is from Hurst (1951), Dickey & Fuller (1979), and Gatev/Goetzmann/Rouwenhorst (2006) — none of it is novel. The contribution is a small, well-tested library that does one thing (single-pair mean-reversion testing + walk-forward backtest) without lookahead, plus the regression-test scaffolding to keep it honest as the codebase grows.

---

## [0.0.0.dev0] — 2026-04-30

### Added

- Initial repository structure
- LICENSE (MIT)
- pyproject.toml with project metadata
- README.md with pre-release notice and roadmap
- This CHANGELOG

### Status

Pre-development scaffolding only — no functional code.
