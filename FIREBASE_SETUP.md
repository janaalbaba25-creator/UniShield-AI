# Firebase AI Logic and App Check

## What the repository implements

- Firebase project: `unishield-ai` (`.firebaserc`). The existing Web App configuration is read from ignored `frontend/.env.local`; it was not changed by this work.
- Firebase JS SDK is 12.19.0. `frontend/src/services/ai.ts` uses `getAI`, `GoogleAIBackend`, `getGenerativeModel`, `PREFER_ON_DEVICE`, `ONLY_ON_DEVICE`, `ONLY_IN_CLOUD`, `initializeDeviceModel()`, and Firebase's returned `inferenceSource`.
- Cloud model: `gemini-3.5-flash-lite` through Firebase AI Logic's Gemini Developer API backend. No Gemini key or direct Google API request is in the frontend.
- An assessment explanation prefers the local model when cloud App Check is ready; otherwise it uses `ONLY_ON_DEVICE`. If local initialization/generation fails and cloud is ready, a separately requested cloud-only call is made. Each result is labeled using the SDK response source, never from a UI toggle.
- Cloud requests are blocked unless App Check has returned a token and the provider is reCAPTCHA Enterprise or a registered debug provider on local loopback development. A reCAPTCHA v3 token is explicitly rejected for the AI Logic cloud path.
- AI prompts include only the active scan's findings. Responses that cite finding IDs outside that scan are rejected. AI guidance remains separate from scanner evidence.

These statements describe the code path, not proof that Firebase credentials, provider configuration, quotas, or a real inference request work. No real inference was sent during this readiness task.

## Production App Check setup required

Firebase AI Logic web requests require App Check. The Firebase Console currently needs an attestation provider registered for the UniShield AI Web app. The frontend code supports the official reCAPTCHA Enterprise web provider for production.

1. In Google Cloud Console, create a **web score-based reCAPTCHA Enterprise key** and allow only the actual deployed frontend hostnames. Do not add localhost to the production key.
2. In Firebase Console, open **App Check > Apps**, select **UniShield AI Web**, and register/configure **reCAPTCHA Enterprise**. Review AI Logic enforcement status there without enabling or changing it as part of this code workflow.
3. Add the public site key to the frontend build environment under `VITE_RECAPTCHA_ENTERPRISE_SITE_KEY`. For local development use `frontend/.env.local`; for Vercel configure it only through its environment UI. Never commit `.env.local`, debug tokens, service-account credentials, or private keys.
4. Rebuild/restart the frontend so Vite reads the variable. In **AI Analyst > Inference diagnostics**, confirm the App Check token exchange. Then run the cloud-only diagnostic with an actual assessment and verify the returned source.
5. Inspect Firebase AI Logic request metrics and App Check status. A client-side token being returned is not by itself proof that server enforcement is configured or that Gemini inference succeeds.

The web key is a public site key; it is not a secret. However, the source code and this report deliberately do not contain its value. Follow Google's current quota/pricing terms for reCAPTCHA Enterprise and Gemini Developer API before enabling services. No billing, Console setting, or deployment change was made.

## Local debug provider

On a local loopback Vite development origin only, the code sets `self.FIREBASE_APPCHECK_DEBUG_TOKEN = true` before App Check initialization and uses Firebase SDK debug-token handling. It does not contain a fixed token. Register the SDK-generated token in Firebase Console's App Check debug-token list for the correct Web App; keep it private. Do not use a debug provider in production.

This machine's past `exchangeDebugToken` response was `API_KEY_INVALID`; this task did not retry token exchange. The current Console view indicated **Register attestation providers**, so App Check is not verified as configured for production here.

## Hybrid Web limits

Firebase's official Web hybrid guide requires Firebase AI Logic SDK 12.5.0+ and desktop Chrome 139+ for its on-device path. It uses Chrome's Prompt API. `LanguageModel` presence and `availability()` are diagnostics only; a real local result is verified only when Firebase returns a response with `inferenceSource === ON_DEVICE`. This Web integration does not reveal or prove that the model is specifically Gemini Nano 4 or a particular model version.

Official documentation:

- [Firebase AI Logic hybrid inference on Web](https://firebase.google.com/docs/ai-logic/hybrid/web/get-started)
- [Firebase AI Logic App Check](https://firebase.google.com/docs/ai-logic/app-check)
- [App Check reCAPTCHA Enterprise provider for Web](https://firebase.google.com/docs/app-check/web/recaptcha-enterprise-provider)
- [Firebase AI Logic supported models](https://firebase.google.com/docs/ai-logic/models)

## Other Firebase status

- Firebase Authentication is not implemented.
- Firestore assessment/report persistence is not implemented; the rules file is policy source only.
- Firebase Hosting is not changed by the local scripts. No deployment was performed in this task.

## Local checks

```powershell
npm --workspace frontend run typecheck
npm --workspace frontend test -- --run
npm --workspace frontend run build
```

Cloud inference remains blocked until Enterprise App Check is configured and a real request succeeds. On-device inference is independent of cloud App Check, but still requires supported Chrome, available model/runtime, a real scan, and a successful response whose source Firebase confirms.
