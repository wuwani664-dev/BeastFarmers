"""Update check and one-click update button (see utilities/bot_updater.py)."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from PyQt5.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import QApplication, QMessageBox, QPushButton

from utilities import bot_updater

CHECK_EVERY_MS = 10 * 60 * 1000


class BotUpdates(QObject):
    message = pyqtSignal(str)  # shown on the About page
    _finished = pyqtSignal(object, object, object)  # (what to call, result, error) from a worker thread
    _percent = pyqtSignal(int)

    def __init__(self, window, button_style: str, resume_file: str, restart):
        super().__init__(window)
        self._window, self._resume_file, self._restart = window, resume_file, restart
        self._found: dict | None = None
        self._busy = False
        self._tmp = ""
        self._stopped: list[dict] = []
        self.button = QPushButton("UPDATE")
        self.button.setStyleSheet(button_style)
        self.button.setCursor(Qt.PointingHandCursor)
        self.button.setVisible(False)
        self.button.clicked.connect(self.clicked)
        self._finished.connect(lambda then, result, error: then(result, error))
        self._percent.connect(lambda n: self._say(f"Downloading {n}%"))
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.check)

    def start(self) -> None:
        self._timer.start(CHECK_EVERY_MS)
        self.check()

    def _run(self, work, then, daemon: bool = True) -> None:
        def job():
            result = error = None
            try:
                result = work()
            except bot_updater.UpdateError as exc:
                error = exc
            except Exception as exc:
                error = bot_updater.UpdateError(f"Unexpected problem: {exc!r}")
            try:
                self._finished.emit(then, result, error)
            except RuntimeError:  # the window was closed meanwhile
                pass

        self._busy = True
        threading.Thread(target=job, daemon=daemon, name="bot_update").start()

    def _say(self, text: str) -> None:
        self.message.emit(text)
        self.button.setText(text)

    # ── check ──
    def check(self, asked: bool = False) -> None:
        if not self._busy:
            self._run(bot_updater.check, lambda found, error: self._checked(found, error, asked))

    def _checked(self, found, error, asked: bool) -> None:
        self._busy = False
        if error:
            if asked:
                QMessageBox.warning(self._window, "Update", str(error))
            return  # a failed background check stays quiet and keeps what was found before
        self._found = found if found["available"] else None
        self.button.setText(f"UPDATE TO {found['version']}")
        self.button.setVisible(self._found is not None)
        if asked and self._found:
            self.clicked()
        elif asked:
            QMessageBox.information(self._window, "Update", "You have the newest version.")

    # ── update ──
    def clicked(self) -> None:
        if self._busy:
            return
        if not self._found:
            self.check(asked=True)
            return
        text = (f"Update to version {self._found['version']}?\n\nYour settings are kept. Running farmers stop for "
                "a moment, then BeastFarmers restarts and starts them again.")
        if self._found["notes"]:
            text += f"\n\nWhat's new:\n{self._found['notes'][:1500]}"
        box = QMessageBox(QMessageBox.Question, "Update", text, QMessageBox.Yes | QMessageBox.No, self._window)
        box.setTextFormat(Qt.PlainText)
        if box.exec_() != QMessageBox.Yes or self._busy:
            return
        self.button.setEnabled(False)
        self._say("Downloading...")
        self._tmp = tempfile.mkdtemp(prefix="bf_update_")
        last = [-1]

        def progress(n):
            if n != last[0]:
                last[0] = n
                self._percent.emit(n)

        self._run(lambda: bot_updater.download(self._tmp, progress=progress), self._downloaded)

    def _downloaded(self, ready, error) -> None:
        if error or not ready:
            self._stop_update(error)
            return
        controllers = self._window._controllers
        self._stopped = [{"name": n, "values": c.get_arg_values()} for n, c in controllers.items() if c.is_running]
        for item in self._stopped:
            controllers[item["name"]].stop()
        self._say("Installing...")
        # a moment for the farmers to let go of their files; not a daemon, so closing the window can't cut it off
        QTimer.singleShot(2000, lambda: self._run(lambda: self._install(ready), self._installed, daemon=False))

    @staticmethod
    def _install(ready: dict) -> dict:
        done = bot_updater.install(ready)
        done["pip_ok"] = True
        if done["requirements"]:
            try:
                r = subprocess.run([sys.executable, "-m", "pip", "install", "-r",
                                    os.path.join(bot_updater.BASE_DIR, "requirements.txt")], capture_output=True,
                                   timeout=900, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                done["pip_ok"] = r.returncode == 0
            except (OSError, subprocess.SubprocessError):
                done["pip_ok"] = False
        return done

    def _installed(self, done, error) -> None:
        if error:
            stopped, self._stopped = self._stopped, []
            self._stop_update(error)
            if not error.broken:  # the old version is back: carry on where it was
                for item in stopped:
                    self._window._controllers[item["name"]].start(item["values"])
            return
        shutil.rmtree(self._tmp, ignore_errors=True)
        if not done["pip_ok"]:
            QMessageBox.warning(self._window, "Update", "The update is installed, but its add-ons (Python packages) are not. "
                                "If BeastFarmers doesn't open again, run scripts\\install.bat.")
        try:
            os.makedirs(os.path.dirname(self._resume_file), exist_ok=True)
            with open(self._resume_file, "w", encoding="utf-8") as fh:
                json.dump({"ts": time.time(), "sync": True, "farmers": self._stopped,
                           "update": {"ok": True, "summary": f"version {done['version']}"}}, fh, default=str)
        except OSError:
            pass  # only means the farmers have to be started by hand
        if self._restart():
            QApplication.instance().quit()
        else:
            self._say("Updated: close and reopen BeastFarmers")

    def _stop_update(self, error) -> None:
        shutil.rmtree(self._tmp, ignore_errors=True)
        self._busy = False
        self.button.setEnabled(True)
        self.message.emit("")
        self.button.setText(f"UPDATE TO {self._found['version']}" if self._found else "UPDATE")
        if error:
            QMessageBox.warning(self._window, "Update", str(error))
        else:
            self.check()
