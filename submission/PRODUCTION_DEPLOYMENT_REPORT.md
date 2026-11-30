# Production Deployment Report

**Updated:** 2026-11-30 21:52 Asia/Hebron
**Status:** Latest frontend Production deployment verified; overall product is PARTIALLY READY.
**Deployed source commit:** `31bf5bf26900152e2bf9c9e378cfe45f733aabcb`

## Deployment

- Frontend: https://unishield-ai-frontend-demo.vercel.app/
- Backend: https://unishield-ai-backend-demo.vercel.app/
- Health: https://unishield-ai-backend-demo.vercel.app/health
- New Production deployment: `dpl_2x2XZAGKK1jr6KJS6u2CNZ5HkRrs`; Vercel reported `READY`, target `production`; alias points to the public frontend URL.
- Live smoke: frontend GET 200; backend health GET 200; browser loaded the public application and completed an assessment/AI flow.

## Change and root cause

The Vercel Production `VITE_FIREBASE_API_KEY` was stale relative to the current registered Firebase Web App configuration, despite matching the former local value. The Firebase app/project IDs were already correct. Updated the single Vercel Production variable to the key retrieved from Firebase app config (the public Firebase web key) with Vercel variable type `config`; updated the corresponding local ignored `frontend/.env.local` value. No other Production variable was changed. A fresh environment pull was compared in memory and matched the official Firebase config. Site key presence, app/project IDs and `VITE_API_URL` were also confirmed without printing values.

The newly built public JS bundle was fetched and compared in memory. It contains the expected Firebase key/config, Enterprise site key and backend URL; no localhost/127.0.0.1 API URL was found.

## Live feature verification

- Browser App Check diagnostics: token returned using `recaptcha-enterprise`.
- `ONLY_IN_CLOUD` diagnostic: passed; source shown as `CLOUD_ONLY`.
- AI Analyst returned an actual Firebase response grounded in observed example.com HSTS/CSP findings and evidence.
- Live scanner assessment of `https://example.com`: completed; status 200, score 75/100, six missing-header findings.

## Not verified / not claimed

- `ONLY_ON_DEVICE` timed out after 120 seconds during Chrome model initialization/download (53% displayed). No on-device response verified; no Gemini Nano version exposed by the browser.
- Hybrid on-device-to-cloud fallback was not proven. Cloud inference and App Check were independently verified.
- Backend was not redeployed; its existing public deployment returned health 200.
- Firebase Console read-only check showed Spark and November 2026 project cost No-cost. Vercel account plan and detailed AI usage were not inspected. No billing, card, plan or Firebase settings changed.
- Vercel did not display a source Git SHA in CLI output. Deployment was created from the local working-tree code at the stated HEAD. `main`/backup remained unchanged.

## Build/test evidence

Frontend 38/38 tests, typecheck, and production build passed (1,594 modules); backend 78 tests passed with one deprecation warning. Full logs are summarized in `FINAL_TEST_EVIDENCE.md`.
# Follow-up deployment status — 2026-11-30 20:55 Asia/Hebron

- No deployment was attempted: `vercel whoami` could not reach `api.vercel.com` because its hostname did not resolve. GitHub remote lookup and current public endpoint checks were likewise blocked by DNS before HTTP.
- A narrow diagnostic UI source change is committed locally as `2a2da6ca4c5e3052afd2bd62328842764c5dd319` and verified by tests/build. Initial staging was denied by the workspace, but staging/commit later succeeded with authorized elevated execution. The push and production deployment remain incomplete due to DNS failure.
- Do not treat earlier Production status as a verification of this changed source. The existing deployment was not modified in this follow-up.

## DNS/connectivity check — 2026-11-30 20:59 Asia/Hebron

