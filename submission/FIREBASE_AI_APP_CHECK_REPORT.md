# Firebase AI Logic and App Check Report

**Updated:** 2026-11-30 00:48 Asia/Hebron
**Firebase project:** `unishield-ai`
**Deployed source commit:** `50bda3d637a5d1903b2a5efb18c1edc3052fac6b`
**Result:** App Check and Cloud AI verified live; on-device path not verified.

## API key incident — proven root cause

The prior `firebaseappcheck.googleapis.com` HTTP 400 `API_KEY_INVALID` came from a stale Firebase Web API key in Vercel Production. It matched the previous local value, but did not match the current config returned for the registered Web app `UniShield AI Web`.

Read-only comparison via Firebase CLI and Google Cloud API Keys metadata (values compared only in memory): the official Firebase Web config matched the active Firebase-generated Browser key for project number `517099011190`; key metadata did not show deletion, and its API allowlist included `firebaseappcheck.googleapis.com` and `firebasevertexai.googleapis.com`. Both required services were enabled. The reCAPTCHA Enterprise site key matched the App Check config and the production Vercel domain was listed as allowed. No key or token value appears in this report.

Updated only Vercel Production `VITE_FIREBASE_API_KEY` using the official app config and Vercel type `config` (Firebase Web API keys are public client config), then redeployed. A new Production env pull and the deployed JS bundle matched in memory for Firebase key, project ID, app ID, Enterprise site key and backend URL.

## Runtime evidence

- Production browser ran the App Check diagnostics; status displayed **token returned** using `recaptcha-enterprise`.
- The real `ONLY_IN_CLOUD` Firebase AI Logic test returned a response and UI verified inference source **`CLOUD_ONLY`**. This also demonstrates that the Firebase AI request accepted the App Check path in that browser session.
- AI Analyst generated a separate response about the live example.com scan, citing actual findings `HSTS header missing` and `Content Security Policy missing` with observed evidence `Strict-Transport-Security: not present` and `content-security-policy: not present`.
- Firebase AI backend in source is `GoogleAIBackend`, and the source-selected model is `gemini-3.5-flash-lite`; the real response proves cloud call functionality. Firebase lists this model as not requiring billing and documents the Gemini Developer API free tier on Spark without a payment method ([model guide](https://firebase.google.com/docs/ai-logic/models), [pricing](https://firebase.google.com/docs/ai-logic/pricing)). The project's actual billing plan/usage ledger was not inspected. This does not prove Nano 4.

## Local model and hybrid

Chrome 158 desktop reported Prompt API present and local model `downloadable`. `ONLY_ON_DEVICE` triggered actual initialization/download but timed out after 120 seconds, showing 53% progress. No local response was received, so Local inference is **not verified**. Chrome does not expose verifiable Gemini Nano version. Hybrid fallback is **not verified**; do not claim hackathon Nano 4 compliance.

## Configuration/service notes

Required Production public variables were confirmed present: `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`, `VITE_FIREBASE_PROJECT_ID`, `VITE_FIREBASE_STORAGE_BUCKET`, `VITE_FIREBASE_MESSAGING_SENDER_ID`, `VITE_FIREBASE_APP_ID`, `VITE_RECAPTCHA_ENTERPRISE_SITE_KEY`, and `VITE_API_URL`. Values were never printed. Firebase Console Usage and billing showed Spark and November 2026 project cost No-cost. No enforcement/provider, billing, or Hosting setting was changed; detailed AI quota usage and Vercel charges were not inspected.
# Follow-up implementation note — 2026-11-30 20:55 Asia/Hebron

- Diagnostic display now reuses the tested `describeInferenceSource()` logic so a verified `HYBRID` mode with SDK-reported `IN_CLOUD` is presented as a cloud fallback. It continues to derive the execution source from Firebase SDK metadata; no readiness state or token behavior was changed.
- No Firebase settings or AI request were changed/performed in this follow-up. Earlier verified App Check token and real `ONLY_IN_CLOUD` response remain documented below. On-device inference, Hybrid fallback success, and Gemini Nano 4 identity remain unverified.
