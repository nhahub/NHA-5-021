"""HTTP protections shared by the web app and its API. No request bodies or IDs in logs."""
from base64 import b64encode
from collections import OrderedDict
from hashlib import sha256
from ipaddress import ip_address
import logging
import os
import re
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit


def browser_headers(html=None):
    headers = {
        "Strict-Transport-Security": "max-age=31536000",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
        "Cross-Origin-Resource-Policy": "same-origin",
    }
    if html is not None:
        # Vite rewrites BASE_URL. Hash the shipped theme initializer with browser line endings.
        script = re.search(rb"<script>(.*?)</script>", html, re.S)
        digest = ""
        if script:
            source = script[1].replace(b"\r\n", b"\n").replace(b"\r", b"\n")
            digest = " 'sha256-" + b64encode(sha256(source).digest()).decode() + "'"
        headers["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; "
            "form-action 'self'; script-src 'self'" + digest + "; script-src-attr 'none'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https:; "
            "font-src 'self' data:; media-src 'self' blob: data:; connect-src 'self' blob: data:; "
            "worker-src 'self' blob:; frame-src 'none'"
        )
    return headers


def foreign_write(headers, host):
    if headers.get("Sec-Fetch-Site") in ("cross-site", "same-site"):
        return True
    origin = headers.get("Origin")
    if origin is None:
        return False  # CLI clients. Cookie mutations also require X-NVIP-Request.
    try:
        parsed = urlsplit(origin)
        return not (parsed.scheme in ("http", "https") and parsed.netloc
                    and parsed.netloc.lower() == host.lower() and not parsed.username
                    and not (parsed.path or parsed.query or parsed.fragment)
                    and (not os.getenv("WEBSITE_SITE_NAME") or parsed.scheme == "https"))
    except ValueError:
        return True


def peer(handler):
    # App Service appends the connecting address. Never trust a caller-supplied first hop.
    if os.getenv("WEBSITE_SITE_NAME"):
        addr = handler.headers.get("X-Forwarded-For", "").split(",")[-1].strip()
        if re.fullmatch(r"[\d.]+:\d+|\[[0-9a-fA-F:]+\]:\d+", addr):
            addr = addr.rsplit(":", 1)[0].strip("[]")
        try:
            return str(ip_address(addr))
        except ValueError:
            pass
    return handler.client_address[0]


def budget(path, method):
    if path.endswith(("/login", "/prepare")):
        return "signin", 30
    if path.endswith(("/register", "/forgot-password", "/send-verification")):
        return "registration", 6
    if path.startswith(("/api/web/auth/", "/api/auth/")) and method != "GET":
        return "identity", 20
    if path.startswith(("/api/v1/images/", "/api/classify/")):
        return "inference", 24
    if path.startswith(("/api/assistant/", "/api/student/", "/api/research/", "/api/pilot/evidence")):
        return ("assistant", 35) if method == "POST" else ("search", 100)
    if path.startswith("/api/workspaces") and method != "GET":
        return "workspace", 60
    return "api", 240


class Traffic:
    """Per-process sliding refill, bounded cardinality and eviction. SQL also limits per account."""
    def __init__(self, capacity=8192):
        self.lock = Lock()
        self.buckets = OrderedDict()
        self.capacity = capacity
        self.last_warning = {}

    def allow(self, address, rule, now=None):
        category, limit = rule
        key = (address, category)
        with self.lock:
            now = monotonic() if now is None else now
            tokens, last = self.buckets.pop(key, (limit, now))
            available = min(limit, tokens + (now - last) * limit / 60)
            passed = available >= 1
            self.buckets[key] = (available - int(passed), now)
            if len(self.buckets) > self.capacity:
                self.buckets.popitem(last=False)
            if not passed and now - self.last_warning.get(category, -60) >= 60:
                logging.warning("security_event=rate_limit group=%s", category)
                self.last_warning[category] = now
            return passed