- DNS resolution failed for `github.com`, `vercel.com`, `unishield-ai-frontend-demo.vercel.app`, and `unishield-ai-backend-demo.vercel.app` with `No such host is known`.
- Read-only `nslookup github.com` showed the configured resolver as `127.0.0.1`; the resolver timed out repeatedly and reported that default servers were unavailable. A Windows DNS client configuration query was blocked by local CIM access policy, so no upstream DNS server could be identified. No DNS, VPN, adapter, or proxy setting was changed.
- HTTPS GET checks to GitHub, Vercel, the frontend, and backend `/health` all failed before HTTP because the hostnames could not resolve. No remote state is claimed from these checks.
- Local Git verification: branch `vercel-deployment`, HEAD `2a2da6ca4c5e3052afd2bd62328842764c5dd319`; `origin/vercel-deployment` tracking ref remains `2333a0b43f7713893fac9a42b3d837e720552401`, so local is ahead by one commit. Local `main` remains `6c48373384ddf7d95ffd362aabb66b5390b2f16f`; the annotated backup tag object is `8203de94758a5e6f3595b390e1b8c79403f7fbd9` and its peeled commit remains `6c48373384ddf7d95ffd362aabb66b5390b2f16f`.
- Push and deployment were not attempted while DNS was unavailable. Next manual action: restore the local DNS resolver/service that should answer on `127.0.0.1`, or reconnect to a network with a working DNS resolver; verify `nslookup github.com` succeeds. Then the existing local commit can be pushed and deployed without rewriting it.

## Deployment follow-up — 2026-11-30 21:07 Asia/Hebron

- Branch and commit verified locally: `vercel-deployment` at `2a2da6ca4c5e3052afd2bd62328842764c5dd319`. Local `main` remains `6c48373384ddf7d95ffd362aabb66b5390b2f16f`; the existing backup tag was not changed. Local `origin/vercel-deployment` tracking ref is `2333a0b43f7713893fac9a42b3d837e720552401`, so the requested commit is not yet confirmed on GitHub.
- Local Vercel metadata identifies `unishield-ai-frontend-demo` and `unishield-ai-backend-demo`. `vercel whoami` failed because `api.vercel.com` could not resolve. A second current connectivity check again failed DNS for all four requested hosts; TCP 443 checks returned `False`. No Git fetch/push or Vercel deployment was attempted in this run.
- Consequently, the public frontend and backend URLs remain the intended URLs (`https://unishield-ai-frontend-demo.vercel.app/`, `https://unishield-ai-backend-demo.vercel.app/health`), but their live HTTP status and current deployment content were **not verifiable**. Production environment variables were not inspected or changed. Backend source did not change and was not redeployed.
- Current regression checks: frontend **38/38**, TypeScript **passed**, production build **passed** (1,594 modules, with process-scoped production `VITE_API_URL`), backend **78 passed** with one Starlette/httpx deprecation warning. The built local bundle contains the expected backend URL and Cloud fallback diagnostic label; no localhost API origin was found. This is local build evidence, not deployed evidence.
- No Firebase/App Check/inference/scanner behavior was changed or retested live. Earlier real App Check/cloud/scan evidence and unresolved on-device/Hybrid limitations remain as stated in the readiness and evidence reports.
- Required next action: restore DNS resolution on this machine/network (`nslookup github.com` currently times out against local resolver `127.0.0.1`). Then fetch and compare `origin/vercel-deployment`, push the existing commit without force, deploy the frontend, and perform HTTP/bundle checks. No billing or payment action is required or authorized.
- Additional read-only diagnosis: Windows `Dnscache` is **Running** with Automatic startup, but `netstat` showed no local UDP or TCP listener on port 53. The configured loopback resolver therefore has no visible DNS server/proxy answering requests. Restore the local DNS proxy/VPN component that owns `127.0.0.1`, or reconnect to a network with working DNS; do not change unrelated adapter settings.

## GitHub synchronization and Production deployment — 2026-11-30 21:16 Asia/Hebron

