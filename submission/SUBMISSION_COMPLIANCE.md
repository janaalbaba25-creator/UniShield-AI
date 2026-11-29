# Hackathon Submission Compliance Matrix

Evidence status as of 2026-11-28. `VERIFIED` means direct evidence exists for the stated scope only; one scan does not imply broad availability.

| Requirement | Status | Evidence / gap |
|---|---|---|
| Web application | VERIFIED | React/Vite frontend; no native Android/iOS app is claimed. |
| Firebase AI Logic Web SDK | PARTIALLY IMPLEMENTED | `firebase/ai`, SDK 12.19.0, `GoogleAIBackend`, and the Gemini Developer API are configured in source; no real response verified. |
| Hybrid modes/source reporting | PARTIALLY IMPLEMENTED | `PREFER_ON_DEVICE`, `ONLY_ON_DEVICE`, `ONLY_IN_CLOUD`, and Firebase `inferenceSource` are implemented and unit-tested. These mocks are not live inference evidence. |
| Real on-device inference | NOT VERIFIED | No response/source captured from Chrome Prompt API. Requires supported desktop Chrome 139+, enabled API, model download/readiness, and live runtime test. |
| Gemini Nano 4 identity | NOT VERIFIED / NOT CLAIMED | Web runtime does not expose verifiable model/version identity to this application. |
| Real cloud inference | BLOCKED / NOT VERIFIED | No real request made; App Check production readiness is unverified and local Enterprise site key is absent. Historical debug token exchange returned `API_KEY_INVALID`. |
| Firebase App Check production provider | NOT VERIFIED | Source supports reCAPTCHA Enterprise; no valid production token/protected AI response captured. Do not deploy a debug token. |
| AI Analyst grounded in real findings | PARTIALLY IMPLEMENTED | Current findings are passed in prompt and returned IDs are validated; unit tests use mocks; no model response was verified. |
| Passive scanner/SSRF controls | VERIFIED IN CODE AND TESTS | Public-target validation, DNS pinning, redirects, TLS/SNI, streamed response cap, and deadline remain; the complete backend suite passed 76/76 locally. This does not prove live production availability. |
| Production frontend API URL guard | VERIFIED LOCALLY | Production builds require `https://unishield-ai-backend-demo.vercel.app`; local loopback setting is rejected. A local production bundle contains the expected backend origin and omits the local API base. Vercel's remote Production variable remains not verifiable. |
| Real public scanner workflow | VERIFIED ONCE | Prior recovery run completed one production UI scan of `https://example.com/`: score 75/100, six observed header findings; Vercel target GET returned 200. API POST status was not independently captured. |
| Current public frontend/backend health | NOT VERIFIED THIS TURN | Current external GET could not resolve/connect in the execution environment. Previous scan remains evidence for an earlier production check. |
| Local Test Lab in production | PROTECTED IN SOURCE | Local controls are now conditioned on Vite development mode and local-test flag; generated production bundle omitted local test UI/routes. Not deployed. |
| Firebase Authentication | NOT IMPLEMENTED | No sign-in flow or server-side Firebase ID-token verification. |
| Persistent assessment reports | NOT IMPLEMENTED | Session-only state; Firestore not wired into application. |
| Public source repository | NOT VERIFIED | Repository visibility and source link were not checked. |
| Open-source license | VERIFIED | Root `LICENSE` contains Apache License 2.0. |
| Three-minute demo video | NOT IMPLEMENTED | Script and checklist are prepared; no video URL exists in this project evidence. |
| Event portal/submission metadata | NOT VERIFIED | Team/event portal requirements were not supplied or checked. |

**Conclusion: NOT READY for final submission as a verified hybrid AI product.** Do not claim real on-device/cloud inference, production App Check, Nano 4, or full compliance until the corresponding live evidence exists.
