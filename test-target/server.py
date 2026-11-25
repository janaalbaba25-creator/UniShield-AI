"""Loopback-only, configurable HTTP/HTTPS target for UniShield scanner testing."""
from __future__ import annotations

from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import ssl
import threading
from urllib.parse import urlsplit

import trustme

ROOT = Path(__file__).resolve().parent
PROFILE_NAMES = {'secure', 'misconfigured', 'custom'}
HEADER_DEFAULTS = {
    'hsts': True,
    'csp': True,
    'xContentTypeOptions': True,
    'xFrameOptions': True,
    'referrerPolicy': True,
    'permissionsPolicy': True,
}
REDIRECT_STATUSES = {301, 302, 303, 307, 308}


def profile_config(profile: str) -> dict:
    if profile == 'secure':
        return {
            'profile': 'secure', 'headers': deepcopy(HEADER_DEFAULTS),
            'cookie': {'secure': True, 'httpOnly': True, 'sameSite': 'Lax'},
            'redirectHttp': True, 'redirectStatus': 308,
        }
    if profile == 'misconfigured':
        return {
            'profile': 'misconfigured',
            'headers': {name: False for name in HEADER_DEFAULTS},
            'cookie': {'secure': False, 'httpOnly': False, 'sameSite': ''},
            'redirectHttp': False, 'redirectStatus': 302,
        }
    if profile == 'custom':
        config = profile_config('secure')
        config['profile'] = 'custom'
        return config
    raise ValueError('Unknown test profile')


class ProfileState:
    def __init__(self, initial: str = 'secure'):
        self._lock = threading.RLock()
        self._config = profile_config(initial)

    def snapshot(self) -> dict:
        with self._lock:
            return deepcopy(self._config)

    def update(self, body: dict) -> dict:
        if not isinstance(body, dict):
            raise ValueError('Configuration must be a JSON object')
        unknown = set(body) - {'profile', 'headers', 'cookie', 'redirectHttp', 'redirectStatus'}
        if unknown:
            raise ValueError('Unsupported configuration field')
        with self._lock:
            config = self._config
            if 'profile' in body:
                profile = body['profile']
                if profile not in PROFILE_NAMES:
                    raise ValueError('Select Secure, Misconfigured, or Custom')
                if profile != 'custom' or config['profile'] != 'custom':
                    config = profile_config(profile)
                else:
                    config['profile'] = 'custom'
            if 'headers' in body:
                value = body['headers']
                if not isinstance(value, dict) or set(value) - set(HEADER_DEFAULTS) or any(type(flag) is not bool for flag in value.values()):
                    raise ValueError('Header toggles must be boolean values from the supported list')
                config['headers'].update(value)
                config['profile'] = 'custom'
            if 'cookie' in body:
                value = body['cookie']
                if not isinstance(value, dict) or set(value) - {'secure', 'httpOnly', 'sameSite'}:
                    raise ValueError('Unsupported cookie configuration')
                for name in ('secure', 'httpOnly'):
                    if name in value and type(value[name]) is not bool:
                        raise ValueError('Cookie flags must be boolean')
                if 'sameSite' in value and value['sameSite'] not in {'', 'Lax', 'Strict', 'None'}:
                    raise ValueError('SameSite must be omitted, Lax, Strict, or None')
                config['cookie'].update(value)
                config['profile'] = 'custom'
            if 'redirectHttp' in body:
                if type(body['redirectHttp']) is not bool:
                    raise ValueError('HTTP redirect toggle must be boolean')
                config['redirectHttp'] = body['redirectHttp']
                config['profile'] = 'custom'
            if 'redirectStatus' in body:
                status = body['redirectStatus']
                if type(status) is not int or status not in REDIRECT_STATUSES:
                    raise ValueError('Redirect status must be 301, 302, 303, 307, or 308')
                config['redirectStatus'] = status
                config['profile'] = 'custom'
            self._config = config
            return deepcopy(self._config)


class LoopbackHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _html_page(path: str, is_https: bool, connection) -> bytes | None:
    pages = {
        '/': ('Welcome to the test lab', '<p>This controlled site returns real HTTP responses for passive security assessments.</p><p>Use the separate control dashboard to change its active security profile.</p>'),
        '/about': ('About this lab', '<p>UniShield Security Test Lab is an isolated local target. It does not collect credentials or contact external services.</p>'),
        '/contact': ('Contact', '<p>This demonstration has no outbound contact form. All content is served by the local test application.</p>'),
        '/login-demo': ('Login demo', '<p>Static demonstration only. No credentials are requested, stored, or submitted.</p><p>Cookie behavior is available at <a href="/scenario/cookie">the cookie scenario</a>.</p>'),
        '/security-info': ('Security test information', '<p>Test HTTP headers at <a href="/scenario/headers">/scenario/headers</a>, cookie flags at <a href="/scenario/cookie">/scenario/cookie</a>, and TLS at <a href="/scenario/tls">/scenario/tls</a>.</p><p>Redirect scenarios include <a href="/scenario/redirect-loop">a safe redirect loop</a> and selectable status codes.</p>'),
        '/scenario/headers': ('Observed headers', '<p>This route returns the currently selected security-header profile.</p>'),
        '/scenario/cookie': ('Cookie flags', '<p>This route emits one non-sensitive demo cookie using the active profile’s attributes.</p>'),
        '/scenario/tls': ('TLS information', '<p>The TLS details below are read from the current HTTPS connection.</p>'),
    }
    page = pages.get(path)
    if page is None:
        return None
    tls_detail = '<p>TLS: not used for this HTTP response.</p>'
    if is_https:
        cipher = connection.cipher() if hasattr(connection, 'cipher') else None
        version = connection.version() if hasattr(connection, 'version') else None
        tls_detail = f'<p>TLS protocol: {version or "unknown"}; cipher: {cipher[0] if cipher else "unknown"}.</p>'
    links = ''.join(f'<a href="{href}">{label}</a>' for href, label in [('/', 'Home'), ('/about', 'About'), ('/contact', 'Contact'), ('/login-demo', 'Login Demo'), ('/security-info', 'Security Test Information')])
    title, content = page
    document = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} | UniShield Security Test Lab</title><link rel="stylesheet" href="/site.css"></head><body><header><a class="brand" href="/">UniShield <span>Security Test Lab</span></a><nav>{links}</nav></header><main><div class="eyebrow">LOCAL SECURITY TEST ENVIRONMENT</div><h1>{title}</h1>{content}{tls_detail}<div class="notice">Controlled local target · passive requests only · no real user data</div></main><footer>UniShield Security Test Lab · Local development use</footer></body></html>'''
    return document.encode('utf-8')


def _target_handler(state: ProfileState, token: str, http_port: int, https_port: int):
    class TargetHandler(BaseHTTPRequestHandler):
        server_version = 'UniShieldTestLab/1.0'

        def _headers(self):
            config = state.snapshot()
            headers = config['headers']
            values = [
                ('hsts', 'Strict-Transport-Security', 'max-age=31536000; includeSubDomains'),
                ('csp', 'Content-Security-Policy', "default-src 'self'; style-src 'self'; script-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"),
                ('xContentTypeOptions', 'X-Content-Type-Options', 'nosniff'),
                ('xFrameOptions', 'X-Frame-Options', 'DENY'),
                ('referrerPolicy', 'Referrer-Policy', 'strict-origin-when-cross-origin'),
                ('permissionsPolicy', 'Permissions-Policy', 'camera=(), microphone=(), geolocation=()'),
            ]
            for enabled, name, value in values:
                if headers.get(enabled) and (name != 'Strict-Transport-Security' or self.server.is_https):
                    self.send_header(name, value)

        def end_headers(self):
            self.send_header('X-UniShield-Test-Target', token)
            self._headers()
            self.send_header('Cache-Control', 'no-store')
            super().end_headers()

        def _redirect(self, status: int, location: str):
            self.send_response(status)
            self.send_header('Location', location)
            self.send_header('Content-Length', '0')
            self.end_headers()

        def do_GET(self):
            parsed = urlsplit(self.path)
            path = parsed.path
            scheme = 'https' if self.server.is_https else 'http'
            port = https_port if self.server.is_https else http_port
            config = state.snapshot()
            if path == '/scenario/redirect-loop':
                self._redirect(302, f'{scheme}://127.0.0.1:{port}/scenario/redirect-loop')
                return
            match = re.fullmatch(r'/scenario/redirect-status/(301|302|303|307|308)', path)
            if match:
                status = int(match.group(1))
                self._redirect(status, f'{scheme}://127.0.0.1:{port}/security-info')
                return
            if not self.server.is_https and config['redirectHttp'] and not path.startswith('/scenario/redirect-status/'):
                query = f'?{parsed.query}' if parsed.query else ''
                self._redirect(config['redirectStatus'], f'https://127.0.0.1:{https_port}{path}{query}')
                return
            if path == '/site.css':
                data = (ROOT / 'site.css').read_bytes()
                content_type = 'text/css; charset=utf-8'
            else:
                data = _html_page(path, self.server.is_https, self.connection)
                if data is None:
                    self.send_error(404, 'Local test route not found')
                    return
                content_type = 'text/html; charset=utf-8'
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(data)))
            if path in {'/scenario/cookie', '/login-demo'}:
                cookie = ['unishield_demo=local-only', 'Path=/']
                attrs = config['cookie']
                if attrs['secure']:
                    cookie.append('Secure')
                if attrs['httpOnly']:
                    cookie.append('HttpOnly')
                if attrs['sameSite']:
                    cookie.append(f"SameSite={attrs['sameSite']}")
                self.send_header('Set-Cookie', '; '.join(cookie))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_args):
            return

    return TargetHandler


def _control_handler(state: ProfileState, control_port: int, http_port: int, https_port: int):
    class ControlHandler(BaseHTTPRequestHandler):
        server_version = 'UniShieldTestLabControl/1.0'

        def _send(self, status: int, body: bytes, content_type: str):
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options', 'DENY')
            self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'")
            self.send_header('Referrer-Policy', 'no-referrer')
            super().end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == '/health':
                health = {'status': 'ok', 'service': 'unishield-test-target', 'httpUrl': f'http://127.0.0.1:{http_port}', 'httpsUrl': f'https://127.0.0.1:{https_port}'}
                self._send(200, json.dumps(health).encode(), 'application/json')
            elif self.path == '/api/config':
                config = state.snapshot()
                config['httpUrl'] = f'http://127.0.0.1:{http_port}'
                config['httpsUrl'] = f'https://127.0.0.1:{https_port}'
                self._send(200, json.dumps(config).encode(), 'application/json')
            elif self.path in {'/', '/index.html'}:
                self._send(200, (ROOT / 'control.html').read_bytes(), 'text/html; charset=utf-8')
            elif self.path == '/control.css':
                self._send(200, (ROOT / 'control.css').read_bytes(), 'text/css; charset=utf-8')
            elif self.path == '/control.js':
                self._send(200, (ROOT / 'control.js').read_bytes(), 'text/javascript; charset=utf-8')
            else:
                self._send(404, b'Not found', 'text/plain; charset=utf-8')

        def do_POST(self):
            expected_origin = f'http://127.0.0.1:{control_port}'
            if self.path != '/api/profile' or self.headers.get('Origin') != expected_origin or self.headers.get('Host') != f'127.0.0.1:{control_port}':
                self._send(403, b'{"error":"Local dashboard origin required"}', 'application/json')
                return
            if self.headers.get_content_type() != 'application/json':
                self._send(415, b'{"error":"application/json required"}', 'application/json')
                return
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 1 <= length <= 8192:
                    raise ValueError('Configuration request size is invalid')
                body = json.loads(self.rfile.read(length))
                config = state.update(body)
            except (ValueError, json.JSONDecodeError) as exc:
                self._send(400, json.dumps({'error': str(exc)}).encode(), 'application/json')
                return
            self._send(200, json.dumps(config).encode(), 'application/json')

        def log_message(self, *_args):
            return

    return ControlHandler


def create_servers(http_port: int, https_port: int, control_port: int, token: str, cert_dir: str, state: ProfileState | None = None):
    ports = (http_port, https_port, control_port)
    if len(set(ports)) != 3 or not all(49152 <= port <= 65535 for port in ports):
        raise ValueError('Test website ports must be three distinct dynamically allocated loopback ports')
    if not token:
        raise ValueError('A runtime test-target identity token is required')
    state = state or ProfileState()
    os.makedirs(cert_dir, exist_ok=True)
    ca = trustme.CA()
    certificate = ca.issue_cert('127.0.0.1')
    ca_path = os.path.join(cert_dir, 'ca.pem')
    cert_path = os.path.join(cert_dir, 'cert.pem')
    key_path = os.path.join(cert_dir, 'key.pem')
    ca.cert_pem.write_to_path(ca_path)
    certificate.cert_chain_pems[0].write_to_path(cert_path)
    certificate.private_key_pem.write_to_path(key_path)

    handler = _target_handler(state, token, http_port, https_port)
    http_server = LoopbackHTTPServer(('127.0.0.1', http_port), handler)
    https_server = LoopbackHTTPServer(('127.0.0.1', https_port), handler)
    control_server = LoopbackHTTPServer(('127.0.0.1', control_port), _control_handler(state, control_port, http_port, https_port))
    http_server.is_https = False
    https_server.is_https = True
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert_path, key_path)
    https_server.socket = context.wrap_socket(https_server.socket, server_side=True)
    control_server.is_https = False
    servers = (http_server, https_server, control_server)
    return servers, ca_path


def serve():
    http_port = int(os.environ['UNISHIELD_TARGET_HTTP_PORT'])
    https_port = int(os.environ['UNISHIELD_TARGET_HTTPS_PORT'])
    control_port = int(os.environ['UNISHIELD_TARGET_CONTROL_PORT'])
    token = os.environ['UNISHIELD_TARGET_FIXTURE_TOKEN']
    cert_dir = os.environ['UNISHIELD_TARGET_CERT_DIR']
    servers, ca_path = create_servers(http_port, https_port, control_port, token, cert_dir)
    threads = [threading.Thread(target=server.serve_forever, daemon=True) for server in servers]
    for thread in threads:
        thread.start()
    print(f'Test Lab control dashboard: http://127.0.0.1:{control_port}', flush=True)
    print(f'Test Lab target HTTP: http://127.0.0.1:{http_port}', flush=True)
    print(f'Test Lab target HTTPS: https://127.0.0.1:{https_port}', flush=True)
    print(f'Local test CA created at {ca_path}', flush=True)
    try:
        for thread in threads:
            thread.join()
    except KeyboardInterrupt:
        pass
    finally:
        for server in servers:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    serve()
