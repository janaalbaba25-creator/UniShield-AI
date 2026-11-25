# Firebase AI Logic and App Check setup

## Current local implementation

- Firebase project in `.firebaserc`: `unishield-ai`.
- The registered Web App configuration is read from `frontend/.env.local` using `VITE_FIREBASE_*` variables. This file is ignored and must not be copied into reports or logs. The Firebase Web API key is public client configuration, not a service-account secret; still keep it out of reports.
- Installed Firebase JS SDK: `12.19.0` (`firebase/ai`). The code uses `getAI`, `GoogleAIBackend`, `getGenerativeModel`, `InferenceMode.PREFER_ON_DEVICE`, `initializeDeviceModel`, and the response's `inferenceSource`.
- The configured cloud model is `gemini-3.5-flash-lite` through the Gemini Developer API backend. No direct Gemini endpoint or server-side key is used.
- Assessment explanations prefer local inference, then accept the actual source reported by Firebase. If local initialization fails, or a local generation call rejects, the code makes a separate cloud-only request and labels the fallback. Questions are cloud-only. Results are not described as local/cloud until a valid Firebase source and grounded response are returned.
- AI prompts contain the current scan's findings and the user's question; finding IDs not present in that scan are rejected. Cloud inference sends those findings to Firebase.
- The Settings page separates configuration, App Check token status, browser/model availability, and successful AI inference. An SDK import, an initialized provider, or a unit test does not mean a real request succeeded.

## App Check local development

For `localhost`/loopback Vite development only, the code sets `self.FIREBASE_APPCHECK_DEBUG_TOKEN = true` before `initializeAppCheck`. The SDK creates and stores a debug token in that browser profile. No fixed token or token environment variable is used by the app. The production path remains separate and needs the configured reCAPTCHA v3 site key.

Firebase requires a locally generated debug token to be registered manually:

1. Run the app from a loopback origin and open the browser developer console.
2. Firebase prints a new debug token there; keep it private and do not paste it into source files, tickets, reports, or this chat.
3. In Firebase Console, open **Security > App Check > Apps**, select **UniShield AI Web**, open **Manage debug tokens**, and register that token.
4. Reload the page. Settings should show that an App Check token was returned before AI requests are enabled.

The Firebase SDK can print the local debug token itself; this application does not log it. Firebase warns that debug tokens grant access from unverified devices and must be kept secret. See [Firebase App Check debug provider documentation](https://firebase.google.com/docs/app-check/web/debug-provider).

## Diagnosing `API_KEY_INVALID` from `exchangeDebugToken`

The app now attempts an App Check token exchange and surfaces a sanitized result in **Settings & diagnostics**. It redacts API-key-shaped strings from displayed error messages and blocks Firebase AI client creation unless the exchange succeeds. This checks token exchange only; it does not call Gemini.

Firebase's official troubleshooting guidance for `API key not valid` says the key in the Firebase configuration may not exist or may not be set up for that app/project. In Google Cloud Console, use **APIs & Services > Credentials** to confirm that the key in the registered Firebase Web App configuration is the valid key for project `unishield-ai`. If the key is valid, confirm it is enabled and its API restrictions allow Firebase App Check (`firebaseappcheck.googleapis.com`) and Firebase AI Logic (`firebasevertexai.googleapis.com`) as applicable. Check the Firebase Web App configuration and project association; do not paste the key into diagnostics or logs. See [Firebase AI Logic error troubleshooting](https://firebase.google.com/docs/ai-logic/error-codes).

The source tree cannot change a disabled/mismatched API key or enable a Google API. No Console settings were changed. The current local files can be checked for project/app ID consistency, but that cannot prove Google's servers accept the key. Fully stop and restart Vite after any environment change; the startup script avoids rewriting `.env.local` and starts a fresh Vite process.

## Provider, model, and billing

For cloud fallback, select **Gemini Developer API** in Firebase AI Logic. Do not choose the Agent Platform/Vertex AI backend for this local Spark-only setup. Firebase documents a no-payment-method free tier for Gemini Developer API on Spark, with model-specific limits and quotas. The current `gemini-3.5-flash-lite` model is listed as not requiring billing. Quotas and model availability still apply; no request should be sent until App Check verifies successfully. See [Firebase AI Logic pricing](https://firebase.google.com/docs/ai-logic/pricing) and [supported models](https://firebase.google.com/docs/ai-logic/models).

Firebase automatically enforces App Check for AI Logic as of November 2, 2026. A valid App Check token is required for cloud inference. Local inference uses Chrome's Prompt API and does not require a Gemini API call, but the current app gates Firebase AI use on a verified App Check token so cloud fallback cannot be attempted with an unverified setup. See [Firebase AI Logic App Check guidance](https://firebase.google.com/docs/ai-logic/app-check).

## On-device support

Firebase's web hybrid inference uses Chrome's Prompt API. Official support requires desktop Chrome 139 or later, API/model availability, a compatible local model, sufficient disk space, and any Chrome flags required by that installation. The model may download on first use. Browser version detection alone does not prove that the local model is ready. `initializeDeviceModel()` is invoked from the user's Analyst action; after a successful request, the actual `inferenceSource` determines the UI label. See [Firebase hybrid web setup](https://firebase.google.com/docs/ai-logic/hybrid/web/get-started) and [configuration options](https://firebase.google.com/docs/ai-logic/hybrid/web/configuration-options).

## Not implemented

- Firebase Authentication sign-in and user state.
- Firestore assessment/report persistence. Firestore rules exist as a policy file but are not deployed by local setup.
- Firebase Hosting deployment. `firebase.json` contains a Hosting target; no deployment was performed.
- Live Gemini inference success has not been claimed unless the browser's AI response displays a Firebase-confirmed source. Mocked unit tests verify control flow only.

## Local checks

```powershell
npm --workspace frontend run typecheck
npm --workspace frontend test -- --run
npm --workspace frontend run build
```

The local token-exchange status is visible in **Settings & diagnostics**. Test scanner scenarios from **New assessment** without sending a public-site scan. Do not click the AI Analyst action until Settings reports a verified App Check token and the Spark provider/model setup has been confirmed.
