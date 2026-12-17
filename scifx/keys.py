# -*- coding: utf-8 -*-
"""Keys: the authority an issuer's ids live under, the key event log that keeps it, and
the signed alias statement that lets a domain point at it. See docs/SPEC.md, section 5.

    authority(pub)              -> the 32-character authority of a first public key
    verify_log(events)          -> LogState, or ValueError saying where the chain breaks
    inception / rotation / recommit   write one key event
    sign_alias / verify_alias   the statement served at https://<domain>/.well-known/scifx

Verifying needs nothing but this file and, for signatures, the `cryptography` package.
Nothing here makes a network call.

ASCII only.
"""
import base64
import hashlib
import re
import time
from typing import Any, NamedTuple, Optional

from .ledger import canonical

AUTHORITY_CONTEXT = b"scifx/authority/1\x00"
EVENT_CONTEXT = b"scifx/key-event/1"
ALIAS_CONTEXT = b"scifx/alias/1"
MAX_KEY_EVENTS = 256
WHY_ROTATE = ("lost", "stolen", "routine")
AUTHORITY_RE = re.compile(r"^[a-z2-7]{32}$")
DOMAIN_RE = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]$")


# ------------------------------------------------------------------ small things
def b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def unb64u(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def iso(t: Optional[float] = None) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() if t is None else t))


def authority(pub: bytes) -> str:
    """sha256("scifx/authority/1" NUL pub), base32, lower-case, unpadded, first 32
    characters. The `/1` is the derivation's version."""
    if not isinstance(pub, (bytes, bytearray)) or len(pub) != 32:
        raise ValueError("an Ed25519 public key is 32 raw bytes")
    d = hashlib.sha256(AUTHORITY_CONTEXT + bytes(pub)).digest()
    return base64.b32encode(d).decode("ascii").rstrip("=").lower()[:32]


def kid_of(pub: bytes) -> str:
    return hashlib.sha256(pub).hexdigest()[:16]


def digest(pub: bytes) -> str:
    """What an event commits to: the fingerprint of the next public key."""
    return "sha256:" + hashlib.sha256(pub).hexdigest()


def event_hash(ev: dict) -> str:
    """The fingerprint of an event, as stored: what the next event's `prev` holds."""
    return "sha256:" + hashlib.sha256(canonical(ev)).hexdigest()


def event_signing_input(ev: dict) -> bytes:
    body = {k: v for k, v in ev.items() if k not in ("sig", "sig_old")}
    return EVENT_CONTEXT + b"\x00" + canonical(body)


# ------------------------------------------------------------------ ed25519
# A public key must decode to a point on the curve (RFC 8032 section 5.1.3).
_P = 2 ** 255 - 19
_D = -121665 * pow(121666, _P - 2, _P) % _P
_SQRT_M1 = pow(2, (_P - 1) // 4, _P)


def _x_of(y: int, sign: int) -> Optional[int]:
    if y >= _P:
        return None
    x2 = (y * y - 1) * pow(_D * y * y + 1, _P - 2, _P)
    if x2 % _P == 0:
        return None if sign else 0
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P:
        x = x * _SQRT_M1 % _P
    if (x * x - x2) % _P:
        return None
    return x


def readable_key(pub: bytes) -> bool:
    if len(pub) != 32:
        return False
    y = int.from_bytes(pub, "little")
    return _x_of(y & ((1 << 255) - 1), y >> 255) is not None


def verify_sig(pub: bytes, sig: Optional[str], msg: bytes) -> bool:
    if not sig:
        return False
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    try:
        Ed25519PublicKey.from_public_bytes(pub).verify(unb64u(sig), msg)
        return True
    except Exception:                                       # noqa: BLE001
        return False


def pub_of(key: Any) -> bytes:
    from cryptography.hazmat.primitives import serialization as s
    return key.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)


def new_key() -> Any:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    return Ed25519PrivateKey.generate()


# ------------------------------------------------------------------ the key event log
class LogState(NamedTuple):
    inception: bytes      # the first key: the authority comes from it, forever
    pub: bytes            # the key in force now
    next: str             # fingerprint of the committed next key
    n: int                # the last event's number
    authority: str
    pubs: tuple           # every key the log ever held, oldest first
    head: str             # fingerprint of the last event


def verify_log(events: Any) -> LogState:
    """The whole chain, or a ValueError saying where it breaks."""
    if not isinstance(events, list) or not events:
        raise ValueError("No key events.")
    if len(events) > MAX_KEY_EVENTS:
        raise ValueError("More than %d key events." % MAX_KEY_EVENTS)
    pubs = []
    cur = None
    nxt = ""
    prev = None
    for i, ev in enumerate(events):
        if not isinstance(ev, dict) or ev.get("n") != i:
            raise ValueError("Key event %d is missing or out of order." % i)
        try:
            pub = unb64u(str(ev["pub"]))
        except Exception as err:                            # noqa: BLE001
            raise ValueError("Key event %d has no readable key." % i) from err
        if not readable_key(pub):
            raise ValueError("Key event %d has no readable key." % i)
        if ev.get("kid") != kid_of(pub) or not isinstance(ev.get("next"), str):
            raise ValueError("Key event %d is malformed." % i)
        msg = event_signing_input(ev)
        if i == 0:
            if ev.get("type") != "inception" or "prev" in ev:
                raise ValueError("The first key event must be the inception.")
        else:
            if ev.get("prev") != event_hash(prev):
                raise ValueError("Key event %d does not follow event %d." % (i, i - 1))
            t = ev.get("type")
            if t == "rotation":
                if digest(pub) != nxt:
                    raise ValueError("Key event %d rotates to a key event %d never committed to."
                                     % (i, i - 1))
                if "sig_old" in ev and not verify_sig(cur, ev["sig_old"], msg):
                    raise ValueError("Key event %d: the old key's signature does not check." % i)
            elif t == "recommit":
                if pub != cur:
                    raise ValueError("Key event %d recommits with a key that is not in force." % i)
            else:
                raise ValueError("Key event %d has an unknown type." % i)
        if not verify_sig(pub, ev.get("sig"), msg):
            raise ValueError("Key event %d: its signature does not check." % i)
        if pub not in pubs:
            pubs.append(pub)
        cur, nxt, prev = pub, ev["next"], ev
    return LogState(inception=pubs[0], pub=cur, next=nxt, n=len(events) - 1,
                    authority=authority(pubs[0]), pubs=tuple(pubs), head=event_hash(prev))


