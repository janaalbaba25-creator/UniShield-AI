# UniShield AI — Public Deployment Preflight

**Date:** 2026-11-28  
**Scope:** Strictly read-only production preflight. No Firebase/Vercel/Git/source/environment changes, inference requests, scanner requests, or deployment actions were performed. This report file is the only created artifact.

## Executive result

**Recommendation: do not promote or treat the current deployment configuration as verified until Vercel's Production `VITE_API_URL` is checked.** Earlier source/build observations in this report were superseded on 2026-11-28 by a local fail-closed production API configuration: production builds now require the expected public backend origin, and the production client no longer falls back to localhost. The ignored local `frontend/.env.local` still points to loopback for development; that local setting is not proof of Vercel's remote setting.

The current Vercel environment variable values and current public website/API could not be read because this execution environment cannot resolve `api.vercel.com` or the two Vercel deployment hostnames. Vercel's CLI project link exists locally, but project linkage is not proof of the remote setting. A prior recovery report recorded one successful real public scan of `example.com`; that demonstrates the public path worked at that earlier test time, but does not establish the exact current deployed `VITE_API_URL`.

Firebase AI code has distinct cloud and local paths. Real inference, deployed App Check registration/token, Firebase AI Logic enforcement state, project billing plan, and production/preview Vercel environment variables remain unverified. No AI requests were sent.

## Evidence update — 2026-11-28 14:26 UTC

- `frontend/src/config/apiBase.ts`, `frontend/src/services/api.ts`, and `frontend/vite.config.ts` now fail closed for production: the production API origin must equal `https://unishield-ai-backend-demo.vercel.app`; missing or loopback settings reject the production build, and the browser API client does not fall back to a developer machine. Development keeps its local fallback.
- A production build with a process-only expected backend URL passed. Bundle inspection found the expected backend origin, and found no localhost API base, loopback API base, Test Lab route/title, or App Check debug-token assignment. This verifies the local artifact only, not Vercel's deployed bundle or remote environment variable.
- Current Vercel `VITE_API_URL` remains **not verifiable**; the prior safe DNS check failed before it could obtain an HTTP response. Do not infer the remote value from the local build.
- See `FINAL_TEST_EVIDENCE.md` for the complete test commands and results.

## 1. Vercel frontend API URL and build behavior

### Verified from source and local files

- At the time of the initial preflight, `frontend/src/services/api.ts` had a localhost fallback. Current source uses `resolveApiBase`: development may default locally, while production requires the exact expected backend origin and rejects missing or other endpoints. The API client also fails with a configuration error instead of issuing an invalid request.
- There is no Firebase Hosting rewrite that proxies this Vercel frontend to the backend. Root `firebase.json` is for Firebase Hosting's SPA fallback and is not the Vercel frontend's backend proxy configuration.
- The local `frontend/.env.local` API host is `127.0.0.1`; it also enables the local Test Lab flag. The full variable values were not copied into this report.
- `frontend/.vercelignore` excludes `.env` and `.env.*`; local `.env.local` is Git-ignored. Therefore Vercel's remote build must get `VITE_API_URL` from the Vercel environment, not from that local file.
- The initial local production artifact contained a loopback reference; it was replaced during the 2026-11-28 verification. The current local production artifact was built with a process-only expected backend URL, contains the expected hostname, and omits local API bases and Test Lab UI/routes. It is still only a local artifact, not a Vercel deployment.
- Source now hides Test Lab UI unless Vite is in development mode and local-test mode is enabled. The backend separately disables local Test Lab routes on Vercel. The actual deployed bundle could not be inspected, so this does not prove the currently deployed frontend has that source revision.

### Not verified for current Production

- Vercel CLI 67.0.0 could not reach `api.vercel.com` (`Couldn't reach api.vercel.com. The hostname could not be resolved.`), so `vercel whoami` and `vercel ls` failed at network resolution. This is not evidence of an authentication rejection.
- Safe GET requests to the public frontend and backend `/health` failed with `SocketException: No such host is known`. The web reader also could not open either host. No HTTP status was obtained.
- The remote Production value of `VITE_API_URL` and its environment scope could not be inspected. No current production URL is asserted here.
- A prior recovery run recorded a real public assessment that completed and produced findings. That is evidence that the deployed frontend reached a functioning scanner at that time; the exact API URL string and current deployment were not captured by this preflight.

