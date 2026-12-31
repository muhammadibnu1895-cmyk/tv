"""Isolated DNS and redirect policy primitives; not wired into the production scanner."""
import ipaddress
import re
import socket
from urllib.parse import urlparse

SENSITIVE = re.compile(r"(?:^|&)(?:token|auth|password|signature|session|key|credential|access_token|api_key|authinfo|usersessionid|userid)=", re.I)
LOCAL = (".localhost", ".local", ".internal", ".lan")

def safe_https_url(url):
    if not isinstance(url, str) or not url.strip():
        return False
    try:
        p = urlparse(url)
        host = p.hostname
        if p.scheme.lower() != "https" or not host or p.username or p.password or p.fragment or SENSITIVE.search(p.query):
            return False
        host = host.rstrip(".").lower()
        return host != "localhost" and not any(host.endswith(s) for s in LOCAL)
    except ValueError:
        return False

def public_addresses(host, resolver=None):
    """Fail closed: every returned A/AAAA address must be globally routable."""
    try:
        literal = ipaddress.ip_address(host)
        return [literal] if literal.is_global else []
    except ValueError:
        pass
    try:
        resolver = resolver or socket.getaddrinfo
        rows = resolver(host, None, socket.AF_UNSPEC, socket.SOCK_STREAM)
        addresses = {ipaddress.ip_address(row[4][0].split("%", 1)[0]) for row in rows}
    except (OSError, ValueError, IndexError, TypeError):
        return []
    if not addresses or not all(address.is_global for address in addresses):
        return []
    return sorted(addresses, key=lambda x: (x.version, int(x)))

def validate_redirect_chain(urls, resolver=None, max_hops=5):
    """Validate every observed URL in a redirect chain; caller must disable auto-follow."""
    if not isinstance(urls, (list, tuple)) or not urls or len(urls) > max_hops + 1:
        return False, "redirect_limit_or_empty"
    for url in urls:
        if not safe_https_url(url):
            return False, "unsafe_redirect_url"
        host = urlparse(url).hostname
        if not public_addresses(host, resolver):
            return False, "non_public_or_unresolved_host"
    return True, "safe_chain"
