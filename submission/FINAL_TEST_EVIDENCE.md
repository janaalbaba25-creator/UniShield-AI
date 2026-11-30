# UniShield AI — Final Test Evidence

**Verification timestamp:** 2026-11-30 21:52 Asia/Hebron
**Branch:** `vercel-deployment`
**Scope:** latest local source/tests plus read-only post-deployment HTTP and bundle checks. Earlier dated sections are retained as history; the final addenda supersede their statuses where noted.

## Frontend

| Check | Command / setup | Result |
|---|---|---|
| TypeScript | `cd frontend; npm run typecheck` | Passed, exit 0. |
| Unit tests | `cd frontend; npm test` | Passed: 35 tests in 3 files (API 8, AI 17, Firebase 10). |
| Production config guard | `cd frontend; npm run build` with the existing local `.env.local` value pointing at loopback | Rejected as intended: `Production assessment API must use https://unishield-ai-backend-demo.vercel.app.` This prevents local API configuration from silently entering a production build. |
| Production build | Same build with process-only `VITE_API_URL=https://unishield-ai-backend-demo.vercel.app`; prior process value restored immediately afterward | Passed: TypeScript build and Vite production build; 1,594 modules transformed. No `.env.local` edit. |
| Built bundle audit | Inspected the generated JavaScript bundle | Expected backend origin present. `http://localhost:8000`, `http://127.0.0.1:18001`, `http://127.0.0.1:8000`, `/api/test-target-scan`, `Security Test Lab`, and an App Check debug-token assignment were absent. These results concern this local artifact only. |

Relevant frontend tests in `frontend/src/services/api.test.ts` cover development-only fallback, missing production configuration, optional trailing slash, and rejection of localhost, loopback, and an unrelated host. They do not inspect a remote Vercel build.

## Backend

| Check | Command / setup | Result |
|---|---|---|
| Full backend suite | `cd backend; .venv\\Scripts\\python.exe -m pytest -q` with loopback access allowed for the fixture | Passed: **76 passed**, 1 warning, 7.09 seconds. |
| Origin rejection regression | `pytest -q tests/test_target_integration.py::test_custom_profile_updates_actual_response_and_dashboard_origin_is_checked -vv` | Passed with loopback access: forged `Origin: http://attacker.invalid` receives HTTP 403; legitimate local control origin updates the live fixture. |

The first focused rerun without loopback permission failed at socket connect with Windows `WinError 10013` before reaching the test handler. This was an execution-environment socket restriction, not an application response. Re-running the same test with local loopback permission passed. The complete suite then passed. The one warning is Starlette's deprecation warning for using `httpx` through `TestClient`.

No scanner code was changed in this verification pass. The passing backend suite exercises the existing public-target, DNS/redirect/TLS/response-limit and local fixture protections; this is automated test evidence, not a live public-target assessment.

## Live services and inference

- Public frontend/backend reachability and Vercel environment variables: **not verified**. The preceding safe DNS/connectivity check could not resolve the deployment hostnames; the instruction to stop retrying after DNS failure was followed.
- Real Firebase Cloud inference: **not tested**; no inference request was sent.
- Real on-device inference and actual `inferenceSource`: **not tested**; no supported browser/model response was collected.
- Production App Check registration, provider, enforcement, and token exchange: **not verified**; no Firebase setting was inspected or changed in this run.
- Production scan or Quantum assessment: **not run**; there is no new live finding evidence from this run.
- Deployment, commit, and push: **not performed**.

## Interpretation

Local frontend checks and the complete backend suite pass. The production API configuration is now guarded in source and a locally configured production build was inspected. These checks do not establish the remote Vercel environment or current public availability, nor do they prove Firebase inference or App Check. The release gate therefore remains **NOT READY** for a verified public hybrid-AI submission.

## Public Firebase configuration verification — 2026-11-28 14:26 UTC

### Source evidence

`frontend/src/services/firebase.ts` initializes Firebase only when the following three variables are truthy: `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_PROJECT_ID`, `VITE_FIREBASE_APP_ID`. The Firebase Web config object also reads `VITE_FIREBASE_AUTH_DOMAIN`, `VITE_FIREBASE_STORAGE_BUCKET`, and `VITE_FIREBASE_MESSAGING_SENDER_ID`. The root `.env.example` documents all six names. `VITE_RECAPTCHA_ENTERPRISE_SITE_KEY` is an optional App Check provider input in source, but is required to initialize the configured Enterprise provider path; `VITE_RECAPTCHA_V3_SITE_KEY` is also supported by source but explicitly rejected for Firebase AI Logic cloud readiness.

The production error shown by the owner is the exact `getFirebaseAI()` no-app error. Given the current source, it means no app was initialized in that deployed JS context. The likely configuration cause is one or more of the three initialization gate variables missing/empty; the browser error cannot distinguish their individual names or exclude a stale deployed bundle.

### Local configuration evidence (values withheld)

- All six `VITE_FIREBASE_*` web-app variables are present and non-empty in local `frontend/.env.local`.
- In-memory matching confirmed local `VITE_FIREBASE_PROJECT_ID` and `VITE_FIREBASE_APP_ID` match Firebase project `unishield-ai` and its registered `UniShield AI Web` app. No key, token, or config value was printed.
- Neither `VITE_RECAPTCHA_ENTERPRISE_SITE_KEY` nor `VITE_RECAPTCHA_V3_SITE_KEY` is set in local `.env.local`.
- Local presence does not imply that any variable exists in Vercel Production.

### Vercel and Preview results

