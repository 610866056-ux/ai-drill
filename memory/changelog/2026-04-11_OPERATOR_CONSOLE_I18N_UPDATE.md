# 2026-04-11 Operator Console i18n Update

## Summary
- Added bilingual support (English / Chinese) to the operator console.

## What changed
- Added language selector to `apps/api/src/static/operator-console.html`.
- Added in-page i18n dictionary and runtime language switching logic.
- Localized:
  - page title and hero section
  - panel titles and labels
  - form labels, options, placeholders, and submit buttons
  - table headers
  - action log prefixes and workflow result messages
  - status values returned by backend (`approved`, `pending_review`, `draft`, `new`, `in_review`, dependency health states)
- Added browser-language auto-detection for initial language.

## Validation
- Existing backend and API tests remain green (`python -m unittest discover -s tests -v`).
