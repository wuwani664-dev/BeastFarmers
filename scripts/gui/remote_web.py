"""Phone page server (live view, taps, logs, commands) - split out of AutoFarmers.py, behaviour unchanged."""
import ctypes
import os
import threading
import time

from PyQt5.QtCore import QObject, pyqtSignal

from gui.common import SCRIPTS_DIR, _RESUME_FILE, _LiveLog, _demon_rewards_text, _discord_log
from utilities.app_config import config


def _owner_pin_set() -> bool:
    try:
        from utilities import owner_pin

        return owner_pin.pin_is_set()
    except Exception:
        return False


class _RemoteWeb(QObject):
    """Live view + tap-to-click page for your phone (config.yaml: remote_web_port, e.g. 8765).

    Open http://<laptop's Tailscale IP>:<port>/?key=<key> on the phone. The key is made on first start, saved in
    config/remote_web_key.txt, and the full link is posted to the Discord channel. Without the key every request is refused.
    """

    run_text = pyqtSignal(str, object)  # "!stop" etc, queue for the reply


    def __init__(self, discord_control, parent=None):
        super().__init__(parent)
        self._dc = discord_control
        self.run_text.connect(self._on_text)
        try:
            port = int(config.get("remote_web_port") or 0)
        except (TypeError, ValueError):
            port = 0
        if not port:
            return  # not configured: feature off
        self._port = port
        self._key = self._load_key()
        self._geom = None  # (width, height, window_location, time) of the last picture, so taps don't need a new screenshot
        self._held = 0.0  # time of the last live-drag event while the mouse button is held down (0 = not held)
        self._mouse_lock = threading.Lock()
        threading.Thread(target=self._serve, daemon=True).start()
        threading.Thread(target=self._release_watchdog, daemon=True).start()
        threading.Thread(target=self._snap_watch, daemon=True).start()

    # ── setup ──
    @staticmethod
    def _load_key() -> str:
        import secrets

        path = os.path.join(SCRIPTS_DIR, "config", "remote_web_key.txt")
        try:
            with open(path, encoding="utf-8") as fh:
                key = fh.read().strip()
            if key:
                return key
        except OSError:
            pass
        key = secrets.token_urlsafe(12)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(key)
        return key

    @staticmethod
    def _tailscale_ip() -> str | None:
        import socket

        try:
            ips = socket.gethostbyname_ex(socket.gethostname())[2]
        except OSError:
            ips = []
        for ip in ips:
            a, b = (int(x) for x in ip.split(".")[:2])
            if a == 100 and 64 <= b <= 127:  # Tailscale's address range
                return ip
        return None

    # ── Qt thread: run a farmer command the same way Discord does ──
    def _on_text(self, text: str, q):
        """Every Discord ! command works here too (same as typing it in Discord).
        Pictures (!screenshot, !live, !click ...) still go to your Discord DMs."""
        try:
            dc = self._dc
            owner = next(iter(dc._allowed), None) if dc._allowed else None
            dc._reply_to = (dc._dm.get(owner) if owner else None) or dc._channel
            text = text.strip()
            if not text:
                q.put("Type a command, e.g. !help")
                return
            if dc._wiz is not None and time.time() - dc._wiz["ts"] > 300:
                dc._wiz, dc._wiz_active = None, False
            if dc._wiz is not None and not text.startswith(("!", "/")):  # answers to !start's questions
                q.put(dc._wizard_step(text) or "Done.")
                return
            if dc._wiz is not None:  # a new command replaces the unfinished guided start
                dc._wiz, dc._wiz_active = None, False
            parts = text.lstrip("!/").split(None, 1)
            cmd = parts[0].lower() if parts else ""
            arg = parts[1].strip() if len(parts) > 1 else ""
            reply = dc._run_command(cmd, arg)
            q.put(reply or "📩 Sent to your Discord DMs.")
        except Exception as exc:
            q.put(f"Error: {exc!r}")

    def _farmers(self) -> list:
        """Every farmer with its options and current values, grouped like the app's sidebar (for the phone picker)."""
        dc = self._dc

        def build():
            sections = []
            for title, names in dc._farmer_sections(favorites=False):
                items = []
                for n in names:
                    c = dc._controllers.get(n)
                    if c is None:
                        continue
                    try:
                        cur = c.get_arg_values()
                    except Exception:
                        cur = {}
                    args = []
                    for a in c.farmer.get("args", []):
                        args.append({
                            "key": a["name"].lstrip("-"),
                            "label": a.get("label") or a["name"].lstrip("-"),
                            "type": a["type"],
                            "choices": a.get("choices", []),
                            "labels": a.get("labels") or a.get("choices", []),
                            "value": cur.get(a["name"], a.get("default")),
                        })
                    items.append({"name": n, "running": bool(c.is_running), "args": args})
                if items:
                    sections.append({"title": title, "farmers": items})
            return sections

        return dc._qt(build)

    # ── phone app: Farmers screen (catalog, start with options, per-run results) ──
    @staticmethod
    def _af():
        """The running AutoFarmers module (it runs as __main__, so it can't be imported again)."""
        import sys

        return sys.modules.get("__main__")

    @staticmethod
    def _plain(html: str) -> str:
        import html as _html
        import re

        t = re.sub(r"<img[^>]*>", "", html or "")
        t = re.sub(r"<br\s*/?>|</p>", "\n", t, flags=re.I)
        t = re.sub(r"<[^>]+>", "", t)
        t = _html.unescape(t).replace("\xa0", " ")
        return "\n".join(line.strip() for line in t.splitlines() if line.strip())

    @staticmethod
    def _arg_options(a: dict) -> list:
        if a["type"] == "checkbox":
            return [False, True]
        if a["type"] == "dropdown":
            return list(a.get("choices", []))
        if a["type"] == "multiselect":
            ch = list(a.get("choices", []))
            return [[c for i, c in enumerate(ch) if m >> i & 1] for m in range(1 << len(ch))]
        return []

    def _catalog(self) -> dict:
        """Every farmer for the app's Farmers screen: group, picture, team text (every variant), all options."""
        import itertools

        dc, af = self._dc, self._af()

        def build():
            images, groups = set(), []
            for title, names in dc._farmer_sections(favorites=False):
                farmers = []
                for n in names:
                    c = dc._controllers.get(n)
                    if c is None:
                        continue
                    try:
                        cur = c.get_arg_values()
                    except Exception:
                        cur = {}
                    defaults = {}
                    args = []
                    for a in c.farmer.get("args", []):
                        d = a.get("default")
                        if a["type"] == "multiselect":
                            d = list(d or [])
                        elif a["type"] == "checkbox":
                            d = bool(d)
                        elif d is None:
                            d = ""
                        defaults[a["name"]] = d
                        args.append({
                            "key": a["name"].lstrip("-"),
                            "name": a["name"],
                            "label": a.get("label") or a["name"].lstrip("-"),
                            "type": a["type"],
                            "choices": a.get("choices", []),
                            "labels": a.get("labels") or a.get("choices", []),
                            "default": d,
                            "value": cur.get(a["name"], d),
                            "locked": a["name"] in self._LOCKED_ARGS,
                        })
                    # Requirements: the current text plus every variant of the options that change it
                    by_name = {a["name"]: a for a in c.farmer.get("args", [])}
                    dep = [x for x in af.farmer_display_args(n) if x in by_name]
                    texts, variants = [], []
                    for combo in itertools.product(*[self._arg_options(by_name[x]) for x in dep]) if dep else [()]:
                        vals = dict(defaults)
                        vals.update(zip(dep, combo))
                        html, img = af.farmer_display_for(n, vals)
                        item = self._plain(html)
                        if item not in texts:
                            texts.append(item)
                        if img:
                            images.add(img)
                        variants.append({"when": {x.lstrip("-"): v for x, v in zip(dep, combo)},
                                         "text": texts.index(item), "image": img})
                    cur_html, cur_img = af.farmer_display_for(n, {**defaults, **cur})
                    icon = af.FARMER_IMAGES.get(n)
                    if icon:
                        images.add(icon)
                    farmers.append({
                        "name": n,
                        "group": title,
                        "icon": icon,
                        "image": cur_img or icon,
                        "running": bool(c.is_running),
                        "paused": bool(getattr(c, "is_paused", False)),
                        "args": args,
                        "requirements": {
                            "html": cur_html,
                            "text": self._plain(cur_html),
                            "depends_on": [x.lstrip("-") for x in dep],
                            "texts": texts,
                            "variants": variants,
                        },
                    })
                if farmers:
                    groups.append({"title": title, "farmers": farmers})
            self._catalog_images = images
            return {"groups": groups, "running": dc._running(), "image_url": "/farmers/image?file="}

        return dc._qt(build)

    def _catalog_image(self, name: str):
        """(bytes, content type) of a farmer picture, only files the catalog lists."""
        allowed = getattr(self, "_catalog_images", None)
        if allowed is None:
            self._catalog()
            allowed = getattr(self, "_catalog_images", set())
        if name not in allowed:
            return None
        path = os.path.join(self._af()._GUI_IMAGES_DIR, name)
        ext = os.path.splitext(name)[1].lower()
        ctype = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
                 ".webp": "image/webp", ".svg": "image/svg+xml"}.get(ext, "application/octet-stream")
        try:
            with open(path, "rb") as fh:
                return fh.read(), ctype
        except OSError:
            return None

    # Options the app may show but never change (none right now; the invite wait is editable on request)
    _LOCKED_ARGS: set = set()

    @staticmethod
    def _check_options(farmer: dict, options: dict) -> tuple[dict, str | None]:
        """Options from the app (key with or without dashes) -> {--name: value}, or an error message."""
        by_key = {}
        for a in farmer.get("args", []):
            by_key[a["name"]] = a
            by_key[a["name"].lstrip("-")] = a
        out = {}
        if not isinstance(options, dict):
            return {}, "options must be an object"
        for k, v in options.items():
            a = by_key.get(str(k))
            if a is None:
                return {}, f"unknown option '{k}' for {farmer['name']}"
            t, ch, label = a["type"], a.get("choices", []), a.get("label") or a["name"]
            if t == "checkbox":
                if not isinstance(v, bool):
                    return {}, f"{label}: must be true or false"
            elif t == "dropdown":
                if v not in ch:
                    return {}, f"{label}: '{v}' is not one of {ch}"
            elif t == "multiselect":
                if not isinstance(v, list) or any(x not in ch for x in v):
                    return {}, f"{label}: must be a list from {ch}"
                v = [x for x in ch if x in v]
            else:  # text
                if isinstance(v, bool) or not isinstance(v, (str, int, float)):
                    return {}, f"{label}: must be text"
                v = str(v).strip()
                if len(v) > 200:
                    return {}, f"{label}: too long"
                if a["name"] == "--time-to-sleep":  # invite wait in seconds (9.3 = the join-bug sweet spot)
                    try:
                        if not 0 <= float(v.replace(",", ".")) <= 30:
                            raise ValueError
                        v = str(float(v.replace(",", ".")))
                    except ValueError:
                        return {}, f"{label}: seconds between 0 and 30, e.g. 9.3"
                if a["name"] in ("--clears", "--num-clears", "--rotations", "--extra-clears") and v and v.lower() != "inf":
                    try:
                        if int(v) < 0:
                            raise ValueError
                    except ValueError:
                        return {}, f"{label}: a whole number or 'inf'"
            if a["name"] in _RemoteWeb._LOCKED_ARGS:
                continue  # never changed from the phone: the farmer keeps the value set in the GUI
            out[a["name"]] = v
        return out, None

    def _start_farmer(self, data: dict) -> tuple[dict, int]:
        """POST /farmers/start {farmer, options, stop_running}. Options are checked before anything changes."""
        from PyQt5.QtCore import QTimer

        dc = self._dc
        name = str(data.get("farmer") or "")
        stop_running = bool(data.get("stop_running"))

        def run():
            c = dc._controllers.get(name)
            if c is None:
                return {"ok": False, "msg": f"No farmer called '{name}'."}, 404
            values, err = self._check_options(c.farmer, data.get("options") or {})
            if err:
                return {"ok": False, "msg": err}, 400
            running = dc._running()
            if running and not stop_running:
                return {"ok": False, "msg": f"{', '.join(running)} is running. Stop it first or send stop_running.",
                        "running": running}, 409
            for n in running:
                dc._controllers[n].stop()
            if running:
                QTimer.singleShot(2000, lambda: dc._start(name, values))
                return {"ok": True, "msg": f"Stopped {', '.join(running)}; starting {name} in 2 s.",
                        "stopped": running}, 200
            dc._start(name, values)
            return {"ok": True, "msg": f"Started {name}.", "stopped": []}, 200

        return dc._qt(run)

    # Bot settings the app may change: key -> (type, default, min, max, label)
    _BOT_SETTINGS = {
        "status_screenshot_minutes": (int, 60, 0, 1440, "Status picture every (minutes, 0 = off)"),
        "click_recheck": (bool, True, None, None, "Click again when a click didn't change the screen"),
        "go_home_on_stop": (bool, True, None, None, "Go back to the tavern when I press Stop"),
        "stuck_timeout_minutes": (int, 10, 1, 240, "Minutes without progress before it asks for help"),
        "game_ram_limit_gb": (float, 4.0, 1.0, 32.0, "Restart 7DS above this RAM (GB)"),
        "minutes_to_wait_before_login": (int, 30, 0, 1440, "Minutes to wait before logging back in"),
    }

    def _bot_settings(self) -> dict:
        items = []
        for key, (typ, default, lo, hi, label) in self._BOT_SETTINGS.items():
            try:
                value = typ(config.get(key, default))
            except (TypeError, ValueError):
                value = default
            items.append({"key": key, "type": typ.__name__, "label": label, "value": value, "min": lo, "max": hi})
        return {"settings": items}

    def _save_bot_settings(self, data: dict) -> tuple[dict, int]:
        from utilities.app_config import save_config_updates

        updates = {}
        for key, value in (data.get("settings") or {}).items() if isinstance(data, dict) else []:
            spec = self._BOT_SETTINGS.get(key)
            if spec is None:
                return {"ok": False, "msg": f"unknown setting '{key}'"}, 400
            typ, _, lo, hi, label = spec
            try:
                if typ is bool:
                    if not isinstance(value, bool):
                        raise ValueError
                else:
                    value = typ(value)
                    if (lo is not None and value < lo) or (hi is not None and value > hi):
                        raise ValueError
            except (TypeError, ValueError):
                return {"ok": False, "msg": f"{label}: must be {typ.__name__} between {lo} and {hi}"}, 400
            updates[key] = value
        if not updates:
            return {"ok": False, "msg": "nothing to save"}, 400
        try:
            save_config_updates(updates)
            config.reload()
        except Exception as exc:
            return {"ok": False, "msg": f"couldn't save: {exc!r}"}, 500
        return {"ok": True, "msg": "Saved. Farmers pick it up on their next start."}, 200

    def _runs(self) -> dict | None:
        """Per-run results of the running farmer for /info (newest last)."""
        dc = self._dc
        for n in dc._running():
            c = dc._controllers.get(n)
            if c is None or not hasattr(c, "get_runs"):
                continue
            items = c.get_runs()[-50:]
            done = [r["seconds"] for r in items]
            return {"farmer": n, "count": len(c.get_runs()), "items": items,
                    "avg_s": int(sum(done) / len(done)) if done else None}
        return None

    def _busy(self) -> list:
        """Farmers that are running and NOT paused (taps, drags and typing are allowed while every farmer is paused)."""
        dc = self._dc
        busy = []
        for n in dc._running():
            c = dc._controllers.get(n)
            if c is None or not getattr(c, "is_paused", False):
                busy.append(n)
        return busy

    def _info(self) -> dict:
        """Status card for the phone app: what runs, paused or not, rewards, version, last sync result."""
        import socket
        import subprocess

        dc = self._dc
        running = dc._running()
        paused = []
        for n in running:
            c = dc._controllers.get(n)
            if c is not None and getattr(c, "is_paused", False):
                paused.append(n)
        # Session stats of the running farmer (same numbers as the GUI's Clears / Info boxes)
        session = None
        for n in running:
            c = dc._controllers.get(n)
            if c is None:
                continue
            try:
                snap = c.get_status_snapshot()
                start = snap.session_start_time
                session = {
                    "farmer": n,
                    "uptime_s": int(time.monotonic() - start) if start is not None else 0,
                    "clears": int(snap.session_clears),
                    "max_clears": snap.session_max_clears,
                    "wins": int(snap.session_wins),
                    "losses": int(snap.session_losses),
                    "pots": int(snap.session_pots),
                    "last_clear": snap.last_clear_time.strftime("%H:%M:%S") if snap.last_clear_time else "",
                }
            except Exception:
                session = None
            break
        root = os.path.dirname(SCRIPTS_DIR)
        try:
            version = subprocess.run(["git", "log", "-1", "--format=%h %cd", "--date=format:%d.%m %H:%M"], cwd=root,
                                     capture_output=True, text=True, timeout=5,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip()
        except Exception:
            version = ""
        update = ""
        try:
            with open(os.path.join(SCRIPTS_DIR, "logs", "update.log"), encoding="utf-8") as fh:
                for line in fh:
                    if "] result: " in line:
                        update = line.strip()
        except OSError:
            pass
        # RAM: the game (7dsgc.exe, same reading as the RAM watch) and the whole laptop. Cached 10 s: the app asks
        # every few seconds and tasklist takes a moment.
        now = time.time()
        cache = getattr(self, "_ram_cache", None)
        if cache is None or now - cache[0] > 10:
            try:
                from utilities.ram_watch import game_ram_gb, limit_gb

                game_gb, lim = game_ram_gb(), limit_gb()
            except Exception:
                game_gb, lim = 0.0, 0.0
            sys_used = sys_total = 0.0
            try:
                import ctypes

                class _MS(ctypes.Structure):
                    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

                ms = _MS()
                ms.dwLength = ctypes.sizeof(_MS)
                if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
                    sys_total = ms.ullTotalPhys / 1024**3
                    sys_used = (ms.ullTotalPhys - ms.ullAvailPhys) / 1024**3
            except Exception:
                pass
            cache = (now, {"game_gb": round(game_gb, 2), "limit_gb": lim,
                           "laptop_used_gb": round(sys_used, 1), "laptop_total_gb": round(sys_total, 1)})
            self._ram_cache = cache
        return {
            "ram": cache[1],
            "owner": bool(config.get("owner_tools")),
            "owner_pin_set": _owner_pin_set(),
            "session": session,
            "runs": self._runs(),
            "machine": socket.gethostname(),
            "running": running,
            "paused": paused,
            "rewards": _demon_rewards_text().strip(),
            "version": version,
            "last_update": update,
            "updating": bool(getattr(dc, "_updating", False)),
        }

    def _command(self, text: str) -> str:
        import queue


        q = queue.Queue()
        self.run_text.emit(text, q)
        try:
            return q.get(timeout=20)
        except queue.Empty:
            return "No answer from the bot (busy?)."

    # ── web server (worker threads) ──
    def _serve(self):
        import json as _json
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from urllib.parse import parse_qs, urlparse

        web = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"  # keep the connection open between requests (much faster over Tailscale)

            def log_message(self, *a):  # keep the console quiet
                pass

            def _empty(self, code):
                self.send_response(code)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def _authed(self) -> bool:
                q = parse_qs(urlparse(self.path).query)
                import hmac

                given = self.headers.get("X-Key") or q.get("key", [""])[0]
                ok = hmac.compare_digest(given.encode(), web._key.encode())
                if not ok:
                    body = b"Wrong or missing key."
                    self.send_response(403)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                return ok

            def _json(self, obj, code=200):
                body = _json.dumps(obj).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if not self._authed():
                    return
                path = urlparse(self.path).path
                if path == "/":
                    body = _REMOTE_WEB_PAGE.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif path == "/frame":
                    data = web._frame()
                    if data is None:
                        self._empty(503)
                    else:
                        self.send_response(200)
                        self.send_header("Content-Type", "image/jpeg")
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("Content-Length", str(len(data)))
                        self.end_headers()
                        self.wfile.write(data)
                elif path == "/stream":
                    self.close_connection = True
                    try:  # tiny send queue: a slow phone gets fewer, fresh frames instead of a growing delay
                        import socket as _socket

                        self.connection.setsockopt(_socket.SOL_SOCKET, _socket.SO_SNDBUF, 64 * 1024)
                        self.connection.setsockopt(_socket.IPPROTO_TCP, _socket.TCP_NODELAY, 1)
                    except OSError:
                        pass
                    web._stream(self)
                elif path == "/status":
                    running = web._dc._running()
                    try:
                        fps = max(1, min(60, int(config.get("remote_web_fps") or 60)))
                    except (TypeError, ValueError):
                        fps = 60
                    self._json({"running": running, "fps": fps})
                elif path == "/logs":
                    try:
                        since = int(parse_qs(urlparse(self.path).query).get("since", ["0"])[0])
                    except ValueError:
                        since = 0
                    self._json(_LiveLog.since(since))
                elif path == "/farmers":
                    try:
                        self._json({"sections": web._farmers()})
                    except Exception as exc:
                        self._json({"error": repr(exc)}, 500)
                elif path == "/events":  # phone app: stuck alerts + hourly status pictures
                    from utilities.app_events import events_since

                    try:
                        since = int(parse_qs(urlparse(self.path).query).get("since", ["0"])[0])
                    except ValueError:
                        since = 0
                    self._json(events_since(since))
                elif path == "/event_image":
                    from utilities.app_events import image_path

                    img = image_path(parse_qs(urlparse(self.path).query).get("name", [""])[0])
                    if img is None:
                        self._empty(404)
                    else:
                        with open(img, "rb") as fh:
                            data = fh.read()
                        self.send_response(200)
                        self.send_header("Content-Type", "image/png" if img.endswith(".png") else "image/jpeg")
                        self.send_header("Content-Length", str(len(data)))
                        self.end_headers()
                        self.wfile.write(data)
                elif path == "/info":  # phone app: one call for the status card
                    self._json(web._info())
                elif path == "/bot_settings":
                    self._json(web._bot_settings())
                elif path == "/farmers/catalog":  # phone app: Farmers screen
                    self._json(web._catalog())
                elif path == "/farmers/image":
                    got = web._catalog_image(parse_qs(urlparse(self.path).query).get("file", [""])[0])
                    if got is None:
                        self._empty(404)
                    else:
                        body, ctype = got
                        self.send_response(200)
                        self.send_header("Content-Type", ctype)
                        self.send_header("Cache-Control", "max-age=86400")
                        self.send_header("Content-Length", str(len(body)))
                        self.end_headers()
                        self.wfile.write(body)
                else:
                    self._empty(404)

            def do_POST(self):
                if not self._authed():
                    return
                path = urlparse(self.path).path
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                    data = _json.loads(self.rfile.read(n) or b"{}")
                except Exception:
                    data = {}
                if path == "/tap":
                    self._json({"msg": web._tap(data)})
                elif path == "/drag":
                    self._json({"msg": web._drag(data)})
                elif path == "/mouse":
                    self._json({"msg": web._mouse(data)})
                elif path == "/key":
                    self._json({"msg": web._key_input(data)})
                elif path == "/cmd":
                    text = str(data.get("text", ""))
                    if text.strip().lower().startswith("!update"):
                        # Sync / update: owner's machine (owner_tools in config.yaml, not in git) + owner PIN
                        from utilities import owner_pin

                        ok, why = owner_pin.check(self.headers.get("X-Owner-Pin")) if config.get("owner_tools") \
                            else (False, "Only the owner can sync / update from the phone.")
                        if not ok:
                            self._json({"msg": why}, 403)
                            return
                    self._json({"msg": web._command(text)})
                elif path == "/bot_settings":
                    body, code = web._save_bot_settings(data)
                    self._json(body, code)
                elif path == "/farmers/start":
                    body, code = web._start_farmer(data if isinstance(data, dict) else {})
                    self._json(body, code)
                else:
                    self._empty(404)

        try:
            server = ThreadingHTTPServer(("0.0.0.0", self._port), Handler)
        except OSError as exc:
            _discord_log(f"remote web: cannot open port {self._port}: {exc!r}")
            return
        ip = self._tailscale_ip()
        link = f"http://{ip or '<laptop-tailscale-ip>'}:{self._port}/?key={self._key}"
        hidden = f"{self._key[:4]}…{self._key[-3:]}" if len(self._key) > 8 else "…"
        _discord_log(f"remote web: listening on port {self._port} (key {hidden})")  # never the full key in the log
        if self._dc._token and self._dc._channel and not os.path.exists(_RESUME_FILE):
            note = "" if ip else " (Tailscale isn't connected on the laptop, so put its Tailscale IP in the link)"
            self._dc.say_private(f"📱 Live control page: <{link}>{note}\nOnly open it on your own devices; the key in the link is the password.")
        server.serve_forever()

    def _stream(self, handler):
        import cv2

        from utilities.capture_window import capture_window

        # config.yaml: remote_web_fps (default 20) and remote_web_width (picture width sent to the phone, default 960)
        try:
            fps = max(1, min(60, int(config.get("remote_web_fps") or 60)))
        except (TypeError, ValueError):
            fps = 60
        try:
            max_width = max(320, int(config.get("remote_web_width") or 960))
        except (TypeError, ValueError):
            max_width = 960
        frame_time = 1.0 / fps

        handler.send_response(200)
        handler.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        try:
            while True:
                t0 = time.time()
                try:
                    shot, _ = capture_window()
                except Exception:
                    shot = None
                if shot is not None:
                    h, w = shot.shape[:2]
                    if w > max_width:  # smaller picture: faster to encode and to send over Tailscale
                        shot = cv2.resize(shot, (max_width, int(h * max_width / w)), interpolation=cv2.INTER_AREA)
                    ok, buf = cv2.imencode(".jpg", shot, [cv2.IMWRITE_JPEG_QUALITY, 65])
                    if ok:
                        data = buf.tobytes()
                        handler.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                            + str(len(data)).encode() + b"\r\n\r\n" + data + b"\r\n")
                        handler.wfile.flush()
                time.sleep(max(0.005, frame_time - (time.time() - t0)))
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass  # the phone closed the page

    def _tap(self, data: dict) -> str:
        from utilities.capture_window import capture_window
        from utilities.utilities import click_im

        running = self._busy()
        if running:
            return f"{', '.join(running)} is running. Pause or stop it first so taps don't fight the bot."
        g = self._geometry()
        if g is None:
            return "Can't see the game window."
        w, h, window_location = g
        try:
            if "fx" in data:  # tap position as a fraction of the picture (the phone picture may be scaled down)
                x, y = int(float(data["fx"]) * w), int(float(data["fy"]) * h)
            else:
                x, y = int(data["x"]), int(data["y"])
        except (KeyError, TypeError, ValueError):
            return "Bad tap."
        if not (0 <= x < w and 0 <= y < h):
            return "Tap was outside the game."
        click_im((x, y), window_location)
        return f"Tapped {x}, {y}"

    # ── fast path: one picture per request, cached window position, live mouse for drags ──
    def _grab(self):
        from utilities.capture_window import capture_window

        try:
            shot, loc = capture_window()
        except Exception:
            return None, None
        if shot is not None:
            h, w = shot.shape[:2]
            self._geom = (w, h, loc, time.time())
        return shot, loc

    def _geometry(self):
        g = self._geom
        if g is None or time.time() - g[3] > 2:
            shot, _ = self._grab()
            if shot is None:
                return None
            g = self._geom
        return g[0], g[1], g[2]

    def _frame(self) -> bytes | None:
        import cv2

        shot, _ = self._grab()
        if shot is None:
            return None
        try:
            max_width = max(320, int(config.get("remote_web_width") or 960))
        except (TypeError, ValueError):
            max_width = 960
        h, w = shot.shape[:2]
        if w > max_width:
            shot = cv2.resize(shot, (max_width, int(h * max_width / w)), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", shot, [cv2.IMWRITE_JPEG_QUALITY, 65])
        return buf.tobytes() if ok else None

    def _mouse(self, data: dict) -> str:
        """Live drag from the phone: down, move (many), up. The button is let go by itself after 3 s without news."""
        import win32api
        import win32con

        action = str(data.get("action", ""))
        if action != "up":
            running = self._busy()
            if running:
                return f"{', '.join(running)} is running. Pause or stop it first so drags don't fight the bot."
        g = self._geometry()
        if g is None:
            return "Can't see the game window."
        w, h, loc = g
        try:
            x = int(loc[0] + max(0.0, min(1.0, float(data["fx"]))) * (w - 1))
            y = int(loc[1] + max(0.0, min(1.0, float(data["fy"]))) * (h - 1))
        except (KeyError, TypeError, ValueError):
            return "Bad drag."
        with self._mouse_lock:
            win32api.SetCursorPos((x, y))
            if action == "down":
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0)
                self._held = time.time()
            elif action == "move":
                if self._held:
                    self._held = time.time()
            elif action == "up":
                if self._held:
                    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0)
                self._held = 0.0
            else:
                return "Bad drag."
        return "ok"

    def _snap_watch(self):
        """Helper for making button pictures: when logs/snap_request.txt appears, save the bot's exact view of the game
        to logs/snap.png (same size and colours the farmers see) and remove the request."""
        import cv2

        folder = os.path.join(SCRIPTS_DIR, "logs")
        request = os.path.join(folder, "snap_request.txt")
        while True:
            time.sleep(1)
            if not os.path.exists(request):
                continue
            try:
                shot, _ = self._grab()
                if shot is not None:
                    cv2.imwrite(os.path.join(folder, "snap.png"), shot)
            except Exception as exc:
                _discord_log(f"snap: {exc!r}")
            try:
                os.remove(request)
            except OSError:
                pass

    def _key_input(self, data: dict) -> str:
        """Phone keyboard: type text into the game (any letters, also č š ž) or press Enter / Backspace / Esc / Tab."""
        import ctypes
        from ctypes import wintypes

        from utilities.utilities import ensure_game_focused

        running = self._busy()
        if running:
            return f"{', '.join(running)} is running. Pause or stop it first so typing doesn't fight the bot."
        keys = {"enter": 0x0D, "backspace": 0x08, "esc": 0x1B, "tab": 0x09}
        text = str(data.get("text", ""))
        key = str(data.get("key", "")).lower()
        if key and key not in keys:
            return "Unknown key."
        if not text and not key:
            return "Nothing to type."

        class KEYBDINPUT(ctypes.Structure):
            _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                        ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

        class INPUT(ctypes.Structure):
            class _U(ctypes.Union):
                _fields_ = [("ki", KEYBDINPUT), ("pad", ctypes.c_byte * 32)]

            _anonymous_ = ("u",)
            _fields_ = [("type", wintypes.DWORD), ("u", _U)]

        def send(vk=0, scan=0, flags=0):
            inp = INPUT(type=1)  # keyboard
            inp.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
            ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

        KEYUP, UNICODE = 0x0002, 0x0004
        ensure_game_focused()
        if key:
            send(vk=keys[key])
            time.sleep(0.03)
            send(vk=keys[key], flags=KEYUP)
            return f"Pressed {key}."
        for ch in text[:300]:
            for unit in ch.encode("utf-16-le").hex(" ", 2).split():  # letters outside the BMP need two units
                code = int.from_bytes(bytes.fromhex(unit), "little")
                send(scan=code, flags=UNICODE)
                send(scan=code, flags=UNICODE | KEYUP)
            time.sleep(0.02)
        return f"Typed {len(text[:300])} character(s)."

    def _release_watchdog(self):
        while True:
            time.sleep(0.5)
            if self._held and time.time() - self._held > 3:
                try:
                    import win32api
                    import win32con

                    with self._mouse_lock:
                        if self._held:
                            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0)
                            self._held = 0.0
                except Exception:
                    self._held = 0.0

    def _drag(self, data: dict) -> str:
        """Hold the mouse at one spot, move it to another and let go (like dragging with the mouse)."""
        from utilities.capture_window import capture_window
        from utilities.utilities import drag_im

        running = self._busy()
        if running:
            return f"{', '.join(running)} is running. Pause or stop it first so drags don't fight the bot."
        shot, window_location = capture_window()
        if shot is None:
            return "Can't see the game window."
        h, w = shot.shape[:2]
        try:
            x1, y1 = int(float(data["fx1"]) * w), int(float(data["fy1"]) * h)
            x2, y2 = int(float(data["fx2"]) * w), int(float(data["fy2"]) * h)
            seconds = min(3.0, max(0.15, float(data.get("ms", 400)) / 1000))
        except (KeyError, TypeError, ValueError):
            return "Bad drag."
        clamp = lambda v, hi: max(0, min(hi - 1, v))
        x1, x2, y1, y2 = clamp(x1, w), clamp(x2, w), clamp(y1, h), clamp(y2, h)
        drag_im((x1, y1), (x2, y2), window_location, sleep_after_click=0.05, drag_duration=seconds)
        return f"Dragged {x1},{y1} → {x2},{y2}"


