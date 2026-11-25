# TODO

## Implemented in this scaffold

- [x] Responsive dashboard and assessment UI.
- [x] Passive HTTP/TLS/header/cookie scanner and SSRF protections.
- [x] Firebase AI Logic hybrid single-turn analysis integration.
- [x] Firebase/App Check setup placeholders and diagnostics.
- [x] Firestore rules and local documentation.
- [x] Backend security unit tests.
- [x] Dedicated loopback HTTP/TLS test fixture and opt-in test-only scan endpoint.
- [x] Automated live-response scenarios for TLS, headers, cookie flags, redirects, and regular-path SSRF blocking.
- [x] Present/missing HTTP security-header scenarios and HTTPS HSTS checks with live response evidence.
- [x] DNS-pinned async transport, no inherited proxy bypass, and regression coverage for DNS rebinding.
- [x] Test fixture identity marker, approved port pairs, and production-mode disable guard.
- [x] Windows one-command startup/shutdown scripts with port checks and fixture certificate cleanup.

## Remaining work

- [ ] Complete full user authentication and protected routes.
- [ ] Persist user-owned assessments/findings/settings in Firestore.
- [ ] Generate a structured downloadable PDF report rather than browser print.
- [ ] Verify Firebase/App Check and hybrid model behavior in a configured Firebase project and supported Chrome.
- [ ] Add deployment configuration after selecting a hosting target.
- [ ] Add a browser click-through test for the local-test controls when Windows browser automation is available.
