"""Authenticate narrowly scoped inference requests from the staging Worker."""
import hashlib
import hmac
import os
import re
from threading import Lock
import time

_ALLOWED={"/api/assistant/ask","/api/pilot/evidence","/api/research/ask","/api/research/conversations","/api/priority","/api/classify/image"}
_seen={}
_lock=Lock()


def edge_role(headers, method, path, body, *, now=None):
    names=("Role","Time","Nonce","Signature")
    if not any(headers.get("X-NVIP-Edge-"+n) for n in names):
        return None
    role,stamp,nonce,sig=(headers.get("X-NVIP-Edge-"+n,"") for n in names)
    secret=os.environ.get("NVIP_STAGING_EDGE_SECRET","")
    clock=time.time() if now is None else now
    if (len(secret)<32 or method!="POST" or path not in _ALLOWED or role not in {"student","researcher"}
        or not re.fullmatch(r"\d{9,12}",stamp) or abs(clock-int(stamp))>45
        or not re.fullmatch(r"[\da-f-]{36}",nonce) or not re.fullmatch(r"[\da-f]{64}",sig)):
        raise PermissionError("Invalid staging request")
    text="\n".join((method,path,role,stamp,nonce,hashlib.sha256(body).hexdigest()))
    expected=hmac.new(secret.encode(),text.encode(),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected,sig):
        raise PermissionError("Invalid staging request")
    with _lock:
        for key,expiry in list(_seen.items()):
            if expiry<clock: del _seen[key]
        if nonce in _seen or len(_seen)>=4096:
            raise PermissionError("Duplicate or saturated staging request")
        _seen[nonce]=int(stamp)+45
    return "explorer" if role=="student" else role
