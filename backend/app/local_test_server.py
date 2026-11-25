"""Developer-only scanner fixture. Always binds to IPv4 loopback."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import ssl
import threading
import tempfile
import trustme

HTTP_PORT=int(os.getenv('UNISHIELD_TEST_HTTP_PORT','18765'))
HTTPS_PORT=int(os.getenv('UNISHIELD_TEST_HTTPS_PORT','18766'))
FIXTURE_TOKEN=os.getenv('UNISHIELD_TEST_FIXTURE_TOKEN','')

class FixtureHandler(BaseHTTPRequestHandler):
    def end_headers(self):
        if FIXTURE_TOKEN: self.send_header('X-UniShield-Test-Fixture',FIXTURE_TOKEN)
        super().end_headers()

    def do_GET(self):
        if self.path=='/scenario/redirect-to-https':
            self.send_response(302); self.send_header('Location',f'https://127.0.0.1:{HTTPS_PORT}/scenario/headers'); self.end_headers(); return
        if self.path=='/scenario/redirect-loop':
            self.send_response(302); self.send_header('Location',f'http://127.0.0.1:{HTTP_PORT}/scenario/redirect-loop'); self.end_headers(); return
        body=b'UniShield local scanner fixture response\n'
        if self.path=='/scenario/oversized': body=b'x'*1_000_001
        self.send_response(200)
        if self.path=='/scenario/headers':
            self.send_header('Strict-Transport-Security','max-age=31536000')
            self.send_header('Content-Security-Policy',"default-src 'self'")
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('X-Frame-Options','DENY')
            self.send_header('Referrer-Policy','strict-origin-when-cross-origin')
            self.send_header('Permissions-Policy','camera=(), microphone=()')
        if self.path=='/scenario/cookies-missing': self.send_header('Set-Cookie','sid=test123; Path=/')
        if self.path=='/scenario/cookies-secure': self.send_header('Set-Cookie','sid=test123; Path=/; Secure; HttpOnly; SameSite=Lax')
        self.send_header('Content-Type','text/plain; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def log_message(self,*args): pass

def serve():
    if HTTP_PORT==HTTPS_PORT: raise ValueError('HTTP and HTTPS fixture ports must differ')
    ca=trustme.CA(); certificate=ca.issue_cert('127.0.0.1')
    cert_dir=os.getenv('UNISHIELD_TEST_CERT_DIR') or tempfile.mkdtemp(prefix='unishield-local-test-')
    os.makedirs(cert_dir,exist_ok=True)
    cert_path=os.path.join(cert_dir,'cert.pem')
    key_path=os.path.join(cert_dir,'key.pem')
    certificate.cert_chain_pems[0].write_to_path(cert_path)
    certificate.private_key_pem.write_to_path(key_path)
    http=ThreadingHTTPServer(('127.0.0.1',HTTP_PORT),FixtureHandler)
    https=ThreadingHTTPServer(('127.0.0.1',HTTPS_PORT),FixtureHandler)
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); context.load_cert_chain(cert_path,key_path)
    https.socket=context.wrap_socket(https.socket,server_side=True)
    print(f'Local test fixture listening only on 127.0.0.1:{HTTP_PORT} (HTTP) and 127.0.0.1:{HTTPS_PORT} (HTTPS)',flush=True)
    threads=[threading.Thread(target=server.serve_forever,daemon=True) for server in (http,https)]
    for thread in threads: thread.start()
    try:
        for thread in threads: thread.join()
    except KeyboardInterrupt: pass
    finally:
        http.shutdown(); https.shutdown(); http.server_close(); https.server_close()
        for path in (cert_path,key_path):
            try: os.remove(path)
            except FileNotFoundError: pass
        try: os.rmdir(cert_dir)
        except OSError: pass

if __name__=='__main__': serve()
