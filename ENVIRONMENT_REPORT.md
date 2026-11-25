# Environment report

Audit date: 2026-11-25. No Firebase API keys, App Check debug tokens, or other credentials are included in this report.

## Local environment

- Windows PowerShell, Node.js 22.19.0, npm 10.9.3, Python 3.13.7.
- React 18, Vite 6, TypeScript, Firebase JS SDK 12.19.0.
- FastAPI backend and isolated local HTTP/HTTPS fixture servers.
- The project directory has no Git repository. A filtered recovery snapshot was created at `.dev-backups/baseline-20261125-094746`; it excludes `.env.local`, dependencies, build output, logs, certificates, and credentials.
- Current `.env.local` was preserved; startup and shutdown scripts do not edit it. Only the names of Firebase variables are documented in `.env.example`.

## Firebase status

- Firebase app initialization and Gemini Developer API backend selection are implemented.
- Local App Check debug mode is restricted to Vite development on loopback. Production uses the separate reCAPTCHA v3 path; no production site key/provider has been verified.
- A real browser App Check `exchangeDebugToken` request reached Firebase but returned HTTP 400 `INVALID_ARGUMENT`: `API key not valid. Please pass a valid API key.` The browser request used the current local config, confirmed by a secret-safe hash comparison. This does not establish that the configured key is currently active or valid in Google Cloud/Firebase Console.
- App Check token acquisition therefore remains blocked. Firebase AI Logic calls are gated while App Check is unverified; no real Gemini inference request has been sent.
- Verify the active Web App key and allowed APIs in Google Cloud Console > APIs & Services > Credentials for project `unishield-ai`. No Console settings, billing, or hosting were changed.
- Authentication, Firestore persistence, and production App Check are not implemented/verified as working user flows.

## Browser and AI limitations

- Firebase Hybrid Inference code uses SDK-reported `inferenceSource` and has tested fallback paths, but neither cloud nor on-device inference has been live-verified.
- The on-device Prompt API depends on supported Chrome desktop and model availability. Runtime support/readiness was not verified in the Edge browser used for local UI diagnostics.
- No billing plan change or payment method is needed for code-side local scanner tests. Firebase/Gemini free-tier eligibility and quotas are controlled by Google and were not exercised.

## Local services

The local development stack has been observed healthy at `http://127.0.0.1:5173` and `http://127.0.0.1:18000/health`. The fixture uses dynamic loopback HTTP/HTTPS ports. Startup scripts validate recorded PID, start time, executable and command line before blocking a duplicate start or stopping a process; if process identity cannot be verified, they fail safe.

Start with `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and `./start-dev.ps1`; stop with `./stop-dev.ps1`.
