import time
import threading
from task_queue import TaskQueue

POLL_INTERVAL = 1  # check for due tasks every 1 second
RELOAD_INTERVAL = 5  # check for file changes every 5 seconds


class Scheduler:
    """
    Polls the TaskQueue every second and executes due tasks,
    each on its own thread so they never block each other.
    Also hot-reloads tasks.json every 5 seconds so you can
    add or edit tasks at runtime without restarting.
    """

    def __init__(self, filepath: str):
        self.queue = TaskQueue(filepath)
        self._reload_tick = 0  # counts seconds since last reload check

    def _run_task(self, task):
        """Runs a single task — this is what each thread executes."""
        try:
            print(f"[Scheduler] Executing: {task.name}")
            task.execute()
        except Exception as e:
            task.status = "failed"
            print(f"[Scheduler] {task.name} crashed: {e}")

    def start(self):
        print("[Scheduler] Starting...")
        self.queue.load()

        print("[Scheduler] Running — press Ctrl+C to stop.\n")

        try:
            while True:

                # ── check for file changes every RELOAD_INTERVAL seconds ──
                self._reload_tick += 1
                if self._reload_tick >= RELOAD_INTERVAL:
                    self.queue.reload_if_changed()
                    self._reload_tick = 0

                # ── execute due tasks, each on its own thread ─────────────
                for task in self.queue.get_due():
                    task.status = "running"

                    thread = threading.Thread(target=self._run_task, args=(task,))
                    thread.daemon = True
                    thread.start()

                time.sleep(POLL_INTERVAL)

        except KeyboardInterrupt:
            print("\n[Scheduler] Stopped.")


# ─── Run ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    scheduler = Scheduler("tasks.json")
    scheduler.start()