"""Shared helpers for the AutoFarmers GUI, the Discord control and the phone page (split out of AutoFarmers.py)."""
import datetime
import os
import re
import threading

SCRIPTS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # .../AutoFarming/scripts
_RESUME_FILE = os.path.join(SCRIPTS_DIR, "logs", "restart_resume.json")


class _LiveLog:
    """Last ~500 lines of every farmer's output, for the Logs panel on the phone page. Repeats of the same line are
    folded into one line with a counter, so a stuck loop shows as one growing line instead of flooding the panel."""

    _lock = threading.Lock()
    _lines: list = []  # [id, "HH:MM:SS name: text", repeat_count, base_text, key]
    # id changes every time a line changes (so it is sent again); key stays the same for the line's whole life, so the
    # phone can replace the right line when a repeat counter goes up (instead of guessing it's the last one)
    _next_id = 1
    _MAX = 500

    @classmethod
    def add(cls, source: str, text: str) -> None:
        now = datetime.datetime.now().strftime("%H:%M:%S")
        with cls._lock:
            for raw in text.splitlines():
                line = raw.rstrip()
                if not line.strip():
                    continue
                base = re.sub(r"\d+(\.\d+)?", "#", line)  # "score 0.33" and "score 0.35" count as the same line
                if cls._lines and cls._lines[-1][3] == base:
                    last = cls._lines[-1]
                    last[2] += 1
                    last[1] = f"{now} {source}: {line}  (x{last[2]})"
                    last[0] = cls._next_id  # changed -> send it again
                else:
                    cls._lines.append([cls._next_id, f"{now} {source}: {line}", 1, base, cls._next_id])
                    if len(cls._lines) > cls._MAX:
                        del cls._lines[: len(cls._lines) - cls._MAX]
                cls._next_id += 1

    @classmethod
    def since(cls, last_id: int) -> dict:
        with cls._lock:
            if last_id <= 0 or not cls._lines or last_id < cls._lines[0][0] - 1:
                rows = cls._lines  # first load (or too far behind): everything
                full = True
            else:
                rows = [r for r in cls._lines if r[0] > last_id]
                full = False
            return {"full": full, "last": cls._next_id - 1, "lines": [[r[0], r[1], r[4]] for r in rows]}


def _discord_log(text: str):
    """Append a line to scripts/logs/discord_status.log (the GUI has no visible console for this)."""
    try:
        log_dir = os.path.join(SCRIPTS_DIR, "logs")
        os.makedirs(log_dir, exist_ok=True)
        path = os.path.join(log_dir, "discord_status.log")
        try:  # size cap: over 1 MB -> keep it as discord_status.log.1 and start a new file (was 1.35 MB, 16-12-2026)
            if os.path.getsize(path) > 1_000_000:
                os.replace(path, path + ".1")
        except OSError:
            pass
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {text}\n")
    except Exception:
        pass


def _demon_rewards_text() -> str:
    """Indura rewards for Discord: this session and all-time (logs/reward_session.json and reward_totals.json)."""
    import json as _json
    from pathlib import Path as _Path

    logs = _Path(SCRIPTS_DIR) / "logs"

    def _load(fname):
        try:
            return _json.loads((logs / fname).read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _row(t):
        return (
            f"{int(t.get('anvil', 0)):,} anvils · {int(t.get('sa_fragments', 0)):,} SA frags · "
            f"{int(t.get('chaos_fragments', 0)):,} chaos frags · {int(t.get('costume_box', 0)):,} costume boxes"
        )

    session, total = _load("reward_session.json"), _load("reward_totals.json")
    if not session and not total:
        return ""
    return (
        "\n**Indura rewards**"
        f"\nThis session ({int(session.get('wins_read', 0))} wins): {_row(session)}"
        f"\nAll-time ({int(total.get('wins_read', 0)):,} wins): {_row(total)}"
    )
