# Security policy

## Responsible use

UniShield AI is a defensive, passive assessment tool. Only assess websites you own or have explicit permission to assess. It does not perform exploit attempts, injection tests, brute force, credential attacks, port scans, or destructive actions.

## Scanner protections

- Accepts HTTP(S) only, rejects userinfo, and restricts ports to 80/443.
- Resolves hostnames and rejects non-global, reserved, loopback, private, link-local, multicast, and metadata destinations.
- Validates each redirect destination and disables automatic redirect following.
- Uses bounded redirects, timeouts, response size, and in-memory per-IP request throttling.
- Does not accept caller-supplied request headers.

The assessment checks public response settings and do not prove the absence of vulnerabilities. A result is limited to the requested route and the backend's network vantage point.

## Reporting

Please report vulnerabilities privately to the repository maintainer. Do not include secrets or personal data in issue reports.