- Vercel CLI 67.0.0 is installed. `vercel whoami` returned a network error because `api.vercel.com` DNS resolution failed. The command did not reveal remote project environment variables.
- Production variable status for every name below: **NOT VERIFIABLE** (not safely classifiable as present, missing, or incorrect). Vercel Production was **not corrected**.
- Preview deployment: **not created or tested**. The Vercel API was unreachable, and required preview configuration could not be verified.
- Public Firebase initialization: owner reports failure in the deployed app; no live bundle/API access was available to independently reproduce or correct it.

### Exact Vercel variable names and manual action

In Vercel Dashboard, open the existing `unishield-ai-frontend-demo` project → **Settings → Environment Variables**. Check the **Production** scope without copying values to chat. Configure the following six names using the corresponding values from Firebase Console → project `unishield-ai` → Project settings → General → Your apps → `UniShield AI Web`:

1. `VITE_FIREBASE_API_KEY`
2. `VITE_FIREBASE_AUTH_DOMAIN`
3. `VITE_FIREBASE_PROJECT_ID`
4. `VITE_FIREBASE_STORAGE_BUCKET`
5. `VITE_FIREBASE_MESSAGING_SENDER_ID`
6. `VITE_FIREBASE_APP_ID`

For cloud AI/App Check, separately inspect App Check registration for this Web app and configure `VITE_RECAPTCHA_ENTERPRISE_SITE_KEY` only with the site key for the registered production domains and configured Enterprise provider. Do not use a debug token or put a secret credential in frontend variables. `VITE_API_URL` must retain the existing backend origin `https://unishield-ai-backend-demo.vercel.app`; do not replace it. Keep `VITE_UNISHIELD_LOCAL_TEST_MODE` scoped to local development.

For a safe Preview verification, first add the same six public Firebase web config values (plus the correctly registered Preview-domain Enterprise site key if App Check is ready) to the **Preview** scope, keeping the existing API URL. Create a Preview deployment only after Vercel access is available. Test initialization, App Check token return, then real Cloud and On-device requests independently; record only Firebase-confirmed `inferenceSource`. Test Hybrid/fallback only when the two paths and project policy allow it. Do not promote to Production until Preview succeeds. The remote Production variables are not confirmed missing by this audit; these names are the exact required set to inspect and configure.

### Requested outcome matrix

| Path / status | Result |
|---|---|
| Vercel Production corrected | **No** — inaccessible; not claimed. |
| Preview tested | **No** — not deployed. |
| Real Cloud inference | **Not tested** — no request sent. |
| Real On-device inference | **Not tested** — no browser/model test performed. |
| Real Hybrid/fallback | **Not tested**. |
| Production App Check ready | **Not verified**; local site-key config is absent and Firebase Console was not accessed. |
| Paid service/billing activated | **No**. |

## Follow-up: public App Check failure — 2026-11-28 15:12 UTC

- Installed frontend Firebase SDK: `firebase@12.19.0` (`npm ls firebase --depth=0`).
- Source trace: `frontend/src/services/firebase.ts` initializes Firebase from the six public web config variables; App Check is initialized only if an Enterprise or v3 site key is present. The AI Logic cloud readiness gate accepts Enterprise or local loopback debug only; it rejects reCAPTCHA v3. `frontend/src/services/ai.ts` uses the same Firebase app via `getFirebaseAI(false)` and blocks cloud mode until the App Check token/provider gate passes.
- All six Firebase web config names are non-empty locally, and local project/app identifiers match the existing Firebase project/app. Values were checked in memory only and not printed. Neither local site-key variable is set.
- Production Vercel state remains **NOT VERIFIABLE**. Vercel CLI `whoami` failed on DNS for `api.vercel.com`; public frontend and backend health reads were inaccessible. The CLI failure contains no remote environment-variable result. No additional network retries were attempted.
- The user-reported message indicates App Check is unavailable, but its exact wording does not match the current source string for the no-provider case. It therefore cannot establish the exact missing production variable or whether the deployed bundle matches this branch.
- Production corrected: **No**. Preview deployed/tested: **No**. Real App Check token: **Not verified**. Real Cloud inference: **Not tested**. Real on-device inference: **Not tested**. Real Hybrid/fallback: **Not tested**. Billing/payment activated: **No**.

### Consolidated manual setup required when Vercel access is available

In Firebase Console for project `unishield-ai`, open **Project settings → General → Your apps → UniShield AI Web** and use the displayed Web configuration to verify/set these exact Vercel variable names. The values must be copied directly from that registered Web app, without sharing them in chat:

- `VITE_FIREBASE_API_KEY`
- `VITE_FIREBASE_AUTH_DOMAIN`
- `VITE_FIREBASE_PROJECT_ID`
- `VITE_FIREBASE_STORAGE_BUCKET`
- `VITE_FIREBASE_MESSAGING_SENDER_ID`
- `VITE_FIREBASE_APP_ID`

In Firebase Console **App Check → Apps**, verify/register that same Web app with reCAPTCHA Enterprise. Ensure its site key allows the Preview and production frontend hostnames. In the Vercel `unishield-ai-frontend-demo` project, add that **site key only** as `VITE_RECAPTCHA_ENTERPRISE_SITE_KEY` in Preview first; never place the Enterprise secret key in browser configuration. Keep `VITE_API_URL` at the existing backend origin and keep local Test Lab flags out of Preview/Production. If any step prompts to activate billing, upgrade from Spark, or add a payment method, stop; do not proceed.

