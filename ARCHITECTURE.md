# UniShield AI architecture

## Frontend

- `frontend/src/pages/App.tsx`: dashboard, New Assessment, assessment results, Reports, Analyst, and Settings. Scan and AI result objects live in React session state; refresh clears them. Dashboard score and severity graphics use only the current scan and show empty states without scan data.
- `frontend/src/services/api.ts`: sends public scans to `/api/scan` with explicit confirmation, and sends fixed fixture scenario names to `/api/test-scan`.
- `frontend/src/services/firebase.ts`: initializes the default Firebase app using local Web App configuration, detects stale default-app configuration during Vite hot reload, sets the App Check debug flag only on loopback development hosts, initializes App Check, requests and validates a token, and exposes reactive, sanitized status. AI SDK access is blocked until App Check token exchange succeeds.
- `frontend/src/services/ai.ts`: initializes the Firebase AI Logic Gemini Developer API backend, prefers on-device Chrome Prompt API for assessment explanations, uses explicit cloud-only fallback on local model initialization or generation errors, and requires Firebase's actual response source. User questions are cloud-only. The response must cite finding IDs from the current scan.
- `frontend/src/styles.css`: responsive dashboard styling, including data-empty states.

## Backend

- `backend/app/main.py`: FastAPI routes, CORS, explicit public-scan authorization, per-client request rate limiting, local fixture route restriction, and safe exception mapping.
- `backend/app/security/url_guard.py`: validates HTTP(S), ports, URL credentials, public/global IP addresses, DNS answers, loopback, private, reserved, and metadata targets. Local tests use a separate guard that allows only `127.0.0.1` and explicitly assigned fixture ports.
- `backend/app/scanner/engine.py`: TLS certificate, final response header, cookie, and redirect checks. Network connections are pinned to resolved/approved addresses; proxy environment variables are ignored; redirects are revalidated; response bodies are streamed and capped; only the HTTPS input path omits HTTP-to-HTTPS observations.
- `backend/app/local_test_server.py`: deterministic local HTTP/HTTPS endpoints for observed fixture responses. It binds only IPv4 loopback and adds a per-run fixture marker.

## Firebase configuration

- `.firebaserc` selects project `unishield-ai`.
- `firebase.json` defines a Firebase Hosting static target. The local startup scripts do not deploy it.
- `firestore.rules` describes UID-scoped document access; no frontend auth or Firestore write code currently uses it.
- `frontend/.env.local` is ignored and contains Web App configuration and local API/test settings. Do not include its values in reports. Public Firebase Web config is not a server credential; no service-account key belongs in the frontend.

## Tests and operations

- Backend unit and local API integration tests run against loopback fixtures only.
- Frontend tests mock Firebase responses to verify source/fallback/grounding/status behavior; they do not prove live Firebase inference.
- `start-dev.ps1` starts fixture, API, and Vite on loopback, using per-process Vite overrides so `.env.local` stays unchanged. It archives a stale PID record only after checking recorded processes.
- `stop-dev.ps1` stops only process records that still match PID, start time, and executable path; unverifiable records are retained.

## Boundaries and incomplete features

- Normal public scans require user authorization and reject localhost/private addresses; only the separate fixed-scenario test route accesses loopback.
- Results/history are session-only. Authentication, Firestore persistence, server report generation, and cloud deployment are not implemented.
- App Check SDK initialization is distinct from a successfully returned token. Firebase AI inference is distinct again; the UI marks it verified only after a valid response source and grounded output.
