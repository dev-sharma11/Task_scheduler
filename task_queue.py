import os
import json
from datetime import datetime
from tasks import NotificationTask, EmailTask, OpenAppTask, RunScriptTask

DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


class TaskQueue:
    """
    Reads tasks from a JSON text file and holds them in memory as a queue.
    Supports hot-reloading — if tasks.json is edited at runtime, the queue
    updates automatically without stopping the program.

    Reload rules:
      - New task found in file           → added to queue
      - Existing pending task edited     → updated with new values
      - Existing running task            → left untouched until it finishes
      - Task removed from file           → removed from queue
      - Task removed but currently running → removed after it finishes
      - JSON has a syntax error          → queue untouched, error printed
    """

    def __init__(self, filepath: str):
        self.filepath = filepath
        self.queue = []
        self._last_modified = None

    # ── Loading ──────────────────────────────────────────────────────────────

    def load(self):
        """First load — reads the file and fills the queue from scratch."""
        self.queue.clear()
        self._last_modified = None
        self._read_and_merge()

    def reload_if_changed(self):
        """
        Check if tasks.json has been modified since last load.
        If yes, merge the changes into the queue.
        Call this periodically from the scheduler.
        """
        try:
            current_modified = os.path.getmtime(self.filepath)
        except FileNotFoundError:
            print(f"[TaskQueue] File not found: {self.filepath}")
            return

        if current_modified != self._last_modified:
            print(f"[TaskQueue] Change detected in {self.filepath} — reloading...")
            self._read_and_merge()

    def _read_and_merge(self):
        """Read the JSON file and merge entries into the queue smartly."""
        try:
            with open(self.filepath, "r") as f:
                data = json.load(f)
        except FileNotFoundError:
            print(f"[TaskQueue] File not found: {self.filepath}")
            return
        except json.JSONDecodeError as e:
            print(f"[TaskQueue] JSON format error: {e} — keeping existing queue.")
            return  # don't touch the queue if the file has a syntax error

        self._last_modified = os.path.getmtime(self.filepath)

        # names currently in the JSON file
        file_names = {entry.get("name") for entry in data}

        # existing tasks in queue looked up by name
        existing = {task.name: task for task in self.queue}

        added = 0
        updated = 0
        removed = 0

        # ── remove tasks that are no longer in the JSON ───────────────────
        for name, task in list(existing.items()):
            if name not in file_names:
                if task.status == "running":
                    # let it finish, then it won't reschedule since it's gone from file
                    task.interval_seconds = None
                    print(f"[TaskQueue] '{name}' removed from file — will stop after current run.")
                else:
                    self.queue.remove(task)
                    removed += 1
                    print(f"[TaskQueue] '{name}' removed from queue.")

        # ── add new tasks or update existing pending ones ─────────────────
        for entry in data:
            task_name = entry.get("name")

            if task_name in existing:
                old_task = existing[task_name]

                if old_task.status == "running":
                    # currently executing — leave it alone
                    continue

                if old_task.status in ("pending", "done"):
                    # rebuild with fresh values from file
                    new_task = self._build_task(entry)
                    if new_task:
                        index = self.queue.index(old_task)
                        self.queue[index] = new_task
                        updated += 1
            else:
                # brand new task
                new_task = self._build_task(entry)
                if new_task:
                    self.queue.append(new_task)
                    added += 1

        print(f"[TaskQueue] Reload complete — {added} added, {updated} updated, {removed} removed.")

    # ── Building tasks ───────────────────────────────────────────────────────

    def _build_task(self, entry: dict):
        """Convert one JSON entry into the right Task object."""
        try:
            task_type = entry["type"]
            name = entry["name"]
            run_at = datetime.strptime(entry["run_at"], DATE_FORMAT)
            interval_seconds = entry.get("interval_seconds", None)

            if task_type == "NotificationTask":
                return NotificationTask(
                    name=name,
                    run_at=run_at,
                    message=entry["message"],
                    interval_seconds=interval_seconds
                )
            elif task_type == "EmailTask":
                return EmailTask(
                    name=name,
                    run_at=run_at,
                    sender=entry["sender"],
                    to=entry["to"],
                    subject=entry["subject"],
                    body=entry["body"],
                    interval_seconds=interval_seconds
                )
            elif task_type == "OpenAppTask":
                return OpenAppTask(
                    name=name,
                    run_at=run_at,
                    app_path=entry["app_path"],
                    interval_seconds=interval_seconds
                )
            elif task_type == "RunScriptTask":
                return RunScriptTask(
                    name=name,
                    run_at=run_at,
                    script_path=entry["script_path"],
                    interval_seconds=interval_seconds
                )
            else:
                print(f"[TaskQueue] Unknown task type '{task_type}' — skipping.")
                return None

        except KeyError as e:
            print(f"[TaskQueue] Missing field {e} in entry: {entry} — skipping.")
            return None
        except ValueError as e:
            print(f"[TaskQueue] Bad value in entry: {entry} — {e} — skipping.")
            return None

    # ── Queue operations ─────────────────────────────────────────────────────

    def get_due(self):
        now = datetime.now()
        return [t for t in self.queue if t.run_at <= now and t.status == "pending"]

    def get_pending(self):
        return [t for t in self.queue if t.status == "pending"]

    def get_all(self):
        return self.queue

    def __repr__(self):
        return f"<TaskQueue | {len(self.queue)} task(s) loaded from '{self.filepath}'>"