- Current host DNS now uses Wi-Fi resolver `192.168.0.1`; default and router lookups for GitHub matched. Direct lookup through `1.1.1.1` also succeeded with a different valid A answer. No effective NRPT rules, enabled user/WinHTTP proxy, active VPN adapter, or local port-53 listener was found. `Dnscache` is running. The historical cause of the prior `127.0.0.1` resolver state is not identified; no network setting or service was changed.
- GitHub: fetched `origin/vercel-deployment`, verified it was an ancestor, and pushed without force. Remote `vercel-deployment` now points to `2a2da6ca4c5e3052afd2bd62328842764c5dd319`. Remote `main` remains `6c48373384ddf7d95ffd362aabb66b5390b2f16f`; the annotated backup tag object remains unchanged and peels to that same commit.
- Vercel frontend Production deploy: **READY**, deployment `dpl_D3vtMwfQ3Ei5TZrhNxvCJycfSZMw`, alias `https://unishield-ai-frontend-demo.vercel.app/`. The Vercel CLI reported `target=production`, `readyState=READY`. Existing Production environment variable names were present; values were not deliberately retrieved or changed. No backend source changed, so backend was not redeployed.
- Public checks after deployment: frontend HTTPS **200**; production JavaScript asset **200**; backend `/health` **200**, body status `ok` / service `unishield-api`. Browser loaded the public UniShield dashboard.
- Deployed bundle boolean checks: expected backend origin present; localhost/127.0.0.1 API origin absent; Firebase AI model code and App Check `recaptcha_enterprise`/`getToken` code present; updated `Cloud fallback (Firebase confirmed)` diagnostic present. No Gemini/Groq provider-key patterns, service-account marker, or PEM private-key marker were found. Firebase's public Web API-key field is normal client configuration, not a private credential.
- Regression tests in this run: Frontend **38/38 passed**, TypeScript **passed**, production build **passed** (1,594 modules), backend **78 passed** with one existing Starlette/httpx deprecation warning. The scanner code and controls were untouched.
- The prior real App Check token, real `ONLY_IN_CLOUD` response, and live scanner findings remain evidence from the earlier browser run. No AI inference or scan was repeated after this UI-only deployment; current App Check token issuance and Gemini response were not independently reverified after this deployment. On-device inference, Hybrid fallback, and Gemini Nano 4 remain unverified.
- Three submission report files have local uncommitted updates to capture this run. No application code remains uncommitted; no additional commit was created for these report-only updates.

## Hybrid diagnostic production deployment — 2026-11-30 21:52 Asia/Hebron

- The reviewed update was committed as `31bf5bf26900152e2bf9c9e378cfe45f733aabcb` and pushed to `vercel-deployment` without force. The remote branch matches; `main` and the backup tag remain at the protected backup commit `6c48373384ddf7d95ffd362aabb66b5390b2f16f`.
- Vercel deployment `dpl_AsLwREb6X9UY6VxZKYt9p4QcvJr5` was confirmed **READY** for Production on `https://unishield-ai-frontend-demo.vercel.app/`. No card, billing, or paid-plan prompt occurred; no environment variable was changed.
- Frontend HTML **200**, production JavaScript **200**, backend `/health` **200**. The deployed JavaScript includes the new `PREFER_ON_DEVICE` diagnostic and contains no local API origin or private-key/provider-secret marker. Backend source was unchanged and not redeployed.
- Tests after the code change: Frontend **41/41**, TypeScript **passed**, production build **passed** (1,594 modules); Backend **78/78**, one pre-existing Starlette/httpx deprecation warning.
- The new diagnostic enables an actual preferred-mode check but no new Firebase AI, App Check, or scanner request was made after deployment. The earlier real cloud/App Check and scanner evidence remains historical. Local inference and live hybrid fallback remain unverified.
- Unauthenticated GitHub page access returned 404 although authenticated Git operations succeeded, consistent with a private repository. The public repository requirement remains blocked pending owner authorization to change visibility. No Devpost entry or demo video was published.

## Approved public repository and license verification — 2026-11-30

- After the owner approved public visibility, GitHub API reports `private=false`; unauthenticated repository and `vercel-deployment` branch pages returned HTTP 200.
- The root `LICENSE` on `vercel-deployment` was completed from GitHub's canonical Apache-2.0 text because the earlier file was truncated and GitHub reported `NOASSERTION`. The repository default branch is now `vercel-deployment`; GitHub's license API reports `Apache-2.0`.
- This changed repository visibility/default-branch metadata and the license file on `vercel-deployment`. The `main` branch commit and backup tag were not modified. The frontend deployment remains `dpl_AsLwREb6X9UY6VxZKYt9p4QcvJr5`; no redeployment was required for this repo-only update.
- No Devpost entry or video was published.
