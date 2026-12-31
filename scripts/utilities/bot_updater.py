"""Updates for BeastFarmers, straight from the main branch of its public GitHub repo.

- VERSION.txt there says what the newest version is, WHATS_NEW.md what changed. Raising VERSION.txt offers the update.
- The installed version is in VERSION.txt, next to the scripts folder. No file = older than every version.
- An update never changes an existing file in scripts/config and never touches scripts/logs.
- If a file can't be replaced, everything already replaced is put back.
"""

from __future__ import annotations

import datetime
import hashlib
import os
import re
import shutil
import tempfile
import urllib.error
import urllib.request
import zipfile

REPO = "wuwani664-dev/BeastFarmers"
RAW_URL = f"https://raw.githubusercontent.com/{REPO}/main/"
ZIP_URL = f"https://codeload.github.com/{REPO}/zip/refs/heads/main"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # holds scripts/
SKIP = ("scripts/logs/", ".git/")  # never written by an update
ADD_ONLY = ("scripts/config/",)  # new files are added, existing ones are left alone
MAX_ZIP = 2 * 1024 ** 3


class UpdateError(Exception):
    """The message can be shown to the user as it is. broken = the old version couldn't be fully put back."""

    broken = False


def _log(base: str, text: str) -> None:
    try:
        os.makedirs(os.path.join(base, "scripts", "logs"), exist_ok=True)
        with open(os.path.join(base, "scripts", "logs", "update.log"), "a", encoding="utf-8") as fh:
            fh.write(f"[{datetime.datetime.now():%Y-%m-%d %H:%M:%S}] {text}\n")
    except OSError:
        pass


def version_tuple(v: str) -> tuple:
    nums = [int(n) for n in re.findall(r"\d+", v or "")][:4]
    return tuple(nums + [0] * (4 - len(nums)))


def local_version(base: str = BASE_DIR) -> str:
    try:
        with open(os.path.join(base, "VERSION.txt"), encoding="utf-8-sig") as fh:
            return fh.read().strip() or "0.0.0"
    except OSError:
        return "0.0.0"


