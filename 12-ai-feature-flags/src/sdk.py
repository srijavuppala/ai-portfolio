"""Python client SDK for the AI Feature Flag gateway."""
import time
import threading
import requests
from typing import Optional


class FlagClient:
    """Thread-safe feature flag client with local TTL cache and graceful degradation.

    Usage::

        client = FlagClient("http://localhost:8000")
        if client.is_enabled("new-summarizer", user_id="user-123"):
            result = new_summarizer(text)
            client.record_quality("new-summarizer", "user-123", score=0.95)
        else:
            result = old_summarizer(text)
    """

    def __init__(
        self,
        gateway_url: str,
        ttl_seconds: int = 30,
        default: bool = False,
        timeout_seconds: float = 2.0,
    ):
        self.gateway_url = gateway_url.rstrip("/")
        self.ttl = ttl_seconds
        self.default = default
        self.timeout = timeout_seconds

        # Cache: flag_key -> {"variant": str, "expires_at": float}
        self._cache: dict[str, dict] = {}
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def is_enabled(self, flag_key: str, user_id: str = "anonymous") -> bool:
        """Return True if the experimental variant is assigned for this user.

        Evaluation order:
        1. Unexpired cache entry
        2. Live API call -> populate cache
        3. Stale cache (gateway unreachable)
        4. Configured default
        """
        cache_key = f"{flag_key}:{user_id}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached == "experimental"

        try:
            variant = self._fetch_variant(flag_key, user_id)
            self._set_cache(cache_key, variant)
            return variant == "experimental"
        except Exception:
            # Graceful degradation: use stale cache if available
            stale = self._get_stale(cache_key)
            if stale is not None:
                return stale == "experimental"
            return self.default

    def record_quality(
        self,
        flag_key: str,
        user_id: str,
        score: float,
        variant: Optional[str] = None,
        latency_ms: float = 0.0,
    ) -> bool:
        """Report a quality metric back to the gateway.

        Returns True on success, False if the gateway is unreachable (non-fatal).
        """
        if variant is None:
            cache_key = f"{flag_key}:{user_id}"
            variant = self._get_stale(cache_key) or ("experimental" if self.is_enabled(flag_key, user_id) else "baseline")

        payload = {
            "flag_key": flag_key,
            "variant": variant,
            "user_id": user_id,
            "quality_score": float(score),
            "latency_ms": float(latency_ms),
        }
        try:
            r = requests.post(
                f"{self.gateway_url}/flags/{flag_key}/observe",
                json=payload,
                timeout=self.timeout,
            )
            return r.status_code == 200
        except Exception:
            return False

    def get_stats(self, flag_key: str) -> dict:
        """Fetch flag statistics from the gateway. Returns {} on failure."""
        try:
            r = requests.get(
                f"{self.gateway_url}/flags/{flag_key}/stats",
                timeout=self.timeout,
            )
            return r.json() if r.status_code == 200 else {}
        except Exception:
            return {}

    def invalidate(self, flag_key: str = None):
        """Manually clear cached entries. Pass flag_key to clear only that flag."""
        with self._lock:
            if flag_key is None:
                self._cache.clear()
            else:
                keys = [k for k in self._cache if k.startswith(f"{flag_key}:")]
                for k in keys:
                    del self._cache[k]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _fetch_variant(self, flag_key: str, user_id: str) -> str:
        r = requests.get(
            f"{self.gateway_url}/flags/{flag_key}/evaluate",
            params={"user_id": user_id},
            timeout=self.timeout,
        )
        r.raise_for_status()
        return r.json().get("variant", "baseline")

    def _get_cached(self, cache_key: str) -> Optional[str]:
        """Return cached variant if not expired, else None."""
        with self._lock:
            entry = self._cache.get(cache_key)
            if entry and entry["expires_at"] > time.monotonic():
                return entry["variant"]
        return None

    def _get_stale(self, cache_key: str) -> Optional[str]:
        """Return cached variant regardless of expiry (for degraded mode)."""
        with self._lock:
            entry = self._cache.get(cache_key)
            return entry["variant"] if entry else None

    def _set_cache(self, cache_key: str, variant: str):
        with self._lock:
            self._cache[cache_key] = {
                "variant": variant,
                "expires_at": time.monotonic() + self.ttl,
            }


if __name__ == "__main__":
    import sys

    gateway = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
    client = FlagClient(gateway, ttl_seconds=10)

    flag = "new-summarizer"
    users = [f"user-{i}" for i in range(5)]

    print(f"Checking flag '{flag}' for {len(users)} users (gateway: {gateway})")
    for uid in users:
        enabled = client.is_enabled(flag, uid)
        variant = "experimental" if enabled else "baseline"
        print(f"  {uid}: {variant}")
        if enabled:
            client.record_quality(flag, uid, score=0.92)

    print("\nStats:", client.get_stats(flag))
