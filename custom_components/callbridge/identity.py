import hmac
from collections import deque
from hashlib import sha256
from secrets import token_urlsafe
from time import time


def digest(token):
    return sha256(token.encode()).hexdigest()


class Directory:
    def __init__(self, devices):
        self.devices = devices
        self.codes: dict[str, tuple] = {}
        self.tickets: dict[str, float] = {}
        self.requests: deque[tuple] = deque()

    def issue(self, notify, name, urls):
        self.codes = {k: v for k, v in self.codes.items() if v[0] > time()}
        code = token_urlsafe(32)
        self.codes[code] = (time() + 300, notify, name, urls)
        return code

    def exchange(self, code, ip):
        now = time()
        while self.requests and self.requests[0][0] < now - 60:
            self.requests.popleft()
        if len(self.requests) >= 200 or sum(i == ip for _, i in self.requests) >= 10:
            raise OverflowError
        self.requests.append((now, ip))
        expiry, notify, name, urls = self.codes.pop(code)
        if expiry <= now:
            raise ValueError
        key = token_urlsafe(16)
        token = token_urlsafe(32)
        secret = token_urlsafe(32)
        self.devices[key] = dict(
            name=name,
            notify=notify,
            hash=digest(token),
            wake_secret=secret,
            last_seen=0,
        )
        return dict(device_id=key, token=token, wake_secret=secret, notify=notify, **urls)

    def verify(self, token):
        return next(
            (k for k, d in self.devices.items() if hmac.compare_digest(d["hash"], digest(token))),
            None,
        )

    def ticket(self):
        self.tickets = {k: v for k, v in self.tickets.items() if v > time()}
        token = token_urlsafe(32)
        self.tickets[token] = time() + 30
        return token
