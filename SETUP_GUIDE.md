# Setup guide

## One-command local startup

From PowerShell in the project root:

```powershell
.\start-dev.ps1
```

The script starts a loopback-only fixture, FastAPI backend, and Vite frontend. It selects free ports and prints their URLs. It supplies the selected API URL and enables the fixture buttons in the Vite process environment; it does not rewrite `frontend/.env.local`. Runtime logs and the process record are written under `.dev-logs/` and `.unishield-dev-processes.json`.

Stop the processes started by this script with:

```powershell
.\stop-dev.ps1
```

The stop script validates PID, process start time, and executable path before stopping a recorded process. It leaves environment files unchanged and retains the process record if a PID cannot be validated. Never use `Stop-Process` on PIDs that do not match the project record.

## Install dependencies

Requirements: Node.js 20+, Python 3.11+, npm.

```powershell
npm install
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-test.txt
```

The test requirements include runtime packages plus `pytest` and the local TLS fixture helper.

## Manual backend/frontend startup

Backend, from `backend` with its virtual environment active:

```powershell
$env:FRONTEND_ORIGIN = "http://127.0.0.1:5173"
uvicorn app.main:app --host 127.0.0.1 --port 18000
```

Frontend, from the repository root:

```powershell
npm --workspace frontend run dev -- --host 127.0.0.1 --port 5173
```

Use a matching `VITE_API_URL` in `frontend/.env.local` if it differs from the configured local backend URL. Restart Vite after editing environment values. The API health check is `/health`.

## Test the scanner against local fixtures

The recommended `start-dev.ps1` command starts the fixture and sets the required private fixture marker automatically. It exposes fixed scenarios for HTTPS/TLS, present/missing headers, missing/secure cookie flags, HTTPS redirect, and redirect-loop handling. The endpoint only accepts scenario names and only binds/connects to explicit loopback fixture ports.

Manual use is documented in [README.md](README.md). Keep `UNISHIELD_ENABLE_LOCAL_TESTS` unset outside local development. The production/public `/api/scan` endpoint continues to require explicit authorization and rejects private/loopback targets.

## Test commands

```powershell
npm --workspace frontend run typecheck
npm --workspace frontend test -- --run
npm --workspace frontend run build
```

From `backend`:

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```

Backend integration tests use local fixtures only. On managed Windows, grant the test process local loopback bind/connect access if the sandbox blocks socket tests.

## Firebase services

Read [FIREBASE_SETUP.md](FIREBASE_SETUP.md) before attempting AI requests. App Check must return a token before the app enables Firebase AI Logic. No billing, Firebase hosting deployment, or cloud runtime is part of local setup.
