"""Owner PIN for the phone app's owner tools (Sync laptop <-> PC, Push friend version, Update & restart).

Two locks must both open:
  1. `owner_tools: true` in config/config.yaml (only on the owner's own machines; config/ isn't in git)
  2. the owner PIN, sent by the app as the X-Owner-Pin header (so someone with the laptop's key still can't use them)

The PIN is stored only as a salted hash in config/owner_pin.json. 5 wrong PINs lock it for 10 minutes.
"""

import hashlib
import hmac
import json
import os
import secrets
import threading
import time

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # scripts/
_PIN_FILE = os.path.join(_HERE, "config", "owner_pin.json")
_lock = threading.Lock()
_fails: list = []  # times of recent wrong PINs (per process)
MAX_FAILS = 5
LOCK_SECONDS = 600


def _hash(pin: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), 200_000).hex()


def pin_is_set() -> bool:
    try:
        with open(_PIN_FILE, encoding="utf-8") as fh:
            d = json.load(fh)
        return bool(d.get("salt") and d.get("hash"))
    except (OSError, ValueError):
        return False


def _locked_for() -> int:
    now = time.time()
    _fails[:] = [t for t in _fails if now - t < LOCK_SECONDS]
    if len(_fails) >= MAX_FAILS:
        return int(LOCK_SECONDS - (now - _fails[0]))
    return 0


def set_pin(pin: str) -> tuple[bool, str]:
    """First-time setup only (changing it: delete config/owner_pin.json on the laptop)."""
    pin = (pin or "").strip()
    if not pin.isdigit() or not 4 <= len(pin) <= 12:
        return False, "The PIN must be 4-12 digits."
    with _lock:
        if pin_is_set():
            return False, "An owner PIN is already set. To change it, delete config/owner_pin.json on the laptop."
        salt = secrets.token_hex(16)
        os.makedirs(os.path.dirname(_PIN_FILE), exist_ok=True)
        with open(_PIN_FILE, "w", encoding="utf-8") as fh:
            json.dump({"salt": salt, "hash": _hash(pin, salt)}, fh)
    return True, "Owner PIN set."


def check(pin: str | None) -> tuple[bool, str]:
    """(ok, message) for a PIN from the app."""
    with _lock:
        wait = _locked_for()
        if wait:
            return False, f"Too many wrong PINs - try again in {wait // 60 + 1} min."
        try:
            with open(_PIN_FILE, encoding="utf-8") as fh:
                d = json.load(fh)
        except (OSError, ValueError):
            return False, "No owner PIN set yet."
        if pin and hmac.compare_digest(_hash(str(pin).strip(), d["salt"]), d["hash"]):
            _fails.clear()
            return True, "Unlocked."
        if pin:
            _fails.append(time.time())
        return False, "Wrong owner PIN." if pin else "Owner PIN needed."
