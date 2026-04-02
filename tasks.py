from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from plyer import notification
import subprocess
import yagmail
import os
import sys


class Task(ABC):
    def __init__(self, name: str, run_at: datetime, interval_seconds=None):
        self.name = name
        self.run_at = run_at
        self.status = "pending"
        self.interval_seconds = interval_seconds

    def _reschedule(self):
        """If interval is set, push run_at forward and go back to pending."""
        if self.interval_seconds:
            self.run_at = datetime.now() + timedelta(seconds=self.interval_seconds)
            self.status = "pending"
            print(f"[{self.name}] Rescheduled — next run at {self.run_at}")
        else:
            self.status = "done"

    @abstractmethod
    def execute(self):
        pass

    def __repr__(self):
        return f"<{self.__class__.__name__} '{self.name}' at {self.run_at}>"


class NotificationTask(Task):
    def __init__(self, name, run_at, message, interval_seconds=None):
        super().__init__(name, run_at, interval_seconds)
        self.message = message

    def execute(self):
        try:
            notification.notify(
                title=self.name,
                message=self.message,
                app_name="Task Scheduler",
                timeout=5
            )
            print(f"[{self.name}] Notification sent: {self.message}")
        except Exception as e:
            print(f"[{self.name}] Notification failed: {e}")
        finally:
            self._reschedule()


class EmailTask(Task):
    def __init__(self, name, run_at, sender, to, subject, body, interval_seconds=None):
        super().__init__(name, run_at, interval_seconds)
        self.sender = sender
        self.to = to
        self.subject = subject
        self.body = body

    def execute(self):
        try:
            yg = yagmail.SMTP(self.sender)
            yg.send(self.to, self.subject, self.body)
            print(f"[{self.name}] Email sent from {self.sender} to {self.to}")
        except Exception as e:
            print(f"[{self.name}] Email failed: {e}")
        finally:
            self._reschedule()


class OpenAppTask(Task):
    def __init__(self, name, run_at, app_path, interval_seconds=None):
        super().__init__(name, run_at, interval_seconds)
        self.app_path = app_path

    def execute(self):
        try:
            subprocess.Popen(self.app_path)
            print(f"[{self.name}] Opened: {self.app_path}")
        except FileNotFoundError:
            print(f"[{self.name}] App not found at path: {self.app_path}")
        finally:
            self._reschedule()


class RunScriptTask(Task):
    """
    Runs a predefined Python script (.py file) at a scheduled time.

    Parameters
    ──────────
    name             : task name
    run_at           : datetime when to execute
    script_path      : full path to the .py file you want to run
    interval_seconds : (optional) repeat every X seconds. None = run once
    """

    def __init__(self, name, run_at, script_path, interval_seconds=None):
        super().__init__(name, run_at, interval_seconds)
        self.script_path = script_path

    def execute(self):
        try:
            if not os.path.exists(self.script_path):
                print(f"[{self.name}] Script not found: {self.script_path}")
                self.status = "failed"
                return

            print(f"[{self.name}] Running: {self.script_path}")

            result = subprocess.run(
                [sys.executable, self.script_path],
                capture_output=True,
                text=True
            )

            if result.stdout:
                print(f"[{self.name}] Output:\n{result.stdout.strip()}")
            if result.stderr:
                print(f"[{self.name}] Errors:\n{result.stderr.strip()}")

            if result.returncode == 0:
                print(f"[{self.name}] Script finished successfully.")
            else:
                self.status = "failed"
                print(f"[{self.name}] Script exited with code {result.returncode}.")

        except Exception as e:
            self.status = "failed"
            print(f"[{self.name}] Script execution error: {e}")
        finally:
            if self.status != "failed":
                self._reschedule()


# ─── Quick Test ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    # One-time notification
    notif = NotificationTask(
        name="Water Reminder",
        run_at=datetime(2026, 3, 25, 9, 0),
        message="Time to drink water!"
    )
    notif.execute()


