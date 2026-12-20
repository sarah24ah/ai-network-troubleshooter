"""Destination and workload limits used only by the public dashboard."""

from collections import deque
from ipaddress import ip_address, ip_network
import re
from threading import Lock
import time

from diagnostics.target import parse_target


class BlockedTarget(ValueError):
    """No connection may be made to this destination."""


_DOMAIN = re.compile(
    r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?"
)
# Exclude special addresses that can look globally routable on some Python versions.
_EXCLUDED = tuple(ip_network(n) for n in (
    "168.63.129.16/32", "192.0.0.0/24", "192.88.99.0/24",
    "2001::/23", "2002::/16", "3fff::/20",
))
_UNICAST_V6 = ip_network("2000::/3")
_ROOT_ONLY = re.compile(r"(?:https://)?([a-z0-9.-]+)(?::443)?/?", re.ASCII)
_LOCAL_SUFFIXES = frozenset({
    "arpa", "corp", "example", "home", "internal", "intranet", "invalid", "lan",
    "local", "localdomain", "localhost", "onion", "private", "test",
})

# This is a project site. A request to the account root can return an unrelated
# page or 404. The hostname still has to be enabled in APPROVED_HOSTS.
PROJECT_HOST = "sarah24ah.github.io"
PROJECT_URL = "https://" + PROJECT_HOST + "/ai-network-troubleshooter/"


def endpoint(host: str) -> str:
    """Resolve a pre-approved name to a fixed, operator-controlled URL."""
    return PROJECT_URL if host == PROJECT_HOST else "https://" + host + "/"


def hostname(value: str) -> str:
    name = value.strip().lower()
    if (not _DOMAIN.fullmatch(name) or name.endswith((".local", ".localhost", ".internal"))):
        raise ValueError("Configure exact DNS hostnames without schemes, paths, ports or wildcards.")
    return name


def approved_target(raw: str, hosts: tuple[str, ...]) -> str:
    """Accept only an approved HTTPS origin. Always rebuild the request URL."""
    if not isinstance(raw, str) or not 1 <= len(raw) <= 300:
        raise ValueError("Enter one approved hostname.")
    raw = raw.strip()
    try:
        target = parse_target(raw)
    except ValueError:
        raise ValueError("Enter a hostname without credentials, a path or a query.") from None
    if target.host not in hosts:
        raise BlockedTarget("Choose a hostname from the approved targets list.")
    expected = target.host
    if raw.lower() not in {prefix + expected + suffix for prefix in ("", "https://")
                            for suffix in ("", "/", ":443", ":443/")}:
        raise ValueError("Cloud tests use fixed HTTPS pages on port 443. Enter just the hostname.")
    return endpoint(expected)


def cloud_target(raw: str, hosts: tuple[str, ...], public_enabled: bool) -> tuple[str, bool]:
    """Choose the level of access server-side. Only operators can select full targets."""
    if not public_enabled:
        return approved_target(raw, hosts), False
    if not isinstance(raw, str) or not 1 <= len(raw) <= 300 or not raw.isascii():
        raise ValueError("Enter one public DNS name. Use ASCII or Punycode.")
    match = _ROOT_ONLY.fullmatch(raw.strip(" ").lower())
    if not match:
        raise ValueError("Enter a hostname only, without a path, login, query or custom port.")
    name = match[1]
    if name in hosts:
        return approved_target(name, hosts), False
    tld = name.rsplit(".", 1)[-1]
    if (not _DOMAIN.fullmatch(name) or tld in _LOCAL_SUFFIXES
            or not re.fullmatch(r"[a-z]{2,63}|xn--[a-z0-9-]+", tld)):
        raise ValueError("Use a public domain name without an IP address or local suffix.")
    # A public name can never supply an arbitrary URL or inherit an approved path.
    return "https://" + name + "/", True


def client_key(peer: str, forwarded: str, on_render: bool) -> str:
    """Use the nearest public hop from Render. Ignore client-supplied prefixes."""
    if on_render:
        for entry in reversed(forwarded.split(",")):
            try:
                addr = ip_address(entry.strip())
            except ValueError:
                break
            if addr.is_global and not addr.is_multicast and "%" not in entry:
                return str(addr)
    return peer or "shared"


def require_public(addresses: list[dict]) -> None:
    """Reject the entire result if even one address is ineligible."""
    if not addresses:
        raise BlockedTarget("No public address was available.")
    for record in addresses:
        try:
            raw = record["ip"]
            address = ip_address(raw)
            allowed = (
                isinstance(raw, str) and "%" not in raw
                and address.is_global and not address.is_multicast
                and not address.is_loopback and not address.is_link_local
                and not address.is_reserved and not address.is_unspecified
                and (address.version == 4 or address in _UNICAST_V6)
                and not any(address in network for network in _EXCLUDED)
            )
        except (KeyError, TypeError, ValueError):
            allowed = False
        if not allowed:
            raise BlockedTarget("This name resolved to a restricted address. The test was stopped.")


class RunBudget:
    """Rolling limits for one Gunicorn worker, independent of forwarding headers."""

    def __init__(self, interval=60, total=15, per_target=6, per_client=6):
        self.interval, self.total, self.per_target = interval, total, per_target
        self.recent = deque()
        self.per_client = per_client
        self.lock = Lock()

    def reserve(self, host, client=None):
        with self.lock:
            now = time.monotonic()
            while self.recent and now - self.recent[0][0] >= self.interval:
                self.recent.popleft()
            if (len(self.recent) >= self.total
                    or sum(key == host for _, key, _ in self.recent) >= self.per_target
                    or (client is not None and
                        sum(who == client for _, _, who in self.recent) >= self.per_client)):
                return False
            self.recent.append((now, host, client))
            return True