def inception(key: Any, next_pub: bytes, at: Optional[str] = None) -> dict:
    pub = pub_of(key)
    ev = {"n": 0, "type": "inception", "kid": kid_of(pub), "pub": b64u(pub),
          "next": digest(next_pub), "at": at or iso()}
    ev["sig"] = b64u(key.sign(event_signing_input(ev)))
    return ev


def rotation(events: list, new_key: Any, next_pub: bytes, why: str,
             old_key: Any = None, at: Optional[str] = None) -> dict:
    """The committed next key takes over. ValueError if it is not the committed one."""
    if why not in WHY_ROTATE:
        raise ValueError("Say why: %s." % ", ".join(WHY_ROTATE))
    state = verify_log(events)
    pub = pub_of(new_key)
    if digest(pub) != state.next:
        raise ValueError("This is not the key the log last committed to.")
    last = events[-1]
    ev = {"n": last["n"] + 1, "type": "rotation", "kid": kid_of(pub), "pub": b64u(pub),
          "next": digest(next_pub), "prev": event_hash(last), "why": why, "at": at or iso()}
    msg = event_signing_input(ev)
    ev["sig"] = b64u(new_key.sign(msg))
    if old_key is not None and pub_of(old_key) == state.pub:
        ev["sig_old"] = b64u(old_key.sign(msg))
    return ev


def recommit(events: list, key: Any, next_pub: bytes, at: Optional[str] = None) -> dict:
    """Same key, a new committed next key (the old next key is lost)."""
    state = verify_log(events)
    pub = pub_of(key)
    if pub != state.pub:
        raise ValueError("Only the key in force can recommit.")
    last = events[-1]
    ev = {"n": last["n"] + 1, "type": "recommit", "kid": kid_of(pub), "pub": b64u(pub),
          "next": digest(next_pub), "prev": event_hash(last), "why": "next_key_replaced",
          "at": at or iso()}
    ev["sig"] = b64u(key.sign(event_signing_input(ev)))
    return ev


# ------------------------------------------------------------------ alias statements
def alias_signing_input(statement: dict) -> bytes:
    body = {k: v for k, v in statement.items() if k != "key_events"}
    body["sig"] = {k: v for k, v in (statement.get("sig") or {}).items() if k != "value"}
    return ALIAS_CONTEXT + b"\x00" + canonical(body)


def sign_alias(key: Any, events: list, domain: str, at: Optional[str] = None) -> dict:
    """The statement `domain is this authority`, signed by the key in force."""
    domain = domain.strip().lower().rstrip(".")
    if not DOMAIN_RE.match(domain):
        raise ValueError("%r is not a domain name" % domain)
    state = verify_log(events)
    pub = pub_of(key)
    if pub != state.pub:
        raise ValueError("Only the key in force can sign an alias.")
    st = {"scifx": "0.1", "alias": domain, "authority": state.authority, "at": at or iso(),
          "sig": {"alg": "ed25519", "kid": kid_of(pub), "over": ALIAS_CONTEXT.decode("ascii")},
          "key_events": events}
    st["sig"]["value"] = b64u(key.sign(alias_signing_input(st)))
    return st


def verify_alias(statement: Any, domain: str) -> str:
    """The authority `domain` names, or ValueError. `domain` is the one the statement was
    fetched from, never the one written inside it."""
    if not isinstance(statement, dict) or statement.get("scifx") != "0.1":
        raise ValueError("Not an alias statement.")
    domain = domain.strip().lower().rstrip(".")
    if statement.get("alias") != domain:
        raise ValueError("The statement is for %r, not %r." % (statement.get("alias"), domain))
    a = statement.get("authority")
    if not isinstance(a, str) or not AUTHORITY_RE.match(a):
        raise ValueError("The statement names no authority.")
    state = verify_log(statement.get("key_events"))
    if state.authority != a:
        raise ValueError("The key events are not this authority's.")
    sig = statement.get("sig") or {}
    if sig.get("alg") != "ed25519" or sig.get("over") != ALIAS_CONTEXT.decode("ascii"):
        raise ValueError("The signature is not an ed25519 alias signature.")
    if sig.get("kid") != kid_of(state.pub):
        raise ValueError("The statement is not signed by the key in force.")
    if not verify_sig(state.pub, sig.get("value"), alias_signing_input(statement)):
        raise ValueError("The signature does not check.")
    return a
