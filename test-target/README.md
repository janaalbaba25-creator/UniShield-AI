# UniShield Security Test Lab

This is a separate, local-only website used to exercise UniShield AI's passive scanner against actual HTTP and HTTPS responses. It binds all three services to `127.0.0.1` on dynamically allocated ports selected by the root startup script. It does not contact external services, collect credentials, or perform active testing.

## Start and stop

From the project root in PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\start-dev.ps1
```

The script prints the control dashboard and target HTTP/HTTPS URLs. Open the **Test Lab dashboard** URL it prints. Stop the owned local services with:

```powershell
.\stop-dev.ps1
```

Do not start `server.py` manually while the root development stack is running. The target application uses the backend virtual environment so it can create a temporary local development CA.

## Profiles

- **Secure**: all supported security headers, Secure/HttpOnly/SameSite=Lax cookie attributes, and a configurable HTTP-to-HTTPS redirect (308 by default).
- **Misconfigured**: the supported headers and cookie attributes are omitted and HTTP remains HTTP. These weaknesses exist only in this local test application.
- **Custom**: toggle HSTS, CSP, X-Content-Type-Options, X-Frame-Options, Referrer-Policy, Permissions-Policy, cookie attributes, HTTP redirect, and redirect status (301, 302, 303, 307, or 308).

The chosen profile lives in process memory and resets to Secure at startup. Every target page is real server-rendered HTML. Available paths include `/`, `/about`, `/contact`, `/login-demo`, `/security-info`, `/scenario/headers`, `/scenario/cookie`, `/scenario/tls`, `/scenario/redirect-loop`, and `/scenario/redirect-status/{301|302|303|307|308}`. The login demo is static and never submits credentials.

## Submit to UniShield AI

Keep the exact loopback URL printed by `start-dev.ps1`. In UniShield AI's **New assessment** page, use the separate **UniShield Security Test Lab** field and submit either its HTTP or HTTPS target URL. You can also copy the URL from this dashboard. Public scanning restrictions stay unchanged: `/api/scan` continues to reject loopback and private destinations.

The dedicated development endpoint accepts only `127.0.0.1` and the exact HTTP/HTTPS port pair configured by the root startup script. It verifies a runtime-only response marker on every redirect hop. For HTTPS, the scanner trusts only the temporary CA generated in `.dev-logs` for this target; normal public scans still use the system trust store. No CA is installed into Windows. A browser may therefore show a certificate warning on the target HTTPS URL even though UniShield's dedicated local test path verifies the certificate chain and hostname against that test CA.

## What is tested

- Test-target unit/integration tests start HTTP/HTTPS/control servers on ephemeral loopback ports and assert the actual responses.
- Backend scanner integration tests send the real scanner through the dedicated API to those response servers; no findings are mocked.
- Existing built-in fixture tests remain separate and unchanged, including their intentionally untrusted TLS certificate scenario.
- Automated tests do not scan public websites. The local test-target API is disabled when the backend environment is marked production.

Run backend tests from `backend` after dependencies are installed:

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```

## Limitations

- Profiles are not persisted between runs.
- The development CA is trusted only by UniShield's exact local test-target scanner path, not by the operating system or browser.
- Only the passive response properties implemented in the scanner are assessed; this is not a vulnerability exploit or a full site audit.
- Dashboard and target ports change between runs; use the URLs printed at startup.
