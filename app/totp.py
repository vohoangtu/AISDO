"""Enterprise RFC 6238 Time-Based One-Time Password (TOTP) Authenticator.
Pure standard-library implementation compatible with Google Authenticator,
Microsoft Authenticator, and 1Password for Human-in-the-loop Gate 2FA.
"""
import base64
import hashlib
import hmac
import struct
import time
import secrets
import re
from typing import Optional


def generate_totp_secret() -> str:
    """Generates a secure 20-byte base32 TOTP secret string."""
    random_bytes = secrets.token_bytes(20)
    return base64.b32encode(random_bytes).decode("utf-8").replace("=", "")


def _decode_totp_secret(secret_b32: str) -> bytes:
    cleaned = secret_b32.strip().upper().rstrip("=")
    if not re.fullmatch(r"[A-Z2-7]{32,}", cleaned):
        raise ValueError("TOTP secret must be valid Base32 encoding of at least 20 bytes")
    pad_len = (8 - len(cleaned) % 8) % 8
    key = base64.b32decode(cleaned + "=" * pad_len)
    if len(key) < 20:
        raise ValueError("TOTP secret must contain at least 20 bytes")
    return key


def get_totp_token(secret_b32: str, intervals_no: Optional[int] = None, step: int = 30, digits: int = 6) -> str:
    """Calculates standard RFC 6238 TOTP 6-digit passcode for a given secret."""
    if intervals_no is None:
        intervals_no = int(time.time()) // step

    key = _decode_totp_secret(secret_b32)

    msg = struct.pack(">Q", intervals_no)
    h = hmac.new(key, msg, hashlib.sha1).digest()
    o = h[19] & 15
    code = struct.unpack(">I", h[o:o + 4])[0] & 0x7FFFFFFF
    code %= 10 ** digits
    return str(code).zfill(digits)


def verify_totp(secret_b32: str, token: str, window: int = 1, step: int = 30) -> bool:
    """Verifies a 6-digit TOTP code allowing +/- window intervals for clock drift."""
    if (not isinstance(token, str) or not isinstance(secret_b32, str)
            or not re.fullmatch(r"[0-9]{6}", token.strip())
            or step <= 0 or window < 0):
        return False
    clean_token = str(token).strip()
    curr_interval = int(time.time()) // step
    for offset in range(-window, window + 1):
        if hmac.compare_digest(get_totp_token(secret_b32, curr_interval + offset, step=step), clean_token):
            return True
    return False


def consume_totp(secret_b32: str, token: str, window: int = 1, step: int = 30) -> bool:
    """Verify and atomically consume a TOTP counter across application workers."""
    if not isinstance(secret_b32, str) or not isinstance(token, str):
        return False
    secret = secret_b32.strip()
    clean_token = token.strip()
    if not secret or not re.fullmatch(r"[0-9]{6}", clean_token) or step <= 0 or window < 0:
        return False

    curr_interval = int(time.time()) // step
    matching_counters = []
    try:
        secret_material = _decode_totp_secret(secret)
        for offset in range(-window, window + 1):
            counter = curr_interval + offset
            if counter >= 0 and hmac.compare_digest(get_totp_token(secret, counter, step=step), clean_token):
                matching_counters.append(counter)
    except (ValueError, TypeError):
        return False
    # A six-digit collision across adjacent counters is rare but ambiguous:
    # consuming only one match would let the same token be accepted again for
    # the other counter on a later request. Reject it instead of weakening the
    # one-use replay guarantee.
    if len(matching_counters) != 1:
        return False

    import hashlib
    secret_id = hashlib.sha256(secret_material).digest()
    matched_counter = matching_counters[0]
    try:
        from app.storage import project_storage
        return project_storage.consume_totp_counter(secret_id, matched_counter)
    except Exception:
        # Fail closed if replay state cannot be durably recorded.
        return False
