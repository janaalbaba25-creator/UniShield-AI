# Test results

Date: 2026-11-25. Automated tests use loopback fixtures only; public targets were not scanned. No Firebase inference request was made.

## Automated tests

- Backend: `backend\.venv\Scripts\python.exe -m pytest tests -q` — **35 passed**, 1 upstream Starlette/httpx deprecation warning.
- Frontend typecheck: `npm run typecheck` — **passed**.
- Frontend unit tests: `npm test -- --run` — **16 passed** (8 AI-service tests and 8 Firebase/App Check tests).
- Production build: `npm run build` — **passed** (Vite 6.4.6, JS bundle 297.19 kB / 80.86 kB gzip).
- Production App Check debug guard: inspected built JavaScript; the application's `FIREBASE_APPCHECK_DEBUG_TOKEN=true` assignment is absent.
- `start-dev.ps1` and `stop-dev.ps1` parse successfully in PowerShell. Their process checks include PID, start time, executable, and command line; they fail safe when identity cannot be established.

## Local end-to-end assessment

The browser UI was exercised through Vite → API client → FastAPI → local fixture → scanner → rendered results. All fixture responses and evidence were obtained from the actual local servers:

| Scenario | Observed result |
|---|---|
| HTTPS/TLS fixture | Real TLS handshake; self-signed certificate correctly reported as untrusted. |
| Present security headers over HTTP | Observed CSP `default-src 'self'`; HSTS `max-age=31536000`; XCTO `nosniff`; XFO `DENY`; Referrer-Policy `strict-origin-when-cross-origin`; Permissions-Policy `camera=(), microphone=()`. Scanner reported HTTP transport/HSTS ineffective on HTTP, and did not report the present headers missing. |
| Missing security headers | Actual response omitted CSP, HSTS, XCTO, XFO, Referrer-Policy, and Permissions-Policy; scanner findings identified each absence with `not present` evidence. |
| Missing cookie flags | Actual `Set-Cookie: sid=test123; Path=/`; scanner identified missing `Secure`, `HttpOnly`, and `SameSite`. |
| Secure cookie | Actual cookie contained the secure flags; no cookie-flag finding. |
| HTTP-to-HTTPS redirect | Redirect measured from actual HTTP response; evidence included status 200 and final HTTPS fixture URL. |
| Redirect loop | Safely blocked and rendered as an error; no fabricated scan result. |

The HTTPS fixture deliberately uses an untrusted local development certificate. Its failure is an expected measured TLS result. Public scanner restrictions, redirect validation, DNS/IP pinning, streaming response-size cap, and explicit scan authorization are covered by backend tests; no public destination was contacted.

## Live Firebase diagnostic (not an inference test)

- In a real local browser, App Check's `exchangeDebugToken` preflight returned HTTP 200 and the POST returned HTTP 400 `INVALID_ARGUMENT`: `API key not valid. Please pass a valid API key.` The key itself was not printed; a secret-safe hash check showed the request used the local configured key.
- App Check is **not ready**; Firebase AI is gated. No Gemini `generateContent` request was made, and no real cloud/on-device inference is claimed.
- Manual Console investigation is required to verify the active Web App API key and Google API restrictions for `unishield-ai`. Do not disable App Check to bypass this error.

## Warnings and limits

- One Starlette deprecation warning is emitted by the current FastAPI TestClient dependency; all 35 tests pass.
- Firebase Authentication, Firestore persistence, production App Check, live Gemini cloud inference, and Chrome Prompt API model readiness remain unverified.
- The unauthenticated Firebase API-key failure is an external configuration blocker; no Firebase Console, billing, or deployment changes were made.
