# Contributing

Thanks for your interest in contributing to `pairscan-rmr`. This document covers
how to set up your dev environment, what makes a good PR, and what's out of scope.

## Status

This project is **pre-release**. v0.1.0 has not shipped yet. The most useful
contribution right now is design feedback via GitHub Issues with the `discussion`
label — see the README for specific topics where input is welcome.

Code-level contributions become more useful after v0.1.0 is published.

## Development setup (after v0.1.0)

```bash
git clone https://github.com/pairscan/ratio-mean-reversion.git
cd ratio-mean-reversion
python3.10 -m venv .venv
source .venv/bin/activate  # on Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Running tests

```bash
# Run all tests
pytest

# With coverage
pytest --cov=pairscan_rmr --cov-report=term-missing

# Just the no-lookahead tests (these must always pass before merging)
pytest tests/test_no_lookahead.py -v
```

## Linting and type checking

```bash
ruff check src tests
mypy src
```

Both must pass before a PR is merged.

## What makes a good PR

- **Tests for new behavior.** No PR adding a new function will be merged without tests.
- **Numerical correctness over speed.** Vectorize where reasonable, but never
  sacrifice correctness for performance.
- **No new dependencies in core.** New deps go in `[examples]` or `[dev]` extras only.
- **Type hints on all public APIs.** mypy strict mode passes.
- **Docstrings on all public functions.** NumPy-style docstrings preferred.

## What's out of scope

Please don't open PRs for:

- Data fetching adapters (ccxt wrappers, yfinance helpers, etc.) — belongs outside this lib
- Multi-pair screening logic — belongs in the commercial product at pairscan.io
- Strategy variants beyond ratio mean-reversion — different library
- Performance optimizations that sacrifice numerical correctness
- Adding cryptocurrency-specific assumptions to filters (the math should work
  on any asset class)

If you're not sure whether something is in scope, open an issue first to discuss.

## Issue labels

- `discussion` — design feedback, methodology questions, scope discussions
- `bug` — something is broken
- `enhancement` — new feature within existing scope
- `documentation` — README/docs improvements
- `good first issue` — simple, well-defined tasks for new contributors

## Code of conduct

Be kind, be technical, focus on the work. Personal attacks and bad-faith
arguments lead to ban with no warning. Disagreement on technical merits is
welcome and encouraged.

## Questions?

Open an issue or email hello@pairscan.io.
