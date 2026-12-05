"""
security.py - Input Validation, Rate Limiting, CORS & HTTP Security Headers
Provides lightweight, dependency-free security controls for the Flask API.
"""

import os
import re
import time
from collections import defaultdict, deque
from functools import wraps
from threading import Lock
from flask import request, jsonify

# Strict ticker/symbol pattern: 1-15 chars, uppercase letters, digits, ., -, =
_SYMBOL_RE = re.compile(r'^[A-Z0-9.\-=]{1,15}$')
VALID_INTERVALS = frozenset({'1m', '5m', '15m', '1h', '1d'})


def validate_symbol(raw_symbol: str) -> str:
    """
    Sanitize and validate a market ticker symbol.
    Raises ValueError if the symbol contains unexpected characters or length.
    """
    if not raw_symbol or not isinstance(raw_symbol, str):
        raise ValueError("Symbol is required.")
    cleaned = raw_symbol.strip().upper()
    if not _SYMBOL_RE.match(cleaned):
        raise ValueError("Invalid ticker symbol format.")
    return cleaned


def validate_interval(raw_interval: str) -> str:
    """Return a validated interval string, defaulting to '1d'."""
    if raw_interval in VALID_INTERVALS:
        return raw_interval
    return '1d'


def get_allowed_origins():
    """
    Read allowed CORS origins from ALLOWED_ORIGINS env var (comma-separated).
    Defaults to local dev origins plus Vercel deployment URLs when present.
    """
    env_origins = os.environ.get('ALLOWED_ORIGINS', '').strip()
    if env_origins:
        return [o.strip() for o in env_origins.split(',') if o.strip()]
    origins = [
        'http://localhost:5173',
        'http://127.0.0.1:5173',
        'http://localhost:5000',
        'http://127.0.0.1:5000',
    ]
    for env_key in ('VERCEL_URL', 'VERCEL_BRANCH_URL', 'VERCEL_PROJECT_PRODUCTION_URL'):
        host = os.environ.get(env_key, '').strip()
        if host:
            origins.append(host if host.startswith(('http://', 'https://')) else f'https://{host}')
    return origins


def apply_security_headers(response):
    """Attach standard HTTP security headers to every response."""
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'DENY')
    response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    response.headers.setdefault('Permissions-Policy', 'geolocation=(), microphone=(), camera=()')
    return response


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by client IP + bucket."""

    def __init__(self):
        self._hits = defaultdict(deque)
        self._lock = Lock()

    def is_allowed(self, key: str, max_requests: int, window_seconds: int) -> tuple[bool, int]:
        now = time.time()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= max_requests:
                retry_after = max(1, int(q[0] + window_seconds - now) + 1)
                return False, retry_after
            q.append(now)
            return True, 0


rate_limiter = SlidingWindowRateLimiter()


def rate_limit(max_requests: int = 30, window_seconds: int = 60, bucket: str = 'default'):
    """Flask route decorator enforcing per-IP sliding-window rate limits."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            # Bypass rate limiting during pytest runs
            from flask import current_app
            if current_app.config.get('TESTING'):
                return fn(*args, **kwargs)

            client_ip = request.headers.get('X-Forwarded-For', request.remote_addr or 'unknown').split(',')[0].strip()
            key = f"{bucket}:{client_ip}"
            allowed, retry_after = rate_limiter.is_allowed(key, max_requests, window_seconds)
            if not allowed:
                resp = jsonify({
                    "error": "Rate limit exceeded. Please wait before retrying.",
                    "retry_after_seconds": retry_after
                })
                resp.status_code = 429
                resp.headers['Retry-After'] = str(retry_after)
                return resp
            return fn(*args, **kwargs)
        return wrapper
    return decorator