Deploy a Preview after these values are set. In the diagnostics screen, first confirm an App Check token is actually returned, then run Cloud `ONLY_IN_CLOUD`; independently run `ONLY_ON_DEVICE` in supported desktop Chrome if a model is available; then test hybrid and confirm Firebase's returned `inferenceSource`. Capture the Preview result before changing Production. The report's exact evidence and release gate remain that no such tests have yet run.

## App Check token readiness regression fix — 2026-11-28 15:31 UTC

### Code change

`frontend/src/services/firebase.ts` now marks App Check ready only after the installed SDK's `getToken(appCheck)` resolves with a non-empty token string. It uses the SDK cache when a valid token is available; `isTokenAutoRefreshEnabled: true` remains set for the Enterprise provider. This avoids a forced fresh reCAPTCHA assessment on every page load. A rejected request or empty token keeps the gate closed and reports a sanitized error. `onTokenChanged()` remains registered to track token changes/refreshes. App Check is initialized with the exact Firebase `app` object that `getFirebaseAI()` later supplies to Firebase AI Logic. Production still selects `ReCaptchaEnterpriseProvider(env.VITE_RECAPTCHA_ENTERPRISE_SITE_KEY)`; there is no debug-provider production path.

### Added tests

`frontend/src/services/firebase.test.ts` now asserts that the Enterprise provider receives the configured site key, App Check uses the Firebase default app, readiness stays pending until the SDK token request returns a token, an empty token does not verify readiness, and a rejected Enterprise exchange keeps cloud inference blocked. These tests mock SDK behavior; they are not real App Check evidence.

### Actual local results

- Frontend TypeScript check: **passed**.
- Frontend Vitest: **38 passed, 0 failed** (API 8, AI 17, Firebase 13).
- Production build: **passed**, 1,594 modules transformed; process-only API URL override used and restored. No local `.env.local` change.
- Backend suite was not rerun in this App Check-only change; its latest run remains 76 passed from the prior verification.
- `vercel ls` produced no usable response, and the prior `vercel whoami` attempt failed resolving `api.vercel.com`. The public frontend/backend could not be accessed through the available web reader either. No additional retry was made after this connectivity failure.

### Deployment and live verification status

- Deployed Vercel source commit: **NOT VERIFIABLE**. Local branch is `vercel-deployment`, HEAD `b1eec6e31af6bde57cf1975315c883f039ef1673`, with uncommitted changes. This fix is not committed, pushed, or deployed.
- Production site key variable: owner confirms the name exists, but Vercel value/scope/content and whether the current deployment was rebuilt after it was set are **NOT VERIFIABLE**.
- `initializeAppCheck()` production exception: **NOT OBSERVED**; no browser session/console was available.
- `getToken(appCheck, true)` live result: **NOT TESTED**. The SDK-supported API is covered only with mocks here.
- Production host allowlist, Firebase App Check app registration, CSP/network errors, and Firebase AI Logic enforcement: **NOT VERIFIED**.
- Real Firebase AI cloud request and its inference source: **NOT TESTED**. On-device/hybrid paths: **NOT TESTED**.
- Production fixed: **No claim**. Preview tested: **No**. Billing or payment method activated: **No**.

Firebase's current JavaScript reference documents `getToken(appCheckInstance, forceRefresh?)`; `true` forces a fresh token, while the default uses a valid cached token when available. The production code checks the regular token path to avoid unnecessary reCAPTCHA assessments; a live `getToken(appCheck, true)` was not attempted. The Web setup guide requires the same registered reCAPTCHA Enterprise site key in `ReCaptchaEnterpriseProvider` and recommends initializing App Check before other Firebase services: [API reference](https://firebase.google.com/docs/reference/js/app-check), [Enterprise Web setup](https://firebase.google.com/docs/app-check/web/recaptcha-enterprise-provider). Firebase AI Logic requires a valid App Check setup for Web cloud requests: [AI Logic App Check](https://firebase.google.com/docs/ai-logic/app-check).

## Final execution update — 2026-11-28 20:23 Asia/Hebron

This update supersedes any earlier statement that the current public deployment was reachable or that this run completed a public assessment.

- Git remained on `vercel-deployment`, HEAD `72d781d7bf977b33c51eb9f0be716a64e771c84b`; `main` and `backup-before-hosting-changes` both resolve to `6c48373384ddf7d95ffd362aabb66b5390b2f16f`. Pre-existing source edits and untracked work were preserved. No commit, push, Firebase/Vercel setting change, deployment, or billing change occurred.
- `start-dev.ps1` launched the local stack on loopback: frontend `http://127.0.0.1:5175`, API `http://127.0.0.1:18001`, fixture ports `51943/51944`, dedicated test target `51945/51946`, dashboard `51947`. The following API tests reached the server. These services are loopback-only and must not be exposed.
- Local `GET /health` returned 200. An `OPTIONS /api/test-scan` preflight returned 200 and allowed `http://127.0.0.1:5175`.
- Fixture assessments used real local HTTP responses: `headers` returned 200 with `HTTPS unavailable` and `HSTS ignored on HTTP`; `headers_missing` returned 200 and reported absent CSP, X-Content-Type-Options, X-Frame-Options, Referrer-Policy, and Permissions-Policy; `cookies_missing` returned 200 and reported a TLS verification failure for the deliberately self-signed test certificate plus missing cookie security attributes; `redirect_to_https` returned 200 and reported the fixture TLS verification failure and HTTP-to-HTTPS behavior; `redirect_loop` returned 400 with `Redirect loop detected`.
- One authorized `POST /api/scan` for `https://example.com/` reached the local API and returned HTTP 502, `Assessment could not be completed safely`. Backend logs recorded `Assessment failed (ConnectError)`. No target response, headers, or scanner findings were produced. The generic public response intentionally does not expose an internal traceback. This is a failed live scan, not a successful assessment.
- Public deployment checks failed before HTTP: frontend and backend health hostnames returned `No such host is known`; `vercel whoami` failed because `api.vercel.com` could not be resolved. No additional retries were made. Current public reachability, Vercel identity, deployed commit, and remote configuration are **not verified**.
- Current tests: frontend Vitest **38 passed**; TypeScript check **passed**; backend Pytest **76 passed, 1 Starlette/httpx deprecation warning**. Production build first failed closed because the process lacked the required production `VITE_API_URL`; rerunning with the process-scoped expected backend URL passed and built 1,594 modules. No environment file was changed.
- Firebase/App Check and inference were not exercised: no token exchange or Gemini request was sent. No real Cloud, on-device, or hybrid inference is verified.

