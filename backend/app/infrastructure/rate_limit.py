import threading
import time
from collections import OrderedDict, deque

from app.domain.errors import DomainError


class RateLimiter:
    """Single-process rolling windows with bounded memory; proxy headers are ignored."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.windows: OrderedDict[tuple[str, str], deque[float]] = OrderedDict()

    def check(self, group: str, address: str, limit: int) -> None:
        now = time.monotonic()
        with self.lock:
            key = (group, address)
            if key not in self.windows and len(self.windows) >= 1024:
                # Fail closed instead of evicting a live attacker's window.
                expired = [k for k, v in self.windows.items() if not v or v[-1] <= now - 60]
                for item in expired:
                    del self.windows[item]
                if len(self.windows) >= 1024:
                    raise DomainError("RATE_LIMITED", "请求过于频繁，请稍后重试", 429)
            window = self.windows.setdefault(key, deque())
            while window and window[0] <= now - 60:
                window.popleft()
            if len(window) >= limit:
                raise DomainError("RATE_LIMITED", "请求过于频繁，请稍后重试", 429)
            window.append(now)

    def clear(self) -> None:
        with self.lock:
            self.windows.clear()


limiter = RateLimiter()
