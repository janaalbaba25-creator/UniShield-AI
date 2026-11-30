# Hackathon Submission Compliance Matrix

Evidence status as of 2026-11-30. `VERIFIED` means direct evidence exists for the stated scope only; one scan does not imply broad availability. Production deployment was verified for commit `31bf5bf26900152e2bf9c9e378cfe45f733aabcb`. The latest live AI and scanner actions were not repeated after this deployment.

| Requirement | Status | Evidence / gap |
|---|---|---|
| Web application | VERIFIED | React/Vite frontend; no native Android/iOS app is claimed. |
| Firebase AI Logic Web SDK | VERIFIED IN SOURCE; LIVE CLOUD PATH VERIFIED ON PRIOR PRODUCTION BUILD | Firebase JS SDK 12.19.0, `GoogleAIBackend`, and Gemini Developer API are configured. A real cloud response was previously received; not repeated after the latest UI-only deployment. |
| Hybrid modes/source reporting | PARTIALLY IMPLEMENTED | `PREFER_ON_DEVICE`, `ONLY_ON_DEVICE`, `ONLY_IN_CLOUD`, and Firebase `inferenceSource` are implemented and unit-tested. Real cloud-only path is verified; real hybrid selection/fallback is not. |
| Real on-device inference | NOT VERIFIED | Chrome Prompt API reported the model downloadable, but initialization timed out after 120 seconds at 53%; no local response/source was returned. |
| Gemini Nano 4 identity | NOT VERIFIED / NOT CLAIMED | The app's Web/Prompt API evidence does not expose a verifiable exact model version. |
| Real cloud inference | VERIFIED ON PRIOR PRODUCTION BUILD | `ONLY_IN_CLOUD` returned a real response with Firebase-reported source `CLOUD_ONLY`; the test followed successful App Check token issuance. Not repeated after the latest UI-only deployment. |
| Firebase App Check production provider | VERIFIED ON PRIOR BROWSER SESSION; NOT RE-TESTED AFTER LATEST DEPLOYMENT | Production diagnostics showed a token returned using reCAPTCHA Enterprise. This is evidence from that session, not a new current-token test. No debug token is used in production. |
| AI Analyst grounded in real findings | VERIFIED ON PRIOR PRODUCTION SESSION | Real answer referenced the observed HSTS/CSP findings and evidence from the selected live scan; source validates cited IDs. Not repeated after latest deployment. |
| Passive scanner/SSRF controls | VERIFIED IN CODE AND TESTS | Public-target validation, DNS pinning, redirects, TLS/SNI, streamed response cap, and deadline remain; the complete backend suite passed 78/78 locally. No scanner source changed in the latest update. |
| Production frontend API URL guard | VERIFIED LOCALLY | Production builds require `https://unishield-ai-backend-demo.vercel.app`; local loopback setting is rejected. A local production bundle contains the expected backend origin and omits the local API base. Vercel's remote Production variable remains not verifiable. |
| Real public scanner workflow | VERIFIED ONCE | Prior recovery run completed one production UI scan of `https://example.com/`: score 75/100, six observed header findings; Vercel target GET returned 200. API POST status was not independently captured. |
| Current public frontend/backend health | VERIFIED AFTER LATEST DEPLOYMENT | Frontend HTTPS returned 200, served JS returned 200, and backend `/health` returned 200. |
| Local Test Lab in production | PROTECTED IN SOURCE | Local controls are now conditioned on Vite development mode and local-test flag; generated production bundle omitted local test UI/routes. Not deployed. |
| Firebase Authentication | NOT IMPLEMENTED | No sign-in flow or server-side Firebase ID-token verification. |
| Persistent assessment reports | NOT IMPLEMENTED | Session-only state; Firestore not wired into application. |
| Public source repository | BLOCKED — NOT PUBLICLY BROWSEABLE | Authenticated Git operations succeeded, but an unauthenticated repository-page request returned HTTP 404, consistent with private visibility. The event requires public visibility; owner authorization is required before exposing the source. |
| Open-source license | VERIFIED | Root `LICENSE` contains Apache License 2.0. |
| Three-minute demo video | NOT IMPLEMENTED | Script and checklist are prepared; no public YouTube video URL is recorded. Rules require a public YouTube video of at most three minutes in English or with English subtitles. |
| Event portal/submission metadata | NOT VERIFIED | Team/event portal requirements were not supplied or checked. |

**Conclusion: NOT READY for final submission as a verified hybrid AI product.** Cloud and App Check have real prior-session evidence, but on-device inference, hybrid fallback, and exact Nano 4 identity remain unverified. Current repository visibility and the required public demo video are also unresolved. See `HYBRID_INFERENCE_EVIDENCE.md` and the latest addenda in the final reports.
