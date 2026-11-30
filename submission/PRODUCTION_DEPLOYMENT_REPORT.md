# Production Deployment Report

**Updated:** 2026-11-30 00:48 Asia/Hebron
**Status:** Frontend Production deployment verified; overall product is PARTIALLY READY.
**Deployed source commit:** `50bda3d637a5d1903b2a5efb18c1edc3052fac6b`

## Deployment

- Frontend: https://unishield-ai-frontend-demo.vercel.app/
- Backend: https://unishield-ai-backend-demo.vercel.app/
- Health: https://unishield-ai-backend-demo.vercel.app/health
- New Production deployment: `dpl_2x2XZAGKK1jr6KJS6u2CNZ5HkRrs`; Vercel reported `READY`, target `production`; alias points to the public frontend URL.
- Live smoke: frontend GET 200; backend health GET 200; browser loaded the public application and completed an assessment/AI flow.

## Change and root cause

The Vercel Production `VITE_FIREBASE_API_KEY` was stale relative to the current registered Firebase Web App configuration, despite matching the former local value. The Firebase app/project IDs were already correct. Updated the single Vercel Production variable to the key retrieved from Firebase app config (the public Firebase web key) with Vercel variable type `config`; updated the corresponding local ignored `frontend/.env.local` value. No other Production variable was changed. A fresh environment pull was compared in memory and matched the official Firebase config. Site key presence, app/project IDs and `VITE_API_URL` were also confirmed without printing values.

The newly built public JS bundle was fetched and compared in memory. It contains the expected Firebase key/config, Enterprise site key and backend URL; no localhost/127.0.0.1 API URL was found.

## Live feature verification

- Browser App Check diagnostics: token returned using `recaptcha-enterprise`.
- `ONLY_IN_CLOUD` diagnostic: passed; source shown as `CLOUD_ONLY`.
- AI Analyst returned an actual Firebase response grounded in observed example.com HSTS/CSP findings and evidence.
- Live scanner assessment of `https://example.com`: completed; status 200, score 75/100, six missing-header findings.

## Not verified / not claimed

- `ONLY_ON_DEVICE` timed out after 120 seconds during Chrome model initialization/download (53% displayed). No on-device response verified; no Gemini Nano version exposed by the browser.
- Hybrid on-device-to-cloud fallback was not proven. Cloud inference and App Check were independently verified.
- Backend was not redeployed; its existing public deployment returned health 200.
- Firebase Console read-only check showed Spark and November 2026 project cost No-cost. Vercel account plan and detailed AI usage were not inspected. No billing, card, plan or Firebase settings changed.
- Vercel did not display a source Git SHA in CLI output. Deployment was created from the local working-tree code at the stated HEAD. `main`/backup remained unchanged.

## Build/test evidence

Frontend 38/38 tests, typecheck, and production build passed (1,594 modules); backend 78 tests passed with one deprecation warning. Full logs are summarized in `FINAL_TEST_EVIDENCE.md`.
# Follow-up deployment status — 2026-11-30 20:55 Asia/Hebron

- No deployment was attempted: `vercel whoami` could not reach `api.vercel.com` because its hostname did not resolve. GitHub remote lookup and current public endpoint checks were likewise blocked by DNS before HTTP.
- A narrow diagnostic UI source change is local and verified by tests/build, but is not committed or deployed. `git add` was blocked because the workspace denied creation of `.git/index.lock`; no staging, commit, or push occurred.
- Do not treat earlier Production status as a verification of this changed source. The existing deployment was not modified in this follow-up.