**Readiness verdict: NOT READY for a verified public hackathon release.** Local scanner fixtures and automated suites pass, but the real outbound scan failed with `ConnectError`, public DNS/Vercel checks could not run, and Firebase/App Check and inference paths remain unverified. No public deployment was performed.

### Scanner transport diagnostic clarification — 2026-11-28 20:24 Asia/Hebron

For the one failed `example.com` assessment, DNS resolution succeeded (A records `104.20.23.154` and `172.66.147.243`; AAAA records were also returned) and a separate read-only TCP check to port 443 succeeded. One diagnostic GET through the scanner's own validated, DNS-pinned, TLS-verifying `PinnedAsyncTransport` failed during TLS handshake with `CERTIFICATE_VERIFY_FAILED: unable to get local issuer certificate`. Thus the observed failure stage is TLS certificate-chain validation, surfaced by HTTPX as `ConnectError`; the target did not yield an HTTP response. We did not disable certificate verification or inspect an unverified certificate. The available evidence cannot distinguish a target-chain issue from a local network trust/interception chain, so no scanner security change was made. Tests and exact observed status are documented here; this does not create scanner findings.

## TLS trust-store correction and successful live assessment — 2026-11-28 20:32 Asia/Hebron

The preceding failed assessment was localized to the Python default CA path on this developer host. A single TLS-verified, DNS-pinned GET through `PinnedAsyncTransport` with HTTPX's standard `certifi` bundle returned HTTP 200; the same transport with `ssl.create_default_context()`'s host default had failed issuer-chain validation. No certificate verification was disabled.

A narrow fix in `backend/app/scanner/engine.py` now uses `certifi.where()` for both the pinned HTTP transport and `tls_evidence()` when no explicit CA is supplied. An explicitly supplied CA remains honored for the isolated local test target. `certifi>=2024.2.2` is declared directly in `backend/requirements.txt`; `backend/tests/test_security.py` checks the verified public transport and TLS probe both select the certifi bundle.

After safe restart with `stop-dev.ps1` / `start-dev.ps1`, one actual `POST /api/scan` for authorized `https://example.com/` returned **HTTP 200**, target `https://example.com/`, score **75**, status **Needs attention**, with six real observed findings: HSTS missing (Medium); Content Security Policy missing (Medium); X-Content-Type-Options missing (Low); X-Frame-Options missing (Low); Referrer-Policy missing (Low); Permissions-Policy missing (Informational). The finding evidence fields report each relevant header as absent in the real HTTP response. The health endpoint returned `ok`. No mock data was used.

Backend test suite after the final TLS fix: **78 passed, 1 Starlette/httpx deprecation warning**. The current frontend suite/typecheck/build results are recorded in the preceding verification update (38 passed; typecheck passed; production build passed with a process-only expected API URL). Vercel/public deployment DNS remained unavailable earlier in this run; no publish or deployment was attempted. Firebase/App Check and real AI inference remain untested and block hackathon readiness.

**Updated verdict: local scanner workflow is verified against one public target after the TLS fix; public deployment and Hybrid AI requirements remain NOT READY / unverified.**

## Final readiness execution — 2026-11-28 21:25 Asia/Hebron

This is the latest verification snapshot. It supersedes earlier claims for the current code state where applicable.

- Branch remained `vercel-deployment`; HEAD `72d781d7bf977b33c51eb9f0be716a64e771c84b`. `main` and `backup-before-hosting-changes` both remain `6c48373384ddf7d95ffd362aabb66b5390b2f16f`. Existing worktree edits were preserved. No source code, Firebase/Vercel settings, environment files, Git history, or deployments were changed; no commit or push was made.
- Frontend tests: **38 passed** (`npm.cmd --workspace frontend run test`). TypeScript: **passed** (`npm.cmd --workspace frontend run typecheck`). Production build: **passed**, 1,594 modules transformed, using process-only `VITE_API_URL=https://unishield-ai-backend-demo.vercel.app` (`npm.cmd --workspace frontend run build`). Backend tests: **78 passed**, one Starlette/httpx deprecation warning (`.venv\Scripts\python.exe -m pytest -q`).
- Loopback local frontend returned HTTP 200; Backend `/health` returned HTTP 200. CORS OPTIONS returned 200 and allowed only the local Vite origin. One authorized public-target scan run through the local scanner against `https://example.com/` returned HTTP 200, score 75, and six observed response-header findings: HSTS missing (Medium), CSP missing (Medium), X-Content-Type-Options missing (Low), X-Frame-Options missing (Low), Referrer-Policy missing (Low), and Permissions-Policy missing (Informational). This verifies local scanner behavior, not the public deployment.
- The local services were stopped after testing using `stop-dev.ps1`, which verified process ownership and stopped four project processes. They are not left running as a public demo.
- Public frontend and Backend health requests failed before HTTP because both Vercel hostnames could not be resolved. Vercel CLI/API access was previously blocked by DNS for `api.vercel.com`; current deployed commit, bundle, Production environment variables, public connectivity, and public scanner/AI flow remain **unverified**. Owner-reported presence of the Enterprise site-key variable is not equivalent to proof that the last Production build embedded it.
- Locally, `frontend/.env.local` contains the six Firebase web configuration values but no Enterprise or v3 site-key value. The checked local build is therefore not evidence about Vercel's Production build.
- The source still initializes App Check from `VITE_RECAPTCHA_ENTERPRISE_SITE_KEY` using `ReCaptchaEnterpriseProvider`, calls `getToken()`, and keeps cloud calls gated until a non-empty token is returned. No real production token or AI response was obtained. The owner-reported Firebase Console banner indicates AI Logic setup may not have completed; Firebase CLI access was unavailable and gcloud is not installed, so API enablement could not be inspected or changed.
- No billing, Blaze upgrade, payment card, paid service, deployment, Firebase setting change, commit, or push occurred.

