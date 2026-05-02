# Публикация pairscan-rmr v0.1.0 — runbook оператора

Шаги, чтобы взять локальный репозиторий из `D:\Rebalance trade\pairscan-rmr\` и выложить его на GitHub + PyPI под slug'ом `pairscan/ratio-mean-reversion`, на который уже ссылается `pairscan.io`.

Репо уже инициализирован, в нём initial commit v0.1.0, все 48 тестов + ruff lint проходят локально. Этот файл код не трогает — это только последовательность деплоя в публичный интернет.

---

## 1. Создать GitHub-репозиторий

`pairscan` — это **личный аккаунт** (https://github.com/pairscan). Организацию с таким же именем создать нельзя (у GitHub shared namespace для users и orgs), поэтому репозиторий создаём под личным аккаунтом. На URL ссылок в проде это не влияет — `github.com/pairscan/ratio-mean-reversion` работает одинаково и для user-репо, и для org-репо. Имя `ratio-mean-reversion` уже зашито в `landing.html`, `i18n.py`, всех 4 cornerstone blog-статьях, methodology и в URL'ах badge'ей в README — не переименовывай.

1. Зайди в GitHub под аккаунтом `pairscan`.
2. Перейди на https://github.com/new.
3. Настройки:
   - **Owner**: `pairscan` (user)
   - **Repository name**: `ratio-mean-reversion`
   - **Description**: `Ratio mean-reversion testing for asset pairs. Hurst exponent + ADF + walk-forward backtest.`
   - **Public**, **БЕЗ** README/license/gitignore (они уже есть локально)
4. Нажми **Create repository**.
5. Скопируй HTTPS URL: `https://github.com/pairscan/ratio-mean-reversion.git`.

---

## 2. Запушить локальный коммит

В шелле из `D:\Rebalance trade\pairscan-rmr`:

```bash
git remote add origin https://github.com/pairscan/ratio-mean-reversion.git
git push -u origin main
```

Если попросит — авторизуйся personal access token'ом (Settings → Developer settings → Personal access tokens → fine-grained, scope: `contents=write` только на этот репо).

После push:

