# Publishing pairscan-rmr v0.1.0 — operator runbook

These are the steps to take the local repo at `D:\Rebalance trade\pairscan-rmr\` and put it on GitHub + PyPI under the `pairscan/ratio-mean-reversion` slug that `pairscan.io` already links to.

The repo is already initialized, has the v0.1.0 initial commit, and all 48 tests + ruff lint pass locally. Nothing in this file modifies code — it's purely the deploy-to-public-internet sequence.

---

## 1. Create the GitHub repository

The org `pairscan` and repo name `ratio-mean-reversion` are already referenced in `landing.html`, `i18n.py`, all four cornerstone blog articles, the methodology page, and the README's badge URLs. Don't rename — just match the existing slug.

1. Sign in to GitHub as the org owner (or the user account if `pairscan` org doesn't exist yet — in that case **create the org first** at https://github.com/organizations/new, free tier, just `pairscan` as the name).
2. Go to https://github.com/organizations/pairscan/repositories/new (or https://github.com/new if using a personal account).
3. Settings:
   - **Owner**: `pairscan` (org) or your username
   - **Repository name**: `ratio-mean-reversion`
   - **Description**: `Ratio mean-reversion testing for asset pairs. Hurst exponent + ADF + walk-forward backtest.`
   - **Public**, **no** README/license/gitignore (we already have them locally)
4. Click **Create repository**.
5. Copy the HTTPS URL: `https://github.com/pairscan/ratio-mean-reversion.git`.

---

## 2. Push the local commit

From a shell in `D:\Rebalance trade\pairscan-rmr`:

```bash
git remote add origin https://github.com/pairscan/ratio-mean-reversion.git
git push -u origin main
```

Authenticate with a personal access token if prompted (Settings → Developer settings → Personal access tokens → fine-grained, scope: contents=write on this one repo).

After the push:

- Verify the **Tests** badge in the README isn't yet green (no Actions run yet — that's expected, it'll go green after the next push).
- Visit https://github.com/pairscan/ratio-mean-reversion/actions and confirm the workflow appears with the "Tests" job.

---

## 3. Tag and create the v0.1.0 GitHub Release

The `publish.yml` workflow fires on `release: published` and uses **PyPI trusted publishing (OIDC)**, so no API token is stored anywhere. To make trusted publishing work, you have to register the project on PyPI first (next step), but the release itself is GitHub-only.

```bash
git tag -a v0.1.0 -m "v0.1.0 — initial public release"
git push origin v0.1.0
```

Then on GitHub:

1. https://github.com/pairscan/ratio-mean-reversion/releases/new
2. **Choose a tag**: `v0.1.0` (already exists, drop-down picks it up)
3. **Release title**: `v0.1.0 — initial public release`
4. **Description**: paste the v0.1.0 entry from `CHANGELOG.md` (everything between `## [0.1.0]` and the `---` divider).
5. **Set as a pre-release** if you want a soft launch; uncheck to mark stable. For the first release, "stable" is fine — the `0.1.0` version itself signals beta.
6. Click **Publish release**.

The `publish.yml` Action will *try* to fire but will fail with a permissions error until step 5 below. That's expected — you'll re-run it.

---

## 4. Reserve the name on PyPI

PyPI hands out names first-come-first-serve, so do this even if you're not ready for a full publish.

1. Make / log into your PyPI account at https://pypi.org/account/login/.
2. Configure trusted publisher BEFORE uploading anything:
   - Go to https://pypi.org/manage/account/publishing/
   - Click **Add a new pending publisher**
   - **PyPI Project Name**: `pairscan-rmr`
   - **Owner**: `pairscan` (or your GitHub username)
   - **Repository name**: `ratio-mean-reversion`
   - **Workflow name**: `publish.yml`
   - **Environment name**: leave blank (we don't gate on environments)
   - Click **Add**

This reserves the name `pairscan-rmr` and tells PyPI to trust the `publish.yml` workflow on the `pairscan/ratio-mean-reversion` repo. No API token needed; OIDC handles auth.

---

## 5. Trigger the publish workflow

1. Re-run the failed publish workflow from step 3, OR
2. Cut a v0.1.1 release if you've made any post-tag changes (recommended path — it's cleaner than re-running):

```bash
git tag -a v0.1.1 -m "v0.1.1 — first PyPI publish"
git push origin v0.1.1
```

Then create a release on `v0.1.1` (same flow as step 3) and the workflow will:

1. Build the wheel + sdist (we tested this locally — output sits in `dist/` after `python -m build`)
2. Upload to PyPI via OIDC (no token needed because of step 4)

After ~2 minutes:

```bash
pip install pairscan-rmr
python -c "import pairscan_rmr; print(pairscan_rmr.__version__)"
```

should print `0.1.1`.

---

## 6. Update production `pairscan.io` once published

The site already links to `github.com/pairscan/ratio-mean-reversion` — those links go from 404 to live the moment step 2 succeeds. Search for `ratio-mean-reversion` in `i18n.py`, `landing.html`, blog articles, and `methodology.html` to spot-check that all links resolve:

```bash
grep -rn "ratio-mean-reversion" /d/Rebalance\ trade/.claude/worktrees/jovial-bohr-a32206/src/ /d/Rebalance\ trade/.claude/worktrees/jovial-bohr-a32206/content/
```

No code changes needed unless you decide to bump the URL to point at a release page (e.g. `/releases/v0.1.0`).

---

## 7. Repo settings on GitHub (one-time, after first push)

Per playbook Часть 20.6, configure:

**Settings → General**
- About / topics: `pairs-trading`, `mean-reversion`, `quant`, `python`, `hurst-exponent`, `adf-test`, `backtest`
- Website: `https://pairscan.io/methodology`
- Default branch: `main` (already)

**Settings → Features**
- Wikis: off (README + CHANGELOG cover docs)
- Issues: on
- Discussions: on (low-volume Q&A from quant audience)
- Projects: off

**Settings → Pull Requests**
- Allow squash merging only (cleanest history)
- Automatically delete head branches: on

**Settings → Branches → Branch protection rules** (after v0.1.0 ships):
- Branch name pattern: `main`
- Require pull request reviews before merging: 1 approval (will be self-approving as solo maintainer until contributors exist — that's fine, set to 0 if it blocks you)
- Require status checks: `Tests / test (ubuntu-latest, 3.11)` minimum
- Require branches to be up to date before merging: on

---

## Quick sanity script (run locally before push)

```bash
cd "D:/Rebalance trade/pairscan-rmr"
python -m pip install -e ".[dev]"
python -m ruff check src tests           # all checks passed
python -m pytest --cov=pairscan_rmr -q   # 48 passed, 91% coverage
python -m build                          # builds wheel + sdist
python examples/01_quick_start.py        # runs end-to-end on synthetic data
```

If any of these fail, do not push.

---

## Rollback / yank if something's wrong

PyPI:
1. https://pypi.org/manage/project/pairscan-rmr/
2. Releases tab → Yank release on the bad version. Yanked releases are still installable explicitly (`pip install pairscan-rmr==0.1.0`) but `pip install pairscan-rmr` will skip them.

GitHub:
1. https://github.com/pairscan/ratio-mean-reversion/releases
2. Edit release → "Set as pre-release" or delete entirely.
3. Tag stays unless you also `git push --delete origin v0.1.0`.

For data-correctness bugs (e.g. lookahead regression somehow lands in main): yank PyPI immediately, then ship a v0.1.x patch with the fix and the regression test that catches it.
