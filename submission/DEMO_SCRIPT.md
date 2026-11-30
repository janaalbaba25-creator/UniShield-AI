# Three-Minute Demo Script (Prepared; not recorded)

**Recording duration target: 2:50.** Use only a target you own or have explicit permission to assess. Keep the scanner's consent and protections visible. Do not stage fabricated results or pretend an inference path passed.

| Time | On-screen action and narration |
|---|---|
| 0:00–0:20 | Open the public UniShield AI frontend. “UniShield AI is a passive web security assessment tool. It checks observable HTTP/TLS settings and reports evidence; it does not exploit a target.” |
| 0:20–0:45 | Show New Assessment and authorization acknowledgement. Enter a permitted demonstration URL. “Public scanning is routed through backend validation, DNS pinning, redirect checks, TLS verification, and bounded reads.” |
| 0:45–1:20 | Submit the scan and wait for the actual API response. Open results and show observed evidence for one or two real findings. If no result completes, stop the recording and report the failure rather than using a prepared/mock response. |
| 1:20–1:45 | Explain a finding and remediation. “The scanner finding and its evidence remain deterministic; explanations do not change scanner output.” |
| 1:45–2:20 | Open AI Analyst diagnostics. Show browser compatibility, model availability, App Check status, and cloud readiness. If all prerequisites are ready, run the real `PREFER_ON_DEVICE` test and show the requested mode, actual Firebase source, and fallback evidence. A unit test or cloud-only response is not proof that on-device inference or hybrid fallback succeeded. If unavailable, narrate the exact displayed blocker and do not claim hybrid inference. |
| 2:20–2:40 | Show the local Security Test Lab only if local services are running; explain its fixed scenarios return real local responses and are isolated from public scanning. |
| 2:40–2:50 | Close with session-only storage and known limits: no account/persistent reports; Nano 4 identity is not verifiable on this Web path. |

**Recording status:** This script is prepared; no YouTube video or demo recording is included in this repository. The official event rules require a public YouTube video no longer than three minutes, in English or with English subtitles. Record and publish only actual behavior, and do not include private environment values or claim an unverified inference path.
