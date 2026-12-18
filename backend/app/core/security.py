import base64
import hashlib
import hmac
import secrets
import time
from collections import OrderedDict, deque

from fastapi import Request

from app.core.errors import ServiceError


class Access:
    def __init__(self, password: str, secret: str):
        self.password = password
        self.secret = (secret or secrets.token_hex(32)).encode()
        self.requests: OrderedDict[str, deque[float]] = OrderedDict()

    def token(self) -> str:
        expires = str(int(time.time()) + 30 * 86400)
        signature = hmac.new(self.secret, expires.encode(), hashlib.sha256).hexdigest()
        return base64.urlsafe_b64encode(f"{expires}:{signature}".encode()).decode()

    def authenticated(self, request: Request) -> bool:
        if not self.password:
            return True
        try:
            raw = base64.urlsafe_b64decode(request.cookies.get("may_session", "")).decode()
            expires, signature = raw.split(":", 1)
            expected = hmac.new(self.secret, expires.encode(), hashlib.sha256).hexdigest()
            return int(expires) > time.time() and hmac.compare_digest(signature, expected)
        except (ValueError, UnicodeDecodeError):
            return False

    def require(self, request: Request):
        if not self.authenticated(request):
            raise ServiceError("Nhập mật khẩu để mở Mây.", 401)

    def limit(self, request: Request, bucket: str = "api", count: int = 40):
        # No trust in caller-provided X-Forwarded-For headers.
        key = f"{request.client.host if request.client else 'unknown'}:{bucket}"
        now = time.monotonic()
        times = self.requests.setdefault(key, deque())
        self.requests.move_to_end(key)
        while times and now - times[0] > 60:
            times.popleft()
        if len(times) >= count:
            raise ServiceError("Bạn thao tác hơi nhanh. Thử lại sau một phút nhé.", 429)
        times.append(now)
        while len(self.requests) > 1024:
            self.requests.popitem(last=False)