**Final status: NOT READY for a verified public hackathon demo.** Local scanner and tests pass, but public DNS/deployment is unavailable from this environment, Firebase AI Logic activation is unverified, and App Check token acquisition plus real cloud/on-device/hybrid inference have not been proven. Web code is present; Android and iOS implementations are not established by this repository.

## Execution evidence update — 2026-11-28

Commands executed from this worktree:

- `npm.cmd run test` in `frontend/` — **passed: 38 tests in 3 files** (API 8, AI 17, Firebase 13).
- `npm.cmd run typecheck` in `frontend/` — **passed**.
- `npm.cmd run build` in `frontend/` with process-only `VITE_API_URL=https://unishield-ai-backend-demo.vercel.app` — **passed**, Vite transformed 1,594 modules. Bundle inspection found the expected backend hostname and no `127.0.0.1` or `localhost` API base. The local env file was not modified; it lacks the Enterprise site-key variable, so this build is not evidence about Vercel Production.
- `backend/.venv/Scripts/python.exe -m pytest -q tests` from `backend/` — **passed: 78 tests**, 1 Starlette/httpx deprecation warning.
- `npm.cmd ls firebase --depth=0` — installed `firebase@12.19.0`.
- Firebase Console read-only observation: correct project page `unishield-ai`; displayed plan **Spark / No cost ($0/month)**. Setup panel showed “APIs enabled” notification but remained “Enabling APIs”; the landing page continued to show “Get started.” App Check provider registration/enforcement was not observed.
- `firebase login:list` displayed a logged-in account but exited 2 with an unexpected error. `firebase projects:list --json` exited 2. Vercel `whoami`, `env ls --environment production`, and `ls` exited 1 with `api.vercel.com` DNS-resolution error. Public hostname DNS checks were blocked with local “Access is denied.”

No live App Check token request or Firebase AI request was sent. No public scanner test was possible. No deployment, Firebase/Vercel setting change, billing change, Git commit, or push occurred. Live production results: **not verified**.

**Owner action:** Complete the Firebase AI Logic Gemini Developer API setup in the authenticated Firebase Console for `unishield-ai`. The workflow explicitly records acceptance of Gemini API terms and automatically enables App Check enforcement, so I did not submit it. Keep Spark and stop if asked to enable billing, upgrade, or add a card. Then check App Check → Apps (registered Web app/provider) and App Check → APIs (Firebase AI Logic enforcement).

## App Check diagnosis and tests — 2026-11-29

Changes in the current local worktree:

- `frontend/src/services/firebase.ts`: added a boolean-only `appCheckEnterpriseSiteKeyConfigured` status field; cloud-gate errors now identify missing Firebase configuration/initialization and specifically name `VITE_RECAPTCHA_ENTERPRISE_SITE_KEY` when it is absent. The key itself is never rendered or logged.
- `frontend/src/components/AIDiagnostics.tsx`: shows presence/absence of that variable in the current build and classifies common 400/401/403/404, quota, App Check, model, and network failures.
- `frontend/src/services/firebase.test.ts`: asserts missing-site-key diagnostics and the configured boolean for an Enterprise-provider build.

Executed results:

- Frontend Vitest: **38 passed, 0 failed**.
- Frontend typecheck: **passed**.
- Frontend production build: **passed** (1,594 modules transformed) with process-scoped production API URL; the bundle contains that backend origin and no local API base.
- Backend Pytest: **78 passed**, 1 Starlette/httpx deprecation warning.
- Vercel account/env inspection and public URL checks failed before HTTP because DNS for `api.vercel.com` and the Vercel domains was unavailable. Firebase project listing also failed in the CLI.

No real App Check token, Firebase AI inference, public scanner request, or production deployment was verified. No Firebase/Vercel settings, billing, scanner protections, Git branch, main, or backup were changed. The current local environment lacks the Enterprise site-key variable; Vercel Production status is **not verifiable**.

## Production deployment and live bundle verification — 2026-11-29