def _read(name: str) -> str:
    req = urllib.request.Request(RAW_URL + name, headers={"Cache-Control": "no-cache"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read(1 << 20).decode("utf-8-sig")
    except urllib.error.HTTPError as e:
        raise UpdateError(f"GitHub had a problem ({e.code}). Try again later.") from e
    except (OSError, ValueError) as e:
        raise UpdateError("Couldn't reach GitHub. Check the internet connection.") from e


def notes_since(text: str, current: str) -> str:
    """The "## 1.0.6" sections of WHATS_NEW.md that are newer than the installed version."""
    parts = re.split(r"^## +(\S+).*$", text.replace("\r", ""), flags=re.M)
    new = [(v, body.strip()) for v, body in zip(parts[1::2], parts[2::2]) if version_tuple(v) > version_tuple(current)]
    return "\n\n".join(f"{v}\n{body}" if len(new) > 1 else body for v, body in new)


def check(base: str = BASE_DIR) -> dict:
    """{'available', 'current', 'version', 'notes'}. Run it off the GUI thread."""
    version, current = _read("VERSION.txt").strip(), local_version(base)
    available = version_tuple(version) > version_tuple(current)
    notes = ""
    if available:
        try:
            notes = notes_since(_read("WHATS_NEW.md"), current)
        except UpdateError:
            pass  # the update works without them
    return {"available": available, "current": current, "version": version, "notes": notes}


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _download(url: str, dest: str, progress=None) -> None:
    if not url.startswith("https://"):
        raise UpdateError("The download link isn't safe.")
    try:
        with urllib.request.urlopen(url, timeout=60) as resp, open(dest, "wb") as out:
            total, done = int(resp.headers.get("Content-Length") or 0), 0
            while chunk := resp.read(1 << 18):
                done += len(chunk)
                if done > MAX_ZIP:
                    raise UpdateError("The download is too big.")
                out.write(chunk)
                if progress and total:
                    progress(done * 100 // total)
    except OSError as e:
        raise UpdateError("The download stopped. Nothing was changed, try again.") from e


def _unpack(zip_path: str, folder: str) -> str:
    try:
        with zipfile.ZipFile(zip_path) as zf:
            root = os.path.realpath(folder)
            for name in zf.namelist():
                target = os.path.realpath(os.path.join(folder, name))
                if target != root and not target.startswith(root + os.sep):
                    raise UpdateError("The update has an unsafe file path.")
            zf.extractall(folder)  # checks every file's checksum too
    except (zipfile.BadZipFile, EOFError) as e:
        raise UpdateError("The download was damaged. Nothing was changed, try again.") from e
    entries = os.listdir(folder)
    if len(entries) == 1 and os.path.isdir(os.path.join(folder, entries[0])):
        folder = os.path.join(folder, entries[0])
    if not os.path.isfile(os.path.join(folder, "scripts", "BeastFarmers.py")):
        raise UpdateError("The update doesn't look like the bot.")
    return folder


def apply_folder(src_root: str, base: str = BASE_DIR) -> int:
    """Copies the new version over the bot. All or nothing. Returns how many files changed."""
    todo = []
    for root, dirs, files in os.walk(src_root):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        rel_root = os.path.relpath(root, src_root)
        for name in files:
            rel = os.path.normpath(os.path.join(rel_root, name))
            where = rel.replace(os.sep, "/").lower()
            if where.startswith(SKIP):
                continue
            dst = os.path.join(base, rel)
            if os.path.exists(dst):
                if where.startswith(ADD_ONLY) or _sha256(dst) == _sha256(os.path.join(root, name)):
                    continue
            todo.append(rel)
    todo.sort(key=lambda rel: rel == "VERSION.txt")  # last, so a cut-off update is offered again
    with tempfile.TemporaryDirectory(prefix="bf_backup_") as backup:
        done = []
        try:
            for rel in todo:
                dst = os.path.join(base, rel)
                existed = os.path.exists(dst)
                if existed:
                    os.makedirs(os.path.dirname(os.path.join(backup, rel)), exist_ok=True)
                    shutil.copy2(dst, os.path.join(backup, rel))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                part = dst + ".new"
                try:
                    shutil.copy2(os.path.join(src_root, rel), part)
                    os.replace(part, dst)
                finally:
                    if os.path.exists(part):
                        os.remove(part)
                done.append((rel, existed))
        except OSError as e:
            stuck = []
            for prev, existed in reversed(done):
                try:
                    if existed:
                        shutil.copy2(os.path.join(backup, prev), os.path.join(base, prev))
                    else:
                        os.remove(os.path.join(base, prev))
                except OSError:
                    stuck.append(prev)
            _log(base, f"FAILED at {rel}: {e!r}; put back {len(done) - len(stuck)}, not put back: {stuck}")
            if stuck:
                err = UpdateError("The update failed halfway and the old version couldn't be fully put back. Close "
                                  "everything that uses the bot folder, restart BeastFarmers and update again.")
                err.broken = True
                raise err from e
            raise UpdateError(f"{rel} is in use, so the old version was kept. Stop all farmers and try again.") from e
    return len(todo)


def download(folder: str, base: str = BASE_DIR, progress=None) -> dict | None:
    """Gets the newest version ready in `folder` (farmers can keep running). None = already up to date."""
    zip_path, unpacked = os.path.join(folder, "update.zip"), os.path.join(folder, "new")
    try:
        _download(ZIP_URL, zip_path, progress)
        os.mkdir(unpacked)
        src = _unpack(zip_path, unpacked)
    except OSError as e:
        raise UpdateError("Not enough room, or the temp folder can't be written to. Nothing was changed.") from e
    version = local_version(src)  # what is really in the zip
    if version_tuple(version) <= version_tuple(local_version(base)):
        return None
    return {"version": version, "src": src}


def install(ready: dict, base: str = BASE_DIR) -> dict:
    """Puts a downloaded version in place. Stop the farmers first and restart BeastFarmers afterwards."""
    req, current = os.path.join(base, "requirements.txt"), local_version(base)
    before = _sha256(req) if os.path.exists(req) else ""
    changed = apply_folder(ready["src"], base)
    _log(base, f"{current} -> {ready['version']}: {changed} files changed")
    return {"version": ready["version"], "changed": changed,
            "requirements": os.path.exists(req) and _sha256(req) != before}
