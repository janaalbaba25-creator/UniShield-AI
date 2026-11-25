import ipaddress
import socket
from urllib.parse import urlsplit

class UnsafeTarget(ValueError):
    pass

def resolve_public_target(url: str, resolver=socket.getaddrinfo) -> tuple[str, tuple[str, ...]]:
    """Validate DNS answers and return the normalized URL plus pinned addresses."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as exc:
        raise UnsafeTarget('Invalid URL or port') from exc
    if parts.scheme.lower() not in {'http', 'https'}:
        raise UnsafeTarget('Only HTTP and HTTPS URLs are allowed')
    if not parts.hostname or parts.username or parts.password:
        raise UnsafeTarget('A hostname is required; URL credentials are not allowed')
    effective_port = port or (443 if parts.scheme.lower() == 'https' else 80)
    if effective_port not in {80, 443}:
        raise UnsafeTarget('Only ports 80 and 443 are allowed')
    host = parts.hostname.rstrip('.').encode('idna').decode('ascii').lower()
    if host == 'metadata.google.internal' or host.endswith('.internal') or host == 'localhost':
        raise UnsafeTarget('Private and metadata hosts are not allowed')
    try:
        records = resolver(host, effective_port, type=socket.SOCK_STREAM)
    except (OSError, socket.gaierror) as exc:
        raise UnsafeTarget('Hostname could not be resolved safely') from exc
    if not records:
        raise UnsafeTarget('Hostname has no usable address')
    addresses=[]
    for record in records:
        address = ipaddress.ip_address(record[4][0].split('%')[0])
        if not address.is_global or address.is_multicast:
            raise UnsafeTarget('Private, reserved, or non-public IP addresses are not allowed')
        addresses.append(str(address))
    netloc = host if (parts.port is None) else f'{host}:{effective_port}'
    normalized=parts._replace(netloc=netloc, fragment='').geturl()
    return normalized,tuple(dict.fromkeys(addresses))

def validate_target(url: str, resolver=socket.getaddrinfo) -> str:
    """Validate a public HTTP(S) target; networking code should pin the returned DNS result."""
    return resolve_public_target(url,resolver)[0]

def validate_local_test_target(url: str, allowed_ports: set[int]) -> str:
    """Test-only guard: permit only explicit loopback fixture endpoints."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as exc:
        raise UnsafeTarget('Invalid local test URL') from exc
    if parts.scheme.lower() not in {'http', 'https'} or parts.hostname != '127.0.0.1':
        raise UnsafeTarget('Local test mode only permits the dedicated 127.0.0.1 fixture')
    if parts.username or parts.password or port not in allowed_ports:
        raise UnsafeTarget('Local test mode only permits fixture ports')
    return parts._replace(fragment='').geturl()