**Risk:** the current source/build guard prevents an absent or incorrect `VITE_API_URL` from silently targeting a visitor's localhost, but a Vercel production build will fail unless the correct value is configured remotely. The production variable must still be checked read-only in Vercel Project Settings or `vercel env ls production`, then privately confirmed as `https://unishield-ai-backend-demo.vercel.app`. Do not use `vercel env pull` into the existing `.env.local`; that could overwrite local settings.

## 2. Firebase and AI configuration

| Capability | Code/local evidence | What is missing or unverified |
|---|---|---|
| Firebase Web initialization | `frontend/src/services/firebase.ts` initializes a Firebase app and `firebase/ai`. Local Firebase config fields are present; the local project ID was compared in memory and matches `unishield-ai`. Installed Firebase JS SDK is `12.19.0`. | Current Vercel Production Firebase variables and live Firebase Console registration could not be read. A local config is not evidence of the deployed config. |
| Cloud inference | Source uses Firebase AI Logic with `GoogleAIBackend`; configured model is `gemini-3.5-flash-lite`. Code blocks cloud calls until its App Check readiness gate is met. | No real request was made. Project access, current model quota, a valid production App Check token, and Firebase AI Logic service/enforcement state were not verified. Local `.env.local` has no reCAPTCHA Enterprise site key. |
| On-device inference | Source detects desktop Chrome/Prompt API/model availability and calls `initializeDeviceModel()` after user interaction. | No supported browser/model runtime was inspected and no `ONLY_ON_DEVICE` response/source was received. Requires desktop Chrome 139+, Prompt API enabled, and an available/downloaded local model. The web runtime does not prove Gemini Nano 4 identity. |
| Hybrid fallback | Source uses Firebase `PREFER_ON_DEVICE` when cloud is permitted, and only uses explicit cloud fallback after local initialization/generation failure if the cloud gate is ready. It checks Firebase `inferenceSource`. | Unit tests do not prove runtime selection. No real local or cloud response, fallback, or source metadata was collected. |
| Production App Check | Source supports `ReCaptchaEnterpriseProvider` with `VITE_RECAPTCHA_ENTERPRISE_SITE_KEY`; debug mode is restricted to local development/loopback. | Local enterprise site key is absent; production site key/provider registration and valid token are unknown. A prior debug exchange had `API_KEY_INVALID`; it was not retried. Current Firebase Console status could not be opened (browser-control transport closed). |

### Official free-tier and cost findings

