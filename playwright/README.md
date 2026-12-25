# Playwright tests

Tests for [ParaBank](https://parabank.parasoft.com/parabank/), a public demo bank.
QA-Pilot writes them into `tests/generated/`.

```bash
npm ci
npx playwright install chromium
npx playwright test --project=chromium
```
