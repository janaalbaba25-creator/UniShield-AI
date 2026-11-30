# UniShield AI — Project Description

UniShield AI is a web application for authorized, passive website security assessments. It helps site owners understand observable HTTP and TLS security signals without performing exploitation. The user submits a public HTTP(S) URL and confirms authorization. The FastAPI scanner inspects HTTPS/TLS, redirects, security headers, and cookie attributes, then returns deterministic findings with response-derived evidence and defensive remediation. Its backend validates public DNS/IP addresses, pins validated destinations, revalidates redirects, verifies TLS certificates and SNI, and bounds scan time and response size. A separate developer Security Test Lab supplies real local HTTP/HTTPS fixture responses for repeatable scenarios; arbitrary loopback targets are not enabled in public scanning.

The React, TypeScript, and Vite frontend includes an AI Analyst built with Firebase AI Logic Web. The Analyst receives the selected scan’s actual findings, validates referenced finding IDs, and reports the inference source returned by Firebase. Firebase AI Logic uses the Gemini Developer API for cloud inference and Chrome’s Prompt API for eligible desktop Chrome on-device inference. In a production browser session, a real App Check token was returned by the reCAPTCHA Enterprise provider, a real `ONLY_IN_CLOUD` response was received with source `CLOUD_ONLY`, and the Analyst explained observed findings from a completed example.com assessment. These are recorded prior-run results; token issuance and inference were not repeated after the latest UI-only Production deployment.

Hybrid preference and explicit fallback are implemented in the source, but **end-to-end on-device inference and real hybrid fallback have not been verified**. A real `ONLY_ON_DEVICE` attempt reported the model as downloadable, then timed out during initialization at 53% progress after 120 seconds without returning a local response. The Web runtime evidence available to this app does not verify the local model’s exact version, so UniShield AI does not claim Gemini Nano 4 compliance.

## Work completed during the submission period

- Built a React/Vite/TypeScript client and FastAPI passive scanner for observable TLS, redirect, security-header, and cookie settings.
- Added server-side authorization acknowledgement and SSRF protections, including public-address validation, DNS pinning, redirect revalidation, TLS verification, streaming response-size limits, scan deadlines, and abuse controls.
- Built a separate local Security Test Lab with HTTP and HTTPS scenarios whose findings are derived from actual fixture responses; public scan routes continue to reject private and loopback addresses.
- Integrated Firebase AI Logic Web with cloud-only, on-device-only, and preferred-on-device modes; added source-aware diagnostics and grounding checks against real scanner finding IDs.
- Published the web application and backend on the existing Vercel domains, and added deployment, test, limitation, and security documentation. The deployed application source commit is `31bf5bf26900152e2bf9c9e378cfe45f733aabcb`; the current branch tip is `03256d6b4afca9d28a667549b913d7e805f1c26c` after a documentation-only evidence update. The frontend Production deployment is Ready and contains the preferred-mode diagnostic. Deployment and test evidence is in `PRODUCTION_DEPLOYMENT_REPORT.md` and `FINAL_TEST_EVIDENCE.md`.

## Value proposition and limitations

UniShield turns security response details into evidence-backed, actionable explanations for small organizations and student developers. Scanner results remain deterministic and separate from generative explanations. A missing finding is not proof of safety, and a scanner observation is not proof of exploitability.

- Web application only; no Android or iOS implementation is claimed.
- Firebase Authentication and Firestore-backed persistence are not implemented; assessments are held in the current browser session.
- The real local-model and hybrid-fallback paths remain unverified. Do not claim Gemini Nano 4.
- One live public assessment and one real Firebase cloud response are recorded; these are individual tests, not a broad availability or reliability guarantee.
- This repository contains the project’s Apache-2.0 license. Current GitHub public visibility and Devpost submission metadata were not verified in the latest check.
