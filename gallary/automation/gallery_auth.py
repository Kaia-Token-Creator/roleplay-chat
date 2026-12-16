"""Dedicated gallery credential derived without transmitting the existing render token."""
import hashlib
import hmac
import os
def ingest_token():
    explicit=os.environ.get("GALLARY_INGEST_TOKEN","")
    if explicit:
        if len(explicit)<32:raise RuntimeError("Invalid gallery token")
        return explicit
    key=os.environ.get("SHORTS_RENDER_TOKEN","")
    if len(key)<32:raise RuntimeError("Gallery credentials unavailable")
    return hmac.new(key.encode(),b"kpop-whatif/gallary-ingest/v1",hashlib.sha256).hexdigest()
