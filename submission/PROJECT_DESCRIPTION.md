# UniShield AI — Project Description

UniShield AI is a web-based passive security assessment application that explains common website security signals in accessible language. A user submits a public HTTP(S) URL with an explicit authorization acknowledgement. The FastAPI scanner checks reachable responses for TLS/HTTPS posture, redirects, security headers, and cookie attributes. Findings are deterministic scanner output with observed evidence and defensive remediation; the optional AI Analyst explains only findings from the selected assessment.

The project combines a React, TypeScript, and Vite web client with a FastAPI backend. A separate local Security Test Lab serves real HTTP and HTTPS responses for reproducible scanner scenarios. Public scanning is guarded by URL validation, public DNS/IP validation and pinning, redirect revalidation, certificate verification, timeouts, response-size limits, and abuse controls.

The AI Analyst source uses Firebase AI Logic Web with Chrome Prompt API for eligible desktop Chrome installations and Gemini Developer API through Firebase for cloud inference. It uses Firebase-reported inference-source metadata and validates cited finding IDs. Source code and unit tests exist, but real local/cloud model responses and production App Check are not yet verified; UniShield AI does not claim a completed hybrid AI release or Gemini Nano 4 identity.

## Demonstrated scope and limitations

- This is a passive assessment tool, not a penetration-testing or exploit platform.
- Scanner observations are not proof of exploitability or overall safety.
- One real production UI scan of `https://example.com/` is recorded in `RECOVERY_REPORT.md` (score 75/100; six observed missing-header findings). This is a single test, not a reliability claim.
- Reports are session-only; Firebase Authentication and Firestore persistence are not implemented.
- Local test endpoints are for developer use and are separate from public scanning.
- The web Prompt API does not provide evidence that the local model is Gemini Nano 4.
- App Check, real hybrid inference, current public endpoint reachability, and complete backend suite execution remain unverified in the current release check.
