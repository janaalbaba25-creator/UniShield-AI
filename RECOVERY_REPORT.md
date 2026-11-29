# UniShield AI Recovery Report

Date: 2026-11-28
Workspace: `C:\Users\HP\OneDrive\Desktop\FirebasehybridaiHackathon`

## 1. Last known working version

The latest confirmed working public backend deployment observed during this recovery is the Vercel Production deployment for commit `b1eec6e31af6bde57cf1975315c883f039ef1673` (`Align scan limits and report API edge failures`). The Vercel dashboard showed it as Ready. More importantly, the deployed public frontend completed a real assessment of `https://example.com/` during this recovery and rendered scanner findings. Earlier Ready deployments are not evidence by themselves that scanning worked. The protected backup reference remains commit `6c48373384ddf7d95ffd362aabb66b5390b2f16f`; it is older than the confirmed production deployment and was not used as a blind restore target.

## 2. Root cause of the reported regression

The exact inner exception behind the reported local generic error could not be established. In `backend/app/main.py`, the scan route maps an unexpected exception from `assess()` to the generic 502 text “Assessment could not be completed safely…”. That identifies the error-handling path, not the underlying failing scanner stage. The available local backend logs predate the reported failure and contain no matching `example.com` request or traceback, so attributing the failure to DNS, TLS, CORS, limits, or another scanner stage would be speculation.

The current public deployment did not reproduce the reported failure: the real public scan succeeded. This recovery therefore makes no speculative scanner or production changes.

## 3. Files changed

Only this report was added: `RECOVERY_REPORT.md`. No application, scanner, Firebase, Vercel, or production configuration files were changed. Before investigation, the pre-existing modified and untracked work was copied to `.dev-backups/restore-snapshot-20261128-before-recovery`; copied file hashes were checked. That snapshot preserves the work already present and is not a replacement for Git history.

## 4. Restoration strategy

No code rollback was justified by the available evidence. The live production frontend/backend pair was tested as deployed, while the exact local failure was not reproducible. No deployment, push, commit, reset, branch change, Firebase change, or Vercel setting change was performed.

## 5. Tests performed

Frontend checks, freshly run:

- `npm --workspace frontend run typecheck` — passed.
- `npm --workspace frontend test -- --run` — passed, 29 tests across 3 files.
- `npm --workspace frontend run build` — passed.

Backend safe subset, freshly run:

- `python -m pytest tests/test_abuse.py -q` — 9 passed.
- Selected pure scanner security tests — 15 passed, 7 deselected.
- Selected deployment CORS test — 1 passed, 7 deselected.

The full backend suite was not completed: broader attempts stalled in asynchronous/network tests and were interrupted. Local scanner integration with Test Lab was also blocked because `start-dev.ps1` failed its local target readiness check after 15 seconds. Its logs had no Python exception; the startup script’s ownership checks refused to terminate PIDs it could not verify. Those PIDs were subsequently confirmed no longer running. No process was force-terminated.

## 6. Actual scanner results

A single real production UI scan was submitted for the authorized target `https://example.com/`. The deployed app rendered a score of 75/100 and six findings:

1. Missing Strict-Transport-Security — Medium.
2. Missing Content-Security-Policy — Medium.
3. Missing X-Content-Type-Options — Low.
4. Missing X-Frame-Options — Low.
5. Missing Referrer-Policy — Low.
6. Missing Permissions-Policy — Informational.

The UI renders a result only after `scanSite()` receives an OK API response, and FastAPI’s `/api/scan` route defaults to HTTP 200. Thus the successful assessment establishes a successful 2xx API path and the route’s response status is 200 by implementation; an independent browser network capture of that POST status was not recorded. Vercel runtime logs recorded the scanner’s outbound target request as `GET https://example.com/` returning `HTTP/1.1 200 OK`. This is the target response status, not the API POST status. No complete local scan was produced in this recovery.

## 7. Security controls preserved

No scanner code was changed. The current scanner retains public-target IP validation and DNS pinning (`resolve_public_target` and `PinnedAsyncBackend`), redirect destination revalidation, TLS certificate verification and SNI, bounded streaming response reads (`MAX_RESPONSE_BYTES`), and the overall scan deadline. Local Test Lab routes remain governed by the backend’s existing environment restrictions. No private-address allowance or public scan bypass was introduced.

## 8. Remaining issues

- The specific historical local 502 still needs a matching backend traceback to identify its true inner cause.
- Local Test Lab startup could not pass its 15-second target readiness check in this recovery environment, preventing an end-to-end local scan.
- Full backend suite completion remains unverified because network/async tests stalled.
- The production scan path worked in the one real public assessment performed here; this is not a broad reliability guarantee.

For a useful reproduction, start the stack using `.\start-dev.ps1`, make one authorized scan, then inspect the new run’s `.dev-logs` files and backend traceback before changing scanner code. Stop only processes that `.\stop-dev.ps1` can positively verify as owned by the project.

## 9. Exact Git state

At investigation start, the branch was `vercel-deployment` at `b1eec6e31af6bde57cf1975315c883f039ef1673`. `main` remained at `6c48373384ddf7d95ffd362aabb66b5390b2f16f`; tag `backup-before-hosting-changes` remained at `8203de94758a5e6f3595b390e1b8c79403f7fbd9`. Pre-existing uncommitted frontend AI/Firebase and documentation changes were preserved. No commit, push, reset, branch change, or tag change was made during recovery.

## 10. Production readiness

The currently published scanner is operational for the one real assessment verified against `example.com`; no restoration deployment is indicated by the evidence. The local error’s precise cause and local end-to-end behavior remain unverified. Production should not be described as broadly validated from this single scan. No production restoration or configuration action was performed.