- Deployment: `dpl_H7ZkLadVDNmTcDykqhBUEPVvFQUq` — Vercel `READY`, target `production`; public production alias updated to `https://unishield-ai-frontend-demo.vercel.app/`.
- Vercel remote production build: passed. Public frontend GET: HTTP **200**, title `UniShield AI — Website Security`.
- Production JS inspection, values withheld: Enterprise App Check provider implementation **present**; public site-key configuration diagnostic **present**; production backend hostname **present**; local API origin **absent**.
- Production Vercel environment inspection: required Firebase Web configuration and `VITE_RECAPTCHA_ENTERPRISE_SITE_KEY` were present; project/app identity and backend API URL matched the expected project/deployment. The CLI-generated local env file was removed immediately after checks.
- Local test results: frontend **38/38 passed**, TypeScript passed, Vite production build passed (1,594 modules); backend **78 passed** (one Starlette/httpx deprecation warning); `git diff --check` passed.
- Root cause: production was stale at `b1eec6e31af6bde57cf1975315c883f039ef1673`, whose initializer did not read the configured Enterprise site-key variable and therefore never selected `ReCaptchaEnterpriseProvider`. The currently deployed bundle includes the fixed Enterprise-provider initialization path.
- No test in this execution confirmed an App Check token, Firebase AI Logic request, Gemini response, on-device response, or hybrid fallback. The production UI was not interactable in the available browser session (Chrome was minimized and could not be restored), so do not treat the deployment/build result as proof of AI functionality.
- No scanner request was repeated. No Firebase/Vercel settings, billing, Firebase Hosting, scanner protections, main, backup tag, or Git history were changed. No commit or push was made.

## Git delivery — 2026-11-29

- Reviewed and committed the tested worktree as `fbd62502540e57f91f5f24d2e43f19a92838b13e` (`Prepare UniShield AI for public demo`).
- Normal push to `origin/vercel-deployment` succeeded. No force push was used.
- `main` and `backup-before-hosting-changes` still resolve to `6c48373384ddf7d95ffd362aabb66b5390b2f16f`.
- The Vercel production deployment was built from the same frontend source tree before the commit was created; the later source delta was only the unit-test fixture constructing a fake API-key-shaped string dynamically, which does not affect the production bundle.

## App Check API_KEY_INVALID investigation — 2026-11-29