- Проверь, что **Tests** badge в README ещё не зелёный (Actions ещё не запускались — это нормально, позеленеет после следующего push'а).
- Зайди на https://github.com/pairscan/ratio-mean-reversion/actions и убедись, что workflow появился с job'ом "Tests".

---

## 3. Тэг и GitHub Release v0.1.0

Workflow `publish.yml` срабатывает на `release: published` и использует **PyPI trusted publishing (OIDC)**, поэтому никаких API-токенов хранить не надо. Чтобы trusted publishing заработал, надо сначала зарегистрировать проект на PyPI (следующий шаг), но сам release — чисто на GitHub.

```bash
git tag -a v0.1.0 -m "v0.1.0 — initial public release"
git push origin v0.1.0
```

Затем на GitHub:

1. https://github.com/pairscan/ratio-mean-reversion/releases/new
2. **Choose a tag**: `v0.1.0` (уже создан, выпадашка его подберёт)
3. **Release title**: `v0.1.0 — initial public release`
4. **Description**: вставь запись v0.1.0 из `CHANGELOG.md` (всё между `## [0.1.0]` и разделителем `---`).
5. **Set as a pre-release** если хочешь soft launch; убери галку для stable. Для первого релиза "stable" нормально — версия `0.1.0` сама по себе сигналит beta.
6. Нажми **Publish release**.

Action `publish.yml` *попытается* запуститься но упадёт с permissions error — пока не сделан шаг 5 ниже. Это ожидаемо — перезапустишь его потом.

---

## 4. Зарезервировать имя на PyPI

PyPI выдаёт имена по принципу first-come-first-serve, так что сделай это даже если ещё не готов к полной публикации.

1. Создай / залогинься в PyPI-аккаунт на https://pypi.org/account/login/.
2. Сконфигурь trusted publisher **до** того как что-то загружать:
   - Перейди на https://pypi.org/manage/account/publishing/
   - Нажми **Add a new pending publisher**
   - **PyPI Project Name**: `pairscan-rmr`
   - **Owner**: `pairscan` (это твой GitHub username — поле принимает и users, и orgs одинаково)
   - **Repository name**: `ratio-mean-reversion`
   - **Workflow name**: `publish.yml`
   - **Environment name**: оставить пустым (на environment'ы не гейтим)
   - Нажми **Add**

Это резервирует имя `pairscan-rmr` и говорит PyPI доверять workflow `publish.yml` в репо `pairscan/ratio-mean-reversion`. API-токены не нужны — авторизация через OIDC.

---

## 5. Запустить publish workflow

1. Перезапустить упавший publish workflow из шага 3, ИЛИ
2. Сделать release v0.1.1 если были любые изменения после тэга (рекомендуемый путь — чище чем перезапуск):

```bash
git tag -a v0.1.1 -m "v0.1.1 — first PyPI publish"
git push origin v0.1.1
```

Создай release на `v0.1.1` (тот же flow что и в шаге 3), и workflow:

1. Соберёт wheel + sdist (локально проверено — артефакты лежат в `dist/` после `python -m build`)
2. Загрузит на PyPI через OIDC (токен не нужен из-за шага 4)

Через ~2 минуты:

```bash
pip install pairscan-rmr
python -c "import pairscan_rmr; print(pairscan_rmr.__version__)"
```

должно вывести `0.1.1`.

---

## 6. Обновить prod `pairscan.io` после публикации

Сайт уже линкует на `github.com/pairscan/ratio-mean-reversion` — эти ссылки превратятся из 404 в живые в момент успеха шага 2. Поищи `ratio-mean-reversion` в `i18n.py`, `landing.html`, blog-статьях и `methodology.html` чтобы spot-check'нуть, что все ссылки резолвятся:

```bash
grep -rn "ratio-mean-reversion" /d/Rebalance\ trade/.claude/worktrees/jovial-bohr-a32206/src/ /d/Rebalance\ trade/.claude/worktrees/jovial-bohr-a32206/content/
```

Изменения в коде не нужны, если только не решишь сменить URL на release-страницу (типа `/releases/v0.1.0`).

---

## 7. Настройки репозитория на GitHub (one-time, после первого push)

Согласно playbook Часть 20.6, настроить:

**Settings → General**
- About / topics: `pairs-trading`, `mean-reversion`, `quant`, `python`, `hurst-exponent`, `adf-test`, `backtest`
- Website: `https://pairscan.io/methodology`
- Default branch: `main` (уже)

**Settings → Features**
- Wikis: off (README + CHANGELOG покрывают доку)
- Issues: on
- Discussions: on (low-volume Q&A от quant-аудитории)
- Projects: off

**Settings → Pull Requests**
- Allow squash merging only (чище история)
- Automatically delete head branches: on

**Settings → Branches → Branch protection rules** (после релиза v0.1.0):
- Branch name pattern: `main`
- Require pull request reviews before merging: 1 approval (как соло-мейнтейнер будешь self-approving, пока контрибьюторов нет — это норм; поставь 0 если блокирует)
- Require status checks: минимум `Tests / test (ubuntu-latest, 3.11)`
- Require branches to be up to date before merging: on

---

## Sanity-скрипт (запустить локально перед push)

```bash
cd "D:/Rebalance trade/pairscan-rmr"
python -m pip install -e ".[dev]"
python -m ruff check src tests           # all checks passed
python -m pytest --cov=pairscan_rmr -q   # 48 passed, 91% coverage
python -m build                          # билдит wheel + sdist
python examples/01_quick_start.py        # end-to-end на синтетических данных
```

Если что-то из этого падает — **не пушить**.

---

## Откат / yank если что-то пошло не так

PyPI:
1. https://pypi.org/manage/project/pairscan-rmr/
2. Releases → Yank release на проблемной версии. Yanked-релизы остаются устанавливаемыми только явно (`pip install pairscan-rmr==0.1.0`), но `pip install pairscan-rmr` без версии их пропустит.

GitHub:
1. https://github.com/pairscan/ratio-mean-reversion/releases
2. Edit release → "Set as pre-release" или удалить полностью.
3. Тэг останется, если не сделать ещё `git push --delete origin v0.1.0`.

Для багов корректности данных (например регрессия lookahead каким-то образом залетает в main): сразу yank на PyPI, потом выпустить v0.1.x patch с фиксом и regression-тестом, который этот баг ловит.