_REMOTE_WEB_PAGE = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
<title>7DS Live</title>
<style>
  body{margin:0;background:#111;color:#eee;font-family:system-ui,sans-serif;display:flex;flex-direction:column;align-items:center}
  #bar{position:sticky;top:0;width:100%;display:flex;flex-wrap:wrap;gap:6px;justify-content:center;padding:8px;background:#1b1b1b;box-sizing:border-box;z-index:2}
  button{background:#2c2c2c;color:#eee;border:1px solid #444;border-radius:8px;padding:9px 12px;font-size:15px}
  button.on{background:#b3261e;border-color:#e46962}
  #status{width:100%;text-align:center;font-size:13px;padding:4px;color:#aaa}
  #wrap{position:relative;max-width:100vw}
  #live{display:block;max-width:100vw;max-height:calc(100vh - 110px);touch-action:manipulation}
  #dot{position:absolute;width:26px;height:26px;margin:-13px 0 0 -13px;border:3px solid #ff4d4d;border-radius:50%;pointer-events:none;display:none}
  #cmdrow{width:100%;display:flex;gap:6px;padding:0 8px 6px;box-sizing:border-box}
  #cmdin{flex:1;min-width:0;background:#222;color:#eee;border:1px solid #444;border-radius:8px;padding:9px 10px;font-size:15px}
  #out{display:none;position:relative;width:calc(100% - 16px);box-sizing:border-box;margin:0 8px 6px;background:#1e1e1e;border:1px solid #333;border-radius:8px;padding:10px 34px 10px 12px;white-space:pre-wrap;font-size:14px;max-height:40vh;overflow-y:auto}
  #outx{position:absolute;top:4px;right:4px;padding:2px 8px;font-size:14px}
  #demonbox{display:none;position:fixed;inset:0;background:rgba(0,0,0,.7);z-index:5;align-items:center;justify-content:center}
  #demonpanel{background:#1e1e1e;border:1px solid #444;border-radius:12px;padding:14px;width:min(92vw,380px);box-sizing:border-box}
  #demonpanel h3{margin:0 0 10px;font-size:17px}
  .grid{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-bottom:12px}
  .row{display:flex;gap:6px;margin-bottom:12px}
  .row button{flex:1}
  .small{font-size:13px;color:#aaa;margin:0 0 6px}
  #farmbox{display:none;position:fixed;inset:0;background:rgba(0,0,0,.7);z-index:6;align-items:center;justify-content:center}
  #farmpanel{background:#1e1e1e;border:1px solid #444;border-radius:12px;padding:14px;width:min(94vw,420px);max-height:86vh;overflow-y:auto;box-sizing:border-box}
  #farmpanel h3{margin:0 0 10px;font-size:17px}
  #farmpanel h4{margin:12px 0 6px;font-size:13px;color:#aaa;font-weight:600}
  .wrapbtns{display:flex;flex-wrap:wrap;gap:6px}
  .farmtxt{width:100%;box-sizing:border-box;background:#222;color:#eee;border:1px solid #444;border-radius:8px;padding:9px 10px;font-size:15px}
  #logbox{display:none;width:calc(100% - 16px);box-sizing:border-box;margin:0 8px 6px;background:#0b0b0b;border:1px solid #333;border-radius:8px}
  #loghead{display:flex;gap:6px;padding:6px;border-bottom:1px solid #333;align-items:center}
  #loghead span{flex:1;font-size:13px;color:#aaa}
  #loghead button{padding:4px 10px;font-size:13px}
  #logtext{height:38vh;overflow-y:auto;font:12px/1.35 ui-monospace,Consolas,monospace;padding:6px 8px;white-space:pre-wrap;word-break:break-word}
  #logtext .err{color:#ff6b6b} #logtext .warn{color:#ffcc66} #logtext .fs{color:#7fd1ff} #logtext .ok{color:#8be28b}
  #toast{position:fixed;bottom:18px;left:50%;transform:translateX(-50%);background:#333;padding:10px 14px;border-radius:10px;display:none;max-width:90vw;white-space:pre-wrap;font-size:14px}
</style></head><body>
<div id="bar">
  <button id="tapbtn" onclick="toggleTap()">👆 Taps: off</button>
  <button onclick="cmd('!status')">Status</button>
  <button onclick="cmd('!pause')">Pause</button>
  <button onclick="cmd('!resume')">Resume</button>
  <button onclick="if(confirm('Stop the farmer?'))cmd('!stop')">Stop</button>
  <button onclick="if(confirm('Restart the farmer with the same options?'))cmd('!restartfarmer')">↻ Restart farmer</button>
  <button onclick="updateRestart()">🔄 Update &amp; restart</button>
  <button onclick="openFarmers()">▶ Farmers…</button>
  <button onclick="openDemons()">😈 Demons…</button>
  <button id="kbbtn" onclick="toggleKb()">⌨ Keyboard</button>
  <button id="logbtn" onclick="toggleLogs()">📜 Logs</button>
</div>
<div id="status">connecting…</div>
<div id="cmdrow">
  <input id="cmdin" placeholder="Any Discord command: !help, !list, !start …" autocomplete="off" autocapitalize="off">
  <button onclick="sendBox()">Send</button>
  <button onclick="cmd('!help')">?</button>
</div>
<div id="kbrow" style="display:none;width:100%;padding:0 8px 6px;box-sizing:border-box">
  <div style="display:flex;gap:6px;margin-bottom:6px">
    <input id="kbin" placeholder="Text to type in the game" autocomplete="off" style="flex:1;min-width:0;background:#222;color:#eee;border:1px solid #444;border-radius:8px;padding:9px 10px;font-size:15px">
    <button onclick="typeText()">Type</button>
  </div>
  <div style="display:flex;gap:6px">
    <button onclick="pressKey('enter')">⏎ Enter</button>
    <button onclick="pressKey('backspace')">⌫</button>
    <button onclick="pressKey('esc')">Esc</button>
    <button onclick="pressKey('tab')">Tab</button>
  </div>
</div>
<div id="out"><button id="outx" onclick="document.getElementById('out').style.display='none'">✕</button><span id="outtext"></span></div>
<div id="logbox"><div id="loghead"><span id="loginfo">Logs</span>
  <button onclick="copyLogs()">Copy</button><button onclick="logEnd()">⤓ End</button></div>
  <div id="logtext"></div></div>
<div id="wrap"><img id="live" alt="live game"><div id="dot"></div></div>
<div id="toast"></div>
<div id="farmbox"><div id="farmpanel"></div></div>
<div id="demonbox"><div id="demonpanel">
  <h3>Demon Farmer</h3>
  <p class="small">Demons to farm (tap to pick)</p>
  <div class="grid" id="demongrid"></div>
  <p class="small">Indura difficulty</p>
  <div class="row" id="diffrow"></div>
  <div class="row">
    <button onclick="closeDemons()">Cancel</button>
    <button class="on" onclick="startDemons()">▶ Start</button>
  </div>
</div></div>
<script>
const key = new URLSearchParams(location.search).get('key') || '';
const q = 'key=' + encodeURIComponent(key);
const img = document.getElementById('live');
let taps = false;
let fpsCap = 20, frameUrl = null;
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function frameLoop(){
  // Ask for the next picture only when the last one has arrived: nothing piles up, so what you see is current.
  while (true) {
    if (document.hidden) { await sleep(500); continue; }
    const t0 = performance.now();
    try {
      const r = await fetch('/frame?' + q + '&t=' + Date.now(), { cache: 'no-store' });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      const url = URL.createObjectURL(await r.blob());
      await new Promise(res => { img.onload = res; img.onerror = res; img.src = url; });
      if (frameUrl) URL.revokeObjectURL(frameUrl);
      frameUrl = url;
    } catch (e) { await sleep(1500); continue; }
    const wait = 1000 / fpsCap - (performance.now() - t0);
    if (wait > 0) await sleep(wait);
  }
}
frameLoop();
function toast(t){ const el=document.getElementById('toast'); el.textContent=t; el.style.display='block'; clearTimeout(el._h); el._h=setTimeout(()=>el.style.display='none', 4000); }
function toggleTap(){ taps=!taps; const b=document.getElementById('tapbtn'); b.textContent='👆 Taps: '+(taps?'ON':'off'); b.classList.toggle('on',taps);
  img.style.touchAction = taps ? 'none' : 'manipulation'; }
async function post(path, body){ const r = await fetch(path+'?'+q,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}); return (await r.json()).msg; }
function show(t){ t = t.replace(/[*`]/g,''); if(t.length < 70 && t.indexOf(String.fromCharCode(10)) < 0){ toast(t); return; }
  document.getElementById('outtext').textContent = t; const o = document.getElementById('out'); o.style.display = 'block'; o.scrollTop = 0; }
async function cmd(text){ toast('…'); try{ show(await post('/cmd',{text})); }catch(e){ toast('Failed: '+e); } refresh(); }
function sendBox(){ const el = document.getElementById('cmdin'); const t = el.value.trim(); if(!t) return; el.value = ''; cmd(t); }
document.getElementById('cmdin').addEventListener('keydown', ev => { if(ev.key === 'Enter') sendBox(); });
const DEMONS = ['indura','og','bell','red','gray','crimson'], DIFFS = ['extreme','hell','chaos'];
let pickDemons = ['indura'], pickDiff = 'chaos';
try { const saved = JSON.parse(localStorage.getItem('demonPick') || 'null'); if (saved) { pickDemons = saved.demons; pickDiff = saved.diff; } } catch(e) {}
function drawDemons(){
  const g = document.getElementById('demongrid'); g.innerHTML = '';
  for (const d of DEMONS) { const b = document.createElement('button'); b.textContent = d; b.classList.toggle('on', pickDemons.includes(d));
    b.onclick = () => { pickDemons = pickDemons.includes(d) ? pickDemons.filter(x => x !== d) : pickDemons.concat([d]); drawDemons(); }; g.appendChild(b); }
  const r = document.getElementById('diffrow'); r.innerHTML = '';
  for (const d of DIFFS) { const b = document.createElement('button'); b.textContent = d; b.classList.toggle('on', pickDiff === d);
    b.onclick = () => { pickDiff = d; drawDemons(); }; r.appendChild(b); }
}
function openDemons(){ drawDemons(); document.getElementById('demonbox').style.display = 'flex'; }
function closeDemons(){ document.getElementById('demonbox').style.display = 'none'; }
function startDemons(){
  if (!pickDemons.length) { toast('Pick at least one demon'); return; }
  const ordered = DEMONS.filter(d => pickDemons.includes(d));
  try { localStorage.setItem('demonPick', JSON.stringify({demons: ordered, diff: pickDiff})); } catch(e) {}
  closeDemons();
  cmd('!start demon diff=' + pickDiff + ' demons=' + ordered.join(','));
}
let farmData = null, farmPick = null, farmVals = {};
function farmClose(){ document.getElementById('farmbox').style.display = 'none'; }
function el(tag, text, cls){ const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; }
async function openFarmers(){
  const box = document.getElementById('farmbox'), panel = document.getElementById('farmpanel');
  panel.innerHTML = ''; panel.appendChild(el('h3', 'Loading farmers…')); box.style.display = 'flex';
  try {
    const r = await (await fetch('/farmers?' + q)).json();
    if (r.error) throw r.error;
    farmData = r.sections; drawFarmList();
  } catch (e) { panel.innerHTML = ''; panel.appendChild(el('h3', 'Could not load farmers: ' + e));
    const b = el('button', 'Close'); b.onclick = farmClose; panel.appendChild(b); }
}
function drawFarmList(){
  const panel = document.getElementById('farmpanel'); panel.innerHTML = '';
  panel.appendChild(el('h3', 'Start a farmer'));
  for (const sec of farmData) {
    panel.appendChild(el('h4', sec.title));
    const w = el('div', undefined, 'wrapbtns');
    for (const f of sec.farmers) {
      const b = el('button', (f.running ? '🟢 ' : '') + f.name);
      b.onclick = () => openFarmer(f); w.appendChild(b);
    }
    panel.appendChild(w);
  }
  const close = el('button', 'Close'); close.style.marginTop = '14px'; close.onclick = farmClose; panel.appendChild(close);
}
function openFarmer(f){
  farmPick = f; farmVals = {};
  for (const a of f.args) farmVals[a.key] = Array.isArray(a.value) ? a.value.slice() : a.value;
  drawFarmer();
}
function drawFarmer(){
  const f = farmPick, panel = document.getElementById('farmpanel'); panel.innerHTML = '';
  panel.appendChild(el('h3', f.name + (f.running ? ' (running)' : '')));
  if (!f.args.length) panel.appendChild(el('p', 'No options, just start it.', 'small'));
  for (const a of f.args) {
    panel.appendChild(el('h4', a.label));
    const v = farmVals[a.key];
    if (a.type === 'dropdown') {
      const w = el('div', undefined, 'wrapbtns');
      a.choices.forEach((c, i) => { const b = el('button', a.labels[i] || c); b.classList.toggle('on', v === c);
        b.onclick = () => { farmVals[a.key] = c; drawFarmer(); }; w.appendChild(b); });
      panel.appendChild(w);
    } else if (a.type === 'checkbox') {
      const b = el('button', v ? 'ON' : 'off'); b.classList.toggle('on', !!v);
      b.onclick = () => { farmVals[a.key] = !v; drawFarmer(); }; panel.appendChild(b);
    } else if (a.type === 'multiselect') {
      const w = el('div', undefined, 'wrapbtns'), list = Array.isArray(v) ? v : [];
      a.choices.forEach((c, i) => { const b = el('button', a.labels[i] || c); b.classList.toggle('on', list.includes(c));
        b.onclick = () => { farmVals[a.key] = list.includes(c) ? list.filter(x => x !== c) : list.concat([c]); drawFarmer(); }; w.appendChild(b); });
      panel.appendChild(w);
    } else {
      const inp = el('input', undefined, 'farmtxt'); inp.value = v == null ? '' : String(v);
      inp.oninput = () => { farmVals[a.key] = inp.value; }; panel.appendChild(inp);
    }
  }
  const row = el('div', undefined, 'row'); row.style.marginTop = '14px';
  const back = el('button', '◀ Back'); back.onclick = drawFarmList;
  const go = el('button', '▶ Start'); go.className = 'on'; go.onclick = startPicked;
  row.append(back, go); panel.appendChild(row);
}
function startPicked(){
  const f = farmPick, parts = ['!start', f.name];
  for (const a of f.args) {
    const v = farmVals[a.key];
    if (a.type === 'checkbox') parts.push(a.key + '=' + (v ? 'on' : 'off'));
    else if (a.type === 'multiselect') {
      const list = a.choices.filter(c => (v || []).includes(c));
      if (!list.length) { toast(a.label + ': pick at least one'); return; }
      parts.push(a.key + '=' + list.join(','));
    } else if (v !== undefined && v !== null && String(v).trim() !== '') parts.push(a.key + '=' + String(v).trim());
  }
  farmClose();
  cmd(parts.join(' '));
}
function toggleKb(){ const r = document.getElementById('kbrow'), on = r.style.display === 'none';
  r.style.display = on ? 'block' : 'none'; document.getElementById('kbbtn').classList.toggle('on', on);
  if (on) document.getElementById('kbin').focus(); }
async function typeText(){ const el = document.getElementById('kbin'); const t = el.value; if (!t) return;
  el.value = ''; try { toast(await post('/key', {text: t})); } catch (e) { toast('Failed: ' + e); } }
async function pressKey(k){ try { toast(await post('/key', {key: k})); } catch (e) { toast('Failed: ' + e); } }
document.getElementById('kbin').addEventListener('keydown', ev => { if (ev.key === 'Enter') { ev.preventDefault(); typeText(); } });
function startFarmer(){ const t = prompt('Start which farmer? e.g. demon, gold, bird dailies=off'); if(t) cmd('!start '+t); }
img.draggable = false;
let press = null;
function spot(ev){ const r = img.getBoundingClientRect();
  return { fx: Math.min(1, Math.max(0, (ev.clientX - r.left) / r.width)), fy: Math.min(1, Math.max(0, (ev.clientY - r.top) / r.height)),
           px: ev.clientX - r.left, py: ev.clientY - r.top, x: Math.round((ev.clientX - r.left) * img.naturalWidth / r.width),
           y: Math.round((ev.clientY - r.top) * img.naturalHeight / r.height) }; }
function showDot(p){ const d = document.getElementById('dot'); d.style.left = p.px + 'px'; d.style.top = p.py + 'px'; d.style.display = 'block'; }
let chain = Promise.resolve(), moveQueued = false, latest = null;
function send(path, body){ chain = chain.then(() => post(path, body)).catch(e => toast('Failed: ' + e)); return chain; }
function sendMove(p){ latest = p; if (moveQueued) return; moveQueued = true;
  chain = chain.then(() => { moveQueued = false; return post('/mouse', { action: 'move', fx: latest.fx, fy: latest.fy }); }).catch(() => {}); }
img.addEventListener('pointerdown', ev => {
  if (!taps) { toast('Turn Taps on first'); return; }
  ev.preventDefault(); img.setPointerCapture(ev.pointerId);
  press = { start: spot(ev), last: spot(ev), dragging: false }; showDot(press.start);
});
img.addEventListener('pointermove', ev => {
  if (!press) return;
  press.last = spot(ev); showDot(press.last);
  if (!press.dragging && Math.hypot(press.last.px - press.start.px, press.last.py - press.start.py) >= 12) {
    press.dragging = true;
    send('/mouse', { action: 'down', fx: press.start.fx, fy: press.start.fy }).then(m => { if (m && m !== 'ok') toast(m); });
  }
  if (press.dragging) sendMove(press.last);
});
function endPress(ev, cancelled){
  if (!press) return;
  const p = press; press = null;
  if (ev && !cancelled) p.last = spot(ev);
  setTimeout(() => document.getElementById('dot').style.display = 'none', 400);
  if (p.dragging) { send('/mouse', { action: 'up', fx: p.last.fx, fy: p.last.fy }); return; }
  if (!cancelled) send('/tap', { x: p.start.x, y: p.start.y, fx: p.start.fx, fy: p.start.fy }).then(m => { if (m) toast(m); });
}
img.addEventListener('pointerup', ev => endPress(ev, false));
img.addEventListener('pointercancel', ev => endPress(ev, true));
let updating = 0, updateWentDown = false;
async function updateRestart(){
  if (!confirm('Sync from GitHub, restart AutoFarmers and resume the same farmer?')) return;
  await cmd('!update'); updating = Date.now(); updateWentDown = false;
}
async function refresh(){
  try{ const s = await (await fetch('/status?'+q)).json();
       if (s.fps) fpsCap = s.fps;
       if (updating && updateWentDown) { updating = 0; toast('Back up - reloading'); setTimeout(() => location.reload(), 800); return; }
       if (updating && Date.now() - updating > 5*60*1000) updating = 0;
       document.getElementById('status').textContent = s.running.length ? '🟢 Running: '+s.running.join(', ') : '⚪ Nothing running (taps allowed)'; }
  catch(e){
    if (updating) { updateWentDown = true; document.getElementById('status').textContent='🔄 Updating… this page reloads when AutoFarmers is back'; setTimeout(refresh, 2000); return; }
    document.getElementById('status').textContent='❌ laptop not reachable'; }
}
refresh(); setInterval(refresh, 5000);
let logsOn = false, logLast = 0, logRows = new Map(), logTimer = null;
function logClass(t){ const u = t.toUpperCase();
  if (u.includes('ERROR') || u.includes('TRACEBACK') || u.includes('EXCEPTION')) return 'err';
  if (u.includes('WARN') || u.includes('STUCK') || u.includes('NO EFFECT')) return 'warn';
  if (u.includes('[FAILSAFE]')) return 'fs';
  if (u.includes('VICTORY') || u.includes('CLEARED') || u.includes('[REWARDS]')) return 'ok';
  return ''; }
async function pollLogs(){
  if (!logsOn) return;
  try {
    const r = await (await fetch('/logs?' + q + '&since=' + logLast, { cache: 'no-store' })).json();
    const box = document.getElementById('logtext');
    const atEnd = box.scrollHeight - box.scrollTop - box.clientHeight < 30;
    if (r.full) { box.innerHTML = ''; logRows.clear(); }
    for (const [id, text] of r.lines) {
      // a folded repeat comes back with a new id: replace the old last line instead of adding one
      const last = box.lastElementChild;
      if (!r.full && last && last.dataset.base && last.dataset.base === text.replace(/^\\S+ /,'').replace(/\\s+\\(x\\d+\\)$/,'').replace(/\\d+(\\.\\d+)?/g,'#')) { last.textContent = text; continue; }
      const d = document.createElement('div'); d.textContent = text; d.className = logClass(text);
      d.dataset.base = text.replace(/^\\S+ /,'').replace(/\\s+\\(x\\d+\\)$/,'').replace(/\\d+(\\.\\d+)?/g,'#');
      box.appendChild(d);
    }
    while (box.childElementCount > 500) box.removeChild(box.firstElementChild);
    logLast = r.last;
    document.getElementById('loginfo').textContent = 'Logs (' + box.childElementCount + ' lines, live)';
    if (atEnd || r.full) box.scrollTop = box.scrollHeight;
  } catch (e) { document.getElementById('loginfo').textContent = 'Logs: laptop not reachable'; }
  logTimer = setTimeout(pollLogs, 2000);
}
function toggleLogs(){ logsOn = !logsOn; document.getElementById('logbox').style.display = logsOn ? 'block' : 'none';
  document.getElementById('logbtn').classList.toggle('on', logsOn);
  clearTimeout(logTimer); if (logsOn) { logLast = 0; pollLogs(); } }
function logEnd(){ const b = document.getElementById('logtext'); b.scrollTop = b.scrollHeight; }
async function copyLogs(){ const t = Array.from(document.getElementById('logtext').children).map(d => d.textContent).join(String.fromCharCode(10));
  try { await navigator.clipboard.writeText(t); toast('Logs copied'); }
  catch (e) { const ta = document.createElement('textarea'); ta.value = t; document.body.appendChild(ta); ta.select(); document.execCommand('copy'); ta.remove(); toast('Logs copied'); } }
</script></body></html>
"""
