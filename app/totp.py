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
from typing import Optional


def generate_totp_secret() -> str:
    """Generates a secure 20-byte base32 TOTP secret string."""
    random_bytes = secrets.token_bytes(20)
    return base64.b32encode(random_bytes).decode("utf-8").replace("=", "")


def get_totp_token(secret_b32: str, intervals_no: Optional[int] = None, step: int = 30, digits: int = 6) -> str:
    """Calculates standard RFC 6238 TOTP 6-digit passcode for a given secret."""
    if intervals_no is None:
        intervals_no = int(time.time()) // step

    cleaned = secret_b32.strip().upper()
    pad_len = (8 - len(cleaned) % 8) % 8
    key = base64.b32decode(cleaned + "=" * pad_len)

    msg = struct.pack(">Q", intervals_no)
    h = hmac.new(key, msg, hashlib.sha1).digest()
    o = h[19] & 15
    code = struct.unpack(">I", h[o:o + 4])[0] & 0x7FFFFFFF
    code %= 10 ** digits
    return str(code).zfill(digits)


def verify_totp(secret_b32: str, token: str, window: int = 1, step: int = 30) -> bool:
    """Verifies a 6-digit TOTP code allowing +/- window intervals for clock drift."""
    if not token or not secret_b32:
        return False
    clean_token = str(token).strip()
    curr_interval = int(time.time()) // step
    for offset in range(-window, window + 1):
        if get_totp_token(secret_b32, curr_interval + offset, step=step) == clean_token:
            return True
    return False
