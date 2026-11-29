# UniShield AI

UniShield AI is a local-first passive website security assessment tool. It inspects HTTP(S) responses for TLS, redirect behavior, security headers, and cookie attributes. Use public scanning only for sites you own or are explicitly authorized to assess.

## What is implemented

- React, TypeScript, Vite frontend and FastAPI scanner API.
- Public scan endpoint with explicit authorization, public-address/DNS validation, pinned connections, safe redirect checks, request timeouts, response-size cap, and per-client rate limit.
- Separate developer fixture endpoint bound to loopback and fixed scenarios; it does not accept arbitrary local URLs.
- Separate [UniShield Security Test Lab](test-target/README.md) website with secure, misconfigured, and custom profiles. It runs on dynamic loopback HTTP/HTTPS ports and returns real headers, cookies, TLS, and redirects.
- Session-only results and browser Print to PDF export. Authentication and Firestore persistence are not implemented.
- Firebase AI Logic web hybrid code using Firebase JS SDK 12.19.0, Gemini Developer API backend, Chrome Prompt API, and the response's `inferenceSource`. AI results are grounded against scanner finding IDs. Real inference is not claimed until a live response is received.
- Production cloud AI requires a returned App Check token and the supported reCAPTCHA Enterprise provider. This code/configuration alone does not prove Console enforcement or a successful inference request.

Firebase setup and live-service limitations are documented in [FIREBASE_SETUP.md](FIREBASE_SETUP.md). No Firebase Console configuration or hosting deployment is performed by the local scripts.

## Run locally on Windows

From the repository root in PowerShell:

```powershell
.\start-dev.ps1
```

The script starts the dedicated local fixture, backend, and frontend on loopback. It selects available ports, overrides Vite environment values for the launched process only, preserves `frontend/.env.local`, and writes logs and a process record under `.dev-logs/` and `.unishield-dev-processes.json`. Stop only those verified processes with:

```powershell
.\stop-dev.ps1
```

The startup script starts the scanner fixture, Security Test Lab, backend, and frontend. It prints the local dashboard and target URLs. The normal `/api/scan` endpoint still rejects localhost/private addresses. The separate `/api/test-target-scan` endpoint accepts only the exact dynamic loopback HTTP/HTTPS port pair for the dedicated lab, verifies the lab identity marker after every redirect, and trusts its temporary development CA only for this isolated local route. Startup/shutdown records validate root and helper process identities; unknown or unverifiable processes are left alone.

If startup reports that loopback socket access is denied or the fixture does not become ready, run it from a normal developer PowerShell session with local loopback networking permitted. Do not disable the firewall or loosen URL protections to work around a managed environment policy.

## Tests

From the repository root:

```powershell
npm --workspace frontend run typecheck
npm --workspace frontend test -- --run
npm --workspace frontend run build
```

From `backend` after creating/activating `backend/.venv` and installing `requirements-test.txt`:

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```

Backend integration tests bind loopback HTTP/HTTPS fixtures and do not scan public websites. In managed environments, the test process may need permission to bind and connect to its own `127.0.0.1` fixtures.

## Important limits

- Only one final response is assessed; headers/cookies may vary by route.
- TLS is checked from the backend host; a failed or untrusted TLS connection is reported as such.
- Results and reports are held only in the current UI session. There is no authentication, cross-session history, report API, or Firestore write path.
- Firebase app configuration is present locally, but App Check token exchange and Firebase AI inference must be verified at runtime. Do not treat SDK initialization or unit tests as proof of Firebase service access.
- Public scanning requires ownership/permission. No unauthorised external scans are used in local verification.

## Project guides

- [Setup](SETUP_GUIDE.md)
- [Firebase AI Logic and App Check](FIREBASE_SETUP.md)
- [Architecture](ARCHITECTURE.md)
- [Environment report](ENVIRONMENT_REPORT.md)
- [Test results](TEST_RESULTS.md)
- [Security policy](SECURITY.md)
- [TODO](TODO.md)
- [Hackathon submission readiness package](submission/FINAL_READINESS_REPORT.md)
