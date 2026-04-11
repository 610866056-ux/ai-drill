# 2026-04-11 Engineering Hardening Update

## Summary
Completed a focused hardening pass on repository hygiene, maintainability, CI, and runtime resilience.

## Changes
1. Repository hygiene
- Removed tracked `.venv/` files from Git index (`git rm -r --cached .venv`).
- `.gitignore` already covered `.venv`, so future venv artifacts remain untracked.

2. Repository layer refactor
- Split `packages/db/repository.py` monolith into domain-specific modules:
  - `packages/db/repository_base.py`
  - `packages/db/repository_discovery.py`
  - `packages/db/repository_offer_order.py`
  - `packages/db/repository_fulfillment.py`
  - `packages/db/repository_metrics.py`
  - `packages/db/repository_improvement.py`
- Kept stable facade:
  - `packages/db/repository.py` still exports `OpportunityRepository` and `DatabaseUnavailableError`.

3. CI baseline
- Added GitHub Actions workflow:
  - `.github/workflows/ci.yml`
- CI runs unit test suite on push/PR:
  - `python -m unittest discover -s tests -v`

4. Timeout/fallback hardening
- Added LiteLLM settings:
  - `LITELLM_REQUEST_TIMEOUT_SECONDS`
  - `LITELLM_MAX_RETRIES`
- `LiteLLMRouter` now applies:
  - request timeout + retries in completion kwargs
  - hard thread-based timeout guard to prevent long blocking calls
- Added router timeout guard unit test in `tests/test_llm_router.py`.

## Validation
- Full suite passed locally after refactor/hardening:
  - `59 tests passed`.
