# BUG-01: Language toggle and plain-language explanations in RO/EN not wired to panels/modals (R-044, T-37)

- **Requirement:** `R-044` (Plain-language explanations in Romanian and English, language toggle and dark mode)
- **Task / Owner:** `T-37` / `p3`
- **Commit:** `715892f` (`git rev-parse --short origin/dev`)
- **Status:** closed (fixed in `f5aecd3`, verified on port 3005 at `9b42794`)

## Steps to Reproduce
1. Start the frontend dev server against mocks: `cd frontend && npm run dev` (with `PORT=3005`, serving at `http://127.0.0.1:4005`).
2. Open `http://127.0.0.1:4005/` (default language is `ro` / `🇷🇴 RO`).
3. Search for `E-0451` and click `LES 0.4kV PT 1234 -> CD 31` to open `AssetDetailPanel`.
4. Observe the "Factori De Încredere" section.
5. Click the language toggle button (`🇷🇴 RO` -> `🇬🇧 EN`).
6. Observe `AssetDetailPanel` headings/labels (`Scor Încredere GIS (Trust)`, `Factori De Încredere`, `Dovezi`, `Discrepanțe`, `Atribute`).

## Expected
- In Romanian (`ro`) mode, plain-language trust explanations are shown in Romanian (e.g., `translateExplanation()` in `frontend/src/app/theme/i18n.ts` translates `"Work order WO-2291 says the cable was moved"` to `"Ordinul de lucru WO-2291 ..."`).
- Switching the language toggle to English (`en`) translates the UI panels (`AssetDetailPanel`, `DashboardModal`, `ReviewQueueModal`, `LegendLayerControl`, `TracePanel`, `HeatmapToggle`) into English (e.g., `GIS Trust Score`, `Trust Factors & Explanations`).

## Actual
- In `ro` mode, `AssetDetailPanel` displays `"Work order WO-2291 says the cable was moved"` in English; `translateExplanation` from `frontend/src/app/theme/i18n.ts` is never imported or called anywhere.
- In `en` mode, only header buttons in `App.tsx` change to English; `AssetDetailPanel` and all other panels/modals remain hardcoded in Romanian (no `language` prop or `getTranslation` usage).

## Console / Test Errors
- Playwright `tests/e2e/specs/frontend-reqs.spec.ts` (`R-044`):
  - `Error: expect(locator).toBeVisible() failed — Locator: getByText(/Ordinul de lucru WO-2291/i) — element(s) not found`
- Vite dev server proxy errors when backend is not running (expected in mock-only mode): `http proxy error: /api/* connect ECONNREFUSED 127.0.0.1:3005`.
- MapLibre console warn: `Unable to perform style diff: Style is not done loading.. Rebuilding the style from scratch.`
