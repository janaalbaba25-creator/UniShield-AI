# UniShield AI — Firebase AI Logic Hybrid Inference Evidence

**Evidence cut-off:** 2026-11-30 (Asia/Hebron)
**Source branch and commit:** `vercel-deployment` / `31bf5bf26900152e2bf9c9e378cfe45f733aabcb`
**Production frontend:** https://unishield-ai-frontend-demo.vercel.app/
**Production backend:** https://unishield-ai-backend-demo.vercel.app/

## Result summary

| Path or requirement | Result | Direct evidence and limit |
|---|---|---|
| Firebase AI Logic Web integration | Implemented in source | `frontend/src/services/firebase.ts` initializes the Firebase app, App Check and AI Logic. `frontend/src/services/ai.ts` calls `getGenerativeModel()` / `generateContent()` using Firebase AI Logic Web. Installed Firebase JS SDK was verified as 12.19.0. |
| Cloud-only inference | **Verified in a prior production browser session** | The `ONLY_IN_CLOUD` diagnostic received a real response and the UI verified the SDK response source as `CLOUD_ONLY`. This request was not repeated after the latest UI-only Production deployment. |
| Production App Check token | **Verified in a prior production browser session** | The public diagnostics displayed that the Firebase SDK returned an App Check token using the reCAPTCHA Enterprise provider. The subsequent cloud request also returned successfully. This does not prove token issuance remains healthy after every future deployment; it was not repeated after the latest UI-only deployment. No token value is included here. |
| On-device-only inference | **Not verified; prior attempt failed** | Chrome 158 desktop reported Prompt API availability and model availability `downloadable`. The real `ONLY_ON_DEVICE` initialization/download did not complete: it timed out at 120 seconds while progress showed 53%. No local model response or `ON_DEVICE` source was received. |
| Real `PREFER_ON_DEVICE` hybrid fallback | **Not verified** | Source uses Firebase `PREFER_ON_DEVICE` when the device API and cloud gate are available and accepts only Firebase's `inferenceSource`. Unit tests cover source labeling and explicit fallback behavior with mocked dependencies; they are not live hybrid evidence. No real request was observed switching from local to cloud. |
| AI Analyst grounding | **Verified for one prior response** | A real cloud answer discussed observed HSTS/CSP findings from the selected example.com assessment and cited evidence (`not present`). Source validates returned evidence IDs against that scan. This is one assessment/response, not a general accuracy guarantee. |
| Latest Production behavior | **Deployment and static asset checks verified; AI not re-run** | Deployment `dpl_AsLwREb6X9UY6VxZKYt9p4QcvJr5` is Ready. Production frontend and JS asset returned HTTP 200; backend `/health` returned HTTP 200. The `PREFER_ON_DEVICE` diagnostic was present in the bundle. No token exchange, model request, or scanner request was sent after this deployment. |
| Gemini Nano 4 identity | **Not verified; not claimed** | The application sees Chrome's Prompt API and Firebase's `ON_DEVICE` / `IN_CLOUD` source metadata, but the runtime evidence available here does not identify the exact local model version as Gemini Nano 4. |

## Implementation trace

- `frontend/src/services/firebase.ts`: initializes the default Firebase app, configures the production reCAPTCHA Enterprise App Check provider from Vite configuration, obtains the SDK token, and gates cloud AI readiness on the configured/returned App Check state. Production does not use a debug provider.
- `frontend/src/services/ai.ts`: sets `PREFER_ON_DEVICE` for the normal AI explanation path when local Prompt API and cloud readiness are available; selects strict `ONLY_ON_DEVICE` where cloud is not ready; and uses `ONLY_IN_CLOUD` for cloud-only tests and scan questions. It accepts only Firebase's returned `inferenceSource`, labels a verified cloud fallback as cloud fallback, and validates evidence IDs against actual scanner findings.
- `frontend/src/components/AIDiagnostics.tsx`: displays browser/API/model status, initialization progress, App Check token status, selected mode and latest verified source. The explicit diagnostic buttons exercise strict `ONLY_ON_DEVICE`, `ONLY_IN_CLOUD`, and `PREFER_ON_DEVICE` paths. The current production JavaScript bundle contains the new preferred-mode button; the actual hybrid model request was not re-tested after deployment.