- Current branch and deployment state were read-only verified first: `vercel-deployment` is clean at `0c3f3008705cb2c74fafe00b1969254bd8b52c8d`; `main` and the protected backup still point to `6c48373384ddf7d95ffd362aabb66b5390b2f16f`.
- Vercel production environment was pulled to a temporary directory outside the repository, compared in memory, and deleted. Results only: `VITE_FIREBASE_API_KEY` **matches** the existing local Web config and the served production JS bundle; project ID **matches**; app ID **matches**; Enterprise site-key variable **present**; API key has no leading/trailing whitespace. The production bundle contains Enterprise provider code. No value was printed or retained in the repository.
- The reported `HTTP 400 API_KEY_INVALID` is therefore not explained by a Vercel-vs-local mismatch or stale bundle. No code path substitutes a different key: `frontend/src/services/firebase.ts` builds the default Firebase app directly from `VITE_FIREBASE_API_KEY` and initializes App Check on that same app.
- Google/Firebase project-side key metadata and API activation remain **unverified**. `gcloud` is not installed. Firebase CLI auth diagnostics could not be safely used further after the CLI JSON listing unexpectedly emitted OAuth session credential fields; a logout attempt failed with an internal CLI error. No credential values are recorded here. Revoke Firebase CLI's Google Account access and reauthenticate before further authenticated project inspection.
- Current official Firebase guidance says a 400 `API key not valid` usually means the key in the Firebase app config doesn't exist or is not set up for that app/project, and instructs checking it against the project's API key. Firebase's key allowlist must include Firebase AI Logic API `firebasevertexai.googleapis.com`; the Firebase App Check API service is `firebaseappcheck.googleapis.com`. Missing API allowlist often presents as service-blocked/403, so the observed `API_KEY_INVALID` points more strongly to key validity/association, but key restrictions cannot be ruled out without Cloud Credentials metadata. For Gemini Developer API through Firebase AI Logic, do not add `generativelanguage.googleapis.com` to the Firebase app key allowlist; current Firebase docs say Firebase AI Logic handles provider authorization and the Firebase app key is only project/app identification.
- References: [Firebase AI Logic error codes](https://firebase.google.com/docs/ai-logic/error-codes), [Firebase API keys](https://firebase.google.com/docs/projects/api-keys), [Firebase AI Logic setup requirements](https://firebase.google.com/docs/ai-logic/faq-and-troubleshooting).
- No key was replaced or created. No Firebase/Vercel settings, billing, scanner code/security, Firebase Hosting, Git history, main, or backup tag were changed. No production redeployment or AI request was made because no code defect was found and the remote credential state is unverified.

**Blocker:** to prove the exact Google Cloud root cause, first revoke Firebase CLI access in the affected Google Account (the CLI command's JSON output exposed session credential fields) and then complete official Firebase CLI/browser reauthentication. Once safe authenticated access is restored, inspect the Firebase Web App SDK config and Google Cloud API key state/restrictions read-only. Do not rotate the key unless that inspection proves it is necessary.

## Recovery run — 2026-11-30

- Initial state: clean `vercel-deployment` branch at `302de720ed59126c193ae1bc2727f9605f2eeb37`; remote branch matched. `main` and the backup tag both remained at `6c48373384ddf7d95ffd362aabb66b5390b2f16f`.
- Re-ran current local tests: frontend **38/38 passed**, TypeScript check passed, production build passed (1,594 modules); backend **78 passed**, with one Starlette/httpx deprecation warning.
- Read-only live checks for frontend and backend `/health` failed before HTTP because this environment could not resolve the production hostnames (`No such host is known`). No inference or public scan was sent in this run.
- Firebase CLI version is **15.37.0**. `firebase projects:list` failed; sanitized local log classification was expired/invalid authentication plus a CLI internal error. `gcloud` is not installed. `firebase login --reauth` was opened in the default browser, but the interactive code completion step has not been performed, so project/key/API metadata could not be inspected.
- The last successfully verified Vercel comparison (2026-11-29) showed Production Firebase API key, project ID and app ID matching the local config and the deployed bundle, with the Enterprise site key present. That comparison did not prove that the Google Cloud key resource is active or that its API/application restrictions and required APIs are correct.
- No source code, Firebase/Vercel settings, keys, billing state, deployment, scanner controls, `main`, or backup tag were changed. No Gemini request or live scanner assessment was made. No new AI, App Check token, or current production availability claim is supported by this run.

**Current blocker:** complete the Firebase CLI sign-in opened in the default browser, then run `firebase login <authorizationCode>` locally; do not send the code in chat. Also restore DNS/network access to Firebase, Google Cloud and the production hostnames before live verification. After authorization, inspect the existing Web app key resource read-only: active/deleted status, project association, browser referrers, and API allowlist (including `firebaseappcheck.googleapis.com` and `firebasevertexai.googleapis.com`); verify the required services are enabled. Do not rotate or loosen restrictions unless the inspection proves the need.
## Latest production test evidence — 2026-11-30 00:48 Asia/Hebron

**This section supersedes the prior “no live test” statement in this file.** Deployed source commit: `50bda3d637a5d1903b2a5efb18c1edc3052fac6b`.

### Automated

- Frontend `npm.cmd run test`: **38 passed / 38 total**, 3 test files.
- Frontend `npm.cmd run typecheck`: **passed**.
- Frontend `npm.cmd run build`: **passed**, Vite transformed 1,594 modules.
- Backend `.venv\Scripts\python.exe -m pytest -q tests`: **78 passed**, 1 Starlette/httpx deprecation warning.
- The first full backend attempt had one transient local fixture `httpx.ReadError` / WinError 10053. Its focused rerun passed; subsequent full suite passed 78/78. No test was skipped or changed.

### Live production

- Vercel frontend deployment `dpl_2x2XZAGKK1jr6KJS6u2CNZ5HkRrs`: **READY**, target Production; alias verified.
- Public frontend GET: **200**. Backend `/health` GET: **200**.
- Live production JS bundle comparison (in memory): Firebase API key, project ID, app ID, reCAPTCHA Enterprise site key and backend URL all matched; no localhost/127.0.0.1 API endpoint found. No values were printed.
- Browser App Check diagnostic: token **returned** by `recaptcha-enterprise`.
- Browser `ONLY_IN_CLOUD`: **passed**, actual response received, source `CLOUD_ONLY` verified by the UI.
- AI Analyst answer: real cloud response grounded to scanner findings for HSTS and CSP and their observed `not present` evidence.
- Live scanner: `https://example.com` returned a completed assessment, HTTP 200, score 75/100, six observed missing-header findings.
- `ONLY_ON_DEVICE`: **not passed**; Chrome Prompt API reported downloadable, initialization timed out at 120 seconds with displayed download progress 53%. No local inference response or model identity was verified.

### Scope / limitations

No backend source, scanner settings, SSRF controls, Firebase settings, billing settings or Firebase Hosting changes were made. No separate live CORS preflight was issued; cross-origin production scan success is evidence that the browser-to-backend POST path worked. Vercel/Firebase billing plan state was not independently inspected. `lint` is not defined as a frontend package script.

## Read-only billing check — 2026-11-30 01:02 Asia/Hebron

- Firebase Console Usage and billing Overview for `unishield-ai`: plan **Spark**, November 2026 project cost **No-cost**. No payment or upgrade setting was changed.
- Vercel account billing/plan and detailed AI quota usage remain unverified.
# Follow-up test run — 2026-11-30 20:55 Asia/Hebron

- Frontend Vitest: **38 passed / 38 total**.
- Frontend TypeScript check: **passed**.
- Frontend production build: **passed** with the required production API URL supplied only to that process; 1,594 modules transformed. Running build without `VITE_API_URL` failed with the intentional production API validation error.
- Backend Pytest: **78 passed**, one Starlette/httpx deprecation warning.
- `git diff --check`: **passed**. The only application source file changed is `frontend/src/components/AIDiagnostics.tsx`; the six submission reports also received this follow-up note.
- Public endpoint/Vercel checks did not reach HTTP/API because DNS lookup failed for public hosts. No inference or scan was sent in this follow-up. See the earlier real production evidence below; those results were not reproduced during this run.

## Final Git/deployment retry — 2026-11-30 21:07 Asia/Hebron

- Frontend tests: **38/38 passed**; TypeScript check: **passed**; Vite production build: **passed**, 1,594 modules; backend pytest: **78 passed**, one existing Starlette/httpx deprecation warning.
- Local built-bundle checks (boolean-only): expected production backend URL **present**; localhost/127.0.0.1 API origin **absent**; updated “Cloud fallback (Firebase confirmed)” diagnostic label **present**.
- Git local branch/commit: `vercel-deployment` / `2a2da6ca4c5e3052afd2bd62328842764c5dd319`. Local origin tracking ref remains `2333a0b43f7713893fac9a42b3d837e720552401`; GitHub push was not attempted because fresh DNS checks failed for `github.com`.
- Vercel CLI authentication check failed at DNS resolution of `api.vercel.com`; public frontend and backend HTTP checks failed before HTTP because their hostnames did not resolve. No production deployment or Firebase AI/scanner live request occurred in this run.
- The frontend/backend Vercel project names are present in local project metadata, but remote production variables and deployment status were not verifiable. Backend code is unchanged.

## Post-push Production verification — 2026-11-30 21:16 Asia/Hebron

- GitHub remote refs verified after push: `vercel-deployment` = `2a2da6ca4c5e3052afd2bd62328842764c5dd319`; `main` = `6c48373384ddf7d95ffd362aabb66b5390b2f16f`; annotated backup tag peels to `6c48373384ddf7d95ffd362aabb66b5390b2f16f` and was unchanged.
- Vercel production deployment `dpl_D3vtMwfQ3Ei5TZrhNxvCJycfSZMw`: **READY**, alias `https://unishield-ai-frontend-demo.vercel.app/`. Frontend HTML **200**, served JS **200**, backend `/health` **200**.
- Production bundle checks (values withheld): expected backend origin **present**; localhost/loopback API URL **absent**; App Check Enterprise/getToken markers **present**; Firebase AI model marker **present**; updated Cloud fallback label **present**; Gemini/Groq private key and service-account/private-PEM marker **absent**.
- Automated checks on the deployed source: Frontend **38/38**, TypeScript **passed**, production build **passed** (1,594 modules); Backend **78 passed**, one Starlette/httpx deprecation warning.
- No new scanner or AI request was made after deployment. The earlier verified App Check token, cloud response, and scanner evidence are retained as prior evidence only; current post-deploy token/inference was not re-tested. On-device and end-to-end Hybrid inference remain unverified.

## Hybrid diagnostic implementation and regression run — 2026-11-30 21:43 Asia/Hebron

### Change made locally

- `frontend/src/services/ai.ts`: added a `HYBRID` diagnostic mode that requires both the supported Prompt API and the App Check/cloud gate, then invokes the production AI Analyst's `explainScan()` path (`PREFER_ON_DEVICE`). The result is returned only when Firebase supplies a recognized `inferenceSource`.
- `frontend/src/components/AIDiagnostics.tsx`: added a disabled-until-ready “Test hybrid · PREFER_ON_DEVICE” action and displays requested mode, actual mode, source, completion time, and fallback evidence. A real result only counts as pass at runtime after response/source validation.
- `frontend/src/services/ai.test.ts`: added mocked tests for local source, cloud source/fallback metadata, and blocking without cloud fallback readiness.
- Updated README, project description, submission compliance, demo script/checklist, and added `submission/HYBRID_INFERENCE_EVIDENCE.md` to distinguish live evidence from mock tests.

### Test results

- `npm.cmd --workspace frontend test -- --run`: **41 passed / 41**, 3 files.
- `npm.cmd --workspace frontend run typecheck`: **passed**.
- Production build with the expected production API URL supplied only to the build process: **passed**, Vite transformed 1,594 modules.
- `backend/.venv/Scripts/python.exe -m pytest -q tests`: **78 passed**, one existing Starlette/httpx deprecation warning.
- `git diff --check`: **passed** (line-ending conversion warnings only).

### Live inference status and deployment

- No real App Check token, Firebase AI request, on-device test, hybrid test, or scanner request was sent in this follow-up. The prior production App Check token, `ONLY_IN_CLOUD` result, grounded Analyst answer, and scanner result remain historical evidence from the prior browser session only.
- The prior on-device attempt still has no response: initialization timed out at 120 seconds with 53% progress. Hybrid fallback is still **not verified**.
- The browser-control surface could not access the local Chrome tab, so `chrome://on-device-internals` was not inspected. The statements about pending deployment below were superseded when commit `31bf5bf26900152e2bf9c9e378cfe45f733aabcb` was pushed and deployed.
- GitHub metadata lookup failed from the API, and an unauthenticated repository-page GET returned 404 even though authenticated remote access succeeded. This is consistent with private visibility; no repository visibility change was made.

This is a source change plus documentation; test mocks do not prove genuine inference. The current deployed scanner and App Check configuration were not modified.

## Post-change production smoke checks — 2026-11-30 21:52 Asia/Hebron

- Commit **`31bf5bf26900152e2bf9c9e378cfe45f733aabcb`** was pushed normally to `origin/vercel-deployment`. Remote `main` and the backup tag still resolve to `6c48373384ddf7d95ffd362aabb66b5390b2f16f`.
- Vercel deployment **`dpl_AsLwREb6X9UY6VxZKYt9p4QcvJr5`** reported `READY`, target `production`, and the existing frontend alias.
- Read-only live checks: frontend HTTPS **200**, JS asset **200**, backend `/health` **200**. The live JS included the `PREFER_ON_DEVICE` diagnostic, contained no localhost/127.0.0.1 API origin, and contained no private-key/provider-secret markers.
- No new browser App Check token, Gemini response, or scanner assessment was made after this deployment. Previous successful cloud/App Check and scanner actions are documented historical evidence and are not represented as new post-deploy tests.
- The unauthenticated GitHub page initially returned **404** while authenticated remote access worked. After the owner approved public visibility, the repository page returned **200**; GitHub API reports `private=false`, default branch `vercel-deployment`, and recognized license SPDX `Apache-2.0`.
- Read-only history scan covered 19 commits and found one Firebase-key-shaped string only in a test error fixture (`frontend/src/services/firebase.test.ts`); it includes a placeholder marker and does not equal the local Web configuration. No `.env`, `.env.local`, database, service-account credential, or private-key file path was found in Git history. The staged changes also had no secret-pattern matches.
- No video was recorded/uploaded and no Devpost submission was made. No billing, Firebase/Vercel environment variable, scanner security, `main`, or backup-tag setting was changed.
