import hmac
import secrets
from time import time
from typing import Protocol

PACKAGE = "uk.vsnet.callbridge"


class PushWakeProvider(Protocol):
    async def wake(self, device: dict, call_id: str) -> None: ...


def signature(secret, call_id, ts, nonce):
    return hmac.digest(secret.encode(), f"{call_id}|{ts}|{nonce}".encode(), "sha256").hex()


def command(secret, call_id):
    ts = int(time())
    nonce = secrets.token_hex(16)
    sig = signature(secret, call_id, ts, nonce)
    extras = dict(call_id=call_id, ts_unix_s=ts, nonce=nonce, sig=sig)
    return dict(
        message="command_broadcast_intent",
        data=dict(
            ttl=0,
            priority="high",
            intent_action=PACKAGE + ".WAKE",
            intent_package_name=PACKAGE,
            intent_class_name=PACKAGE + ".wake.CompanionBroadcastReceiver",
            intent_extras=",".join(f"{k}:{v}:String" for k, v in extras.items()),
        ),
    )