- Firebase currently documents the Gemini Developer API free tier as available on Spark without a payment method. The supported-model page lists `gemini-3.5-flash-lite` as a model for which billing is not required. Model access and quotas are project/model-dependent and were not queried or tested. No inference was sent. [Firebase AI Logic pricing](https://firebase.google.com/docs/ai-logic/pricing?api=dev) · [Supported models](https://firebase.google.com/docs/ai-logic/models)
- Firebase's current App Check/AI Logic documentation says App Check was automatically enforced for Firebase AI Logic projects beginning 2026-11-02. A valid production App Check provider/token is therefore a prerequisite for cloud inference; this project’s enforcement/token state was not live-read. [AI Logic App Check](https://firebase.google.com/docs/ai-logic/app-check)
- Current Google Cloud pricing lists reCAPTCHA Essentials at **10,000 free assessments per organization per calendar month**, with no commitment. For an Essentials project with no billing account attached, official billing docs state requests after that aggregate allowance return HTTP 429 until quota reset. This is a genuine no-billing/no-card path within the free allowance, with a hard usage cap; do not select Premium or attach billing. Actual account eligibility/remaining organization quota and project setup were not verified. [reCAPTCHA pricing](https://cloud.google.com/security/products/recaptcha) · [reCAPTCHA billing behavior](https://docs.cloud.google.com/recaptcha/docs/billing-information)
- No billing or payment method was activated or added during this task.

## 3. Public endpoint reachability

| Endpoint | Check | Result |
|---|---|---|
| `https://unishield-ai-frontend-demo.vercel.app/` | Safe GET, 10-second timeout | **Not reached** — local resolver returned `No such host is known`; no HTTP response/status. |
| `https://unishield-ai-backend-demo.vercel.app/health` | Safe GET, 10-second timeout | **Not reached** — local resolver returned `No such host is known`; no HTTP response/status. |
| `https://api.vercel.com` | Read-only Vercel CLI requests | **Not reached** — DNS resolution failure. |

No scan POST, target request, or Firebase inference request was made. No scanner protections were changed.

## 4. Preview deployment isolation

Vercel documents Local, Preview, and Production as separate environments. A branch deployment or CLI deploy without `--prod` creates a Preview URL; Preview can use its own environment variables, and a Preview deployment does not update Production domains unless explicitly promoted. Thus a Preview can be tested without changing Production. This project's Preview environment values and deployment were not inspected/created. [Vercel environments](https://vercel.com/docs/deployments/environments) · [Environment variables by environment](https://vercel.com/docs/environment-variables)

Testing this project's current local edits as Preview would still require the normal authorized delivery step (push the non-production branch or use a Vercel Preview deploy). Neither was performed. Ensure Preview's `VITE_API_URL` points to the existing backend and not a loopback address. Do not promote the Preview.

## 5. Exact manual actions / blockers

1. When Vercel connectivity is available, inspect the frontend project's **Production** environment variable names/scopes and privately confirm `VITE_API_URL` equals the backend origin above. Do not copy the value into chat. If absent or wrong, stop and request explicit approval before changing it or redeploying Production.
2. In Firebase Console for project `unishield-ai`, inspect the `UniShield AI Web` App Check provider registration and Firebase AI Logic App Check status. If missing, register the Web app with reCAPTCHA Enterprise/Essentials and keep use within the free aggregate quota. Do not enable billing or choose Premium. Production code expects the corresponding site key via `VITE_RECAPTCHA_ENTERPRISE_SITE_KEY`; adding it to Vercel Production requires explicit approval. A safe first test can use Preview-scoped configuration instead.
3. To verify actual AI, use an approved Preview build and an eligible desktop Chrome 139+ runtime; run the existing `ONLY_ON_DEVICE` and `ONLY_IN_CLOUD` diagnostics against real scanner findings and record only the SDK-confirmed source. Do not call either path successful based on unit tests.
4. Restore outbound DNS/network access before claiming current public frontend, health, or Vercel deployment status. No account switch is indicated; the current failure was name resolution, not verified account authorization.

## Final recommendation

The free model and App Check Essentials options appear technically compatible with a $0/no-card setup inside documented quotas, but the deployed configuration and actual service responses are unverified. The local production-build guard now rejects a missing or incorrect Vercel API URL rather than sending visitors to loopback. Verify the remote Production value read-only, then test a non-production Preview with separately scoped environment values. Do not change Production or claim AI readiness until the real checks above succeed.

## Read-only recheck update — 2026-11-28 13:02:25 UTC

This section supersedes any implication that the remote checks were available during the first preflight. It records only the new attempts in this verification pass.

### DNS and connectivity

- `Resolve-DnsName` for `unishield-ai-frontend-demo.vercel.app`, `unishield-ai-backend-demo.vercel.app`, and `api.vercel.com` failed with Windows `Win32Exception: Access is denied.` This is a resolver/network restriction in the current execution environment; it does not establish whether the names exist or whether the services are healthy.
- The Vercel CLI `vercel env ls production` could not reach `api.vercel.com` and returned `network_error` / hostname could not be resolved. No environment-variable names, values, or secrets were returned. Remote Vercel API authorization and Production settings therefore remain unverified.
- Per the instruction to stop retries when DNS is unavailable, no further outbound requests were made after these failures. No HTTP status was obtained in this recheck. The earlier preflight's safe GET attempt also failed name resolution and is not evidence of the current HTTP status.

### Configuration determinations

- Production `VITE_API_URL`: **NOT VERIFIABLE**. It cannot be classified as present/correct, missing, or incorrect from the available remote evidence. Do not infer it from `.env.local`, the local `dist`, or a previous successful scan.
- Firebase App Check provider registration and AI Logic enforcement: **NOT VERIFIABLE remotely**. No current Firebase Console/API response was available in this pass. Only local source/config facts from the first preflight remain: source supports reCAPTCHA Enterprise; local `.env.local` lacks its site-key setting. Those facts do not prove the deployed provider or enforcement state.
- No changes to source, environment, Firebase/Vercel settings, Git, or deployments occurred. No inference or scanner requests were sent.

### Status

The only new evidence is the DNS/API-resolution failure above. Production API URL, current endpoint health, Firebase App Check provider registration, enforcement status, and real inference remain unknown. Re-run these read-only checks only when the execution environment has working DNS and authorized console/API access.