The hybrid path is not equivalent to the two individual path tests. `ONLY_IN_CLOUD` passing and `ONLY_ON_DEVICE` failing do not establish that `PREFER_ON_DEVICE` correctly fell back in a live session. The next conclusive test must use a real assessment, invoke the preferred path, receive a real response, and record Firebase's response source. If the result is `IN_CLOUD`, the UI must explicitly report cloud fallback. If no response or source is returned, the test is not passed.

## Automated test evidence (mocked/unit only)

The current local working tree reports 41/41 frontend tests passing, frontend TypeScript typecheck passing, a Vite production build passing (1,594 modules), and 78/78 backend tests passing with one existing Starlette/httpx deprecation warning. `frontend/src/services/ai.test.ts` verifies mode selection, strict local/cloud expectations, preferred hybrid selection, reported local/cloud source and fallback handling, and evidence grounding using mocked Firebase dependencies. These tests establish code-path behavior only; they do not establish real model availability or Firebase service success. The three new hybrid diagnostic tests are unit tests and are not presented as live Firebase evidence.

## Official platform constraints

- Firebase's current Web hybrid setup guide says the Firebase AI Logic JS SDK must be 12.5.0 or later and Web on-device support runs in desktop Chrome 139+. UniShield's installed SDK is 12.19.0. See [Firebase hybrid Web setup](https://firebase.google.com/docs/ai-logic/hybrid/web/get-started).
- The Firebase guide requires `initializeDeviceModel()` after a user interaction and before the model prompt. Initial model download may take several minutes. The documented mode and response-source API is described in [Firebase hybrid configuration options](https://firebase.google.com/docs/ai-logic/hybrid/web/configuration-options).
- Chrome's built-in Prompt API has browser/OS/hardware/storage prerequisites; API presence alone is not proof the model is ready. See [Chrome Prompt API](https://developer.chrome.com/docs/ai/prompt-api) and inspect `chrome://on-device-internals` locally for model status.
- The current #BuildHybridAI 2026 rules explicitly require Web (Chrome) integration with Gemini Nano 4 via Firebase AI Logic, require App Check, a public open-source repository and a public YouTube demo of at most three minutes in English or with English subtitles. See [official rules](https://firebasehybridaihackathon.devpost.com/rules). UniShield's exact local model identity, public repository visibility and video URL are not verified here.

## Required next verification

1. In supported desktop Chrome, inspect the actual on-device model status at `chrome://on-device-internals`; do not equate `downloadable` with `available` or a completed initialization.
2. With the latest public deployment, run the strict local diagnostic again after model initialization completes. Require a real response and SDK source `ON_DEVICE`.
3. Run a separate strict cloud diagnostic and record a real response plus `IN_CLOUD` (prior session already has this evidence, but it should be reconfirmed on the deployed revision if current-state proof is needed).
4. Run the normal preferred mode on a real assessment where the local path is unavailable. Require a real response and Firebase source `IN_CLOUD`, and verify the app calls it a cloud fallback. Also test the preferred mode with a ready local model and require `ON_DEVICE` if claiming both directions of hybrid selection.
5. Confirm the model meets the event's exact Gemini Nano 4 requirement using evidence exposed by the supported runtime or official product documentation. If that cannot be established on Web, do not claim that requirement is met.
6. Complete the Devpost submission, publish the repository publicly only after owner approval, and provide the required public YouTube demo link. These are submission actions, not completed technical tests.

No billing was enabled, no payment method was requested, no Firebase/Vercel environment configuration was changed in this evidence update, and no scanner security control was changed. After explicit owner approval, the GitHub repository was made public, its default branch was set to `vercel-deployment`, and an unauthenticated page request returned HTTP 200. GitHub's license endpoint recognizes the completed root license as Apache-2.0. The earlier 404 observation was before this approved visibility update.
