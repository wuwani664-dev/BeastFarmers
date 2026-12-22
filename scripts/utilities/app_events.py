"""Events for the phone app: stuck alerts and status pictures, kept in scripts/logs/app_events/.

Written by any process (farmers and AutoFarmers), read by the phone page server (/events, /event_image).
Only the newest 200 events are kept. Dependency-free on purpose.
"""
import json
import os
import threading
import time

_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs", "app_events")
_INDEX = os.path.join(_DIR, "events.jsonl")
_KEEP = 200
_lock = threading.Lock()


def _read() -> list:
    try:
        with open(_INDEX, encoding="utf-8") as fh:
            return [json.loads(ln) for ln in fh if ln.strip()]
    except (OSError, ValueError):
        return []


def add_event(kind: str, text: str, image: bytes | None = None, ext: str = "jpg") -> None:
    """kind: "alert" (stuck / recovery) or "status" (hourly picture). Never raises."""
    try:
        with _lock:
            os.makedirs(_DIR, exist_ok=True)
            events = _read()
            # time-based id, unique across processes
            eid = max(int(time.time() * 1000), (events[-1]["id"] + 1) if events else 0)
            ev = {"id": eid, "ts": time.time(), "kind": kind, "text": text[:2000], "image": None}
            if image:
                name = f"{eid}.{ext}"
                with open(os.path.join(_DIR, name), "wb") as fh:
                    fh.write(image)
                ev["image"] = name
            events.append(ev)
            for old in events[:-_KEEP]:
                if old.get("image"):
                    try:
                        os.remove(os.path.join(_DIR, old["image"]))
                    except OSError:
                        pass
            events = events[-_KEEP:]
            tmp = _INDEX + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write("".join(json.dumps(e) + "\n" for e in events))
            os.replace(tmp, _INDEX)
    except Exception:
        pass


def events_since(last_id: int) -> dict:
    with _lock:
        events = _read()
    rows = [e for e in events if e["id"] > last_id]
    return {"last": events[-1]["id"] if events else 0, "events": rows[-50:]}


def image_path(name: str) -> str | None:
    """Path of an event picture (only plain file names from the index are allowed)."""
    if not name or os.path.basename(name) != name:
        return None
    path = os.path.join(_DIR, name)
    return path if os.path.isfile(path) else None
