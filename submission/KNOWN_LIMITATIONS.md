# Known Limitations

**Updated:** 2026-11-30 00:48 Asia/Hebron
**Deployed source commit:** `50bda3d637a5d1903b2a5efb18c1edc3052fac6b`

- **On-device inference:** Chrome 158 exposed Prompt API and a downloadable model, but actual initialization timed out at 120 seconds while progress showed 53%. No local answer was produced.
- **Model identity:** Web runtime did not provide verifiable model-version information; Gemini Nano 4 is not proven. Android/iOS clients are not implemented/verified in this Web app.
- **Hybrid fallback:** the application advertises `PREFER_ON_DEVICE` with possible cloud fallback, but the real local path did not initialize. Cloud AI independently works; end-to-end hybrid local-to-cloud fallback remains unverified.
- **Billing ledger:** no billing action occurred, but current Firebase plan and actual usage/charges were not independently inspected. Project Spark is owner-provided context, not a fresh Console audit.
- **Vercel plan:** deployment succeeded using the existing account; no payment/card prompt or plan change occurred. Exact billing/plan console state not independently checked.
- **Git state:** deployed frontend came from local HEAD `50bda3d637a5d1903b2a5efb18c1edc3052fac6b`; final evidence reports are local changes pending commit/push at report creation time. `main` and backup tag remained at `6c48373384ddf7d95ffd362aabb66b5390b2f16f`.
- **Scanner scope:** one live passive scan to `https://example.com` completed. This is not a comprehensive production security assessment.
