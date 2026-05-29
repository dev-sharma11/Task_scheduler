# Concepts & Architecture

---

## Concepts

1. Daemon Threading and Concurrency
2. JSON Parsing and Serialization
3. Polling Mechanisms
4. File Watchers (Hot-Reloading)
5. Abstract Base Classes (OOP Design)
6. Subprocess Execution and OS Interfacing
7. Asynchronous Task Execution
8. Email SMTP integration (`yagmail`)
9. Cross-Platform Desktop Notifications (`plyer`)
10. State Management (Pending, Running, Done, Failed)

### Classes

- **Scheduler class**  
  *The main controller. Polling the `TaskQueue` every second to dispatch due tasks into their own individual daemon threads. Checks for file modifications every 5 seconds.*

- **TaskQueue class**  
  *An intelligent, hot-reloading queue manager. It reads the JSON file and gracefully merges new, updated, or removed tasks in real-time without disrupting currently executing tasks.*

- **Task (Abstract Base Class)**  
  *The foundational template for any task. Handles the common logic for scheduling, status tracking, and the `_reschedule` logic for recurring tasks.*

- **NotificationTask class**  
  *Uses `plyer.notification` to trigger native desktop toast notifications.*

- **EmailTask class**  
  *Utilizes `yagmail` to securely send automated emails via SMTP.*

- **OpenAppTask class**  
  *Uses Python's `subprocess.Popen` to launch local applications or executables.*

- **RunScriptTask class**  
  *Forks a new Python process using `subprocess.run` to safely execute external `.py` scripts, capturing both standard output and errors.*

---

## Task Types & Operations

---

### Common Fields

All tasks defined in `Tasks.JSON` share the following foundational fields:
- `"type"`: The class name of the task to instantiate.
- `"name"`: A unique human-readable identifier for the task.
- `"run_at"`: The exact timestamp to execute (`YYYY-MM-DD HH:MM:SS`).
- `"interval_seconds"`: Optional. If provided, the task will repeat every X seconds. Set to `null` to run only once.

---

### NotificationTask

*Use case:* Perfect for reminders, Pomodoro timers, or alerting you when a background process finishes.
- **Required Fields:** `"message"` (The body of the toast notification).
- **Execution:** Calls the native OS notification API. Timeout is set to 5 seconds.

### EmailTask

*Use case:* Generating morning summary reports, sending automated alerts to clients, or delivering server status logs.
- **Required Fields:** `"sender"`, `"to"`, `"subject"`, `"body"`.
- **Execution:** Connects to SMTP via `yagmail` and dispatches the email. Requires SMTP setup/app passwords.

### OpenAppTask

*Use case:* Booting up your entire development environment (IDE, browser, terminal) automatically right before your shift starts.
- **Required Fields:** `"app_path"` (Absolute file path to the executable).
- **Execution:** Triggers `subprocess.Popen` to launch the app independently of the Python script.

### RunScriptTask

*Use case:* Running database backups, triggering web scrapers, or running routine data analysis.
- **Required Fields:** `"script_path"` (Absolute path to the `.py` script).
- **Execution:** Subprocesses the target script, capturing and printing standard output and standard error back to the central console. Fails gracefully if the script crashes.

---

## Tests & Usage

---

### 1. Install Dependencies

Before running the scheduler, ensure you have the required 3rd-party libraries installed:

```bash
pip install plyer yagmail
```

*(Note: For `yagmail`, you must configure an App Password if using Gmail).*

---

### 2. Configure `Tasks.JSON`

Create or modify `Tasks.JSON` in the root directory. Example payload:

```json
[
  {
    "type": "NotificationTask",
    "name": "Hydration Reminder",
    "run_at": "2026-03-23 09:00:00",
    "message": "Time to drink water!",
    "interval_seconds": 3600
  },
  {
    "type": "RunScriptTask",
    "name": "Database Backup",
    "run_at": "2026-03-23 23:59:00",
    "script_path": "C:\\scripts\\backup.py",
    "interval_seconds": 86400
  }
]
```

---

### 3. Start the Scheduler

Run the main file. The process runs indefinitely until manually stopped.

```bash
python main.py
```

> **TIP:** You can edit, add, or delete tasks inside `Tasks.JSON` **while the script is running!** The scheduler detects file changes every 5 seconds and updates its queue automatically.

---

# Scheduler Performance & Architecture Report

## Overview

This report evaluates the architectural design and performance limits of the Python-based Hot-Reloading Task Scheduler. It analyzes concurrency modeling, fault tolerance, and memory management during runtime.

## Performance Metrics

### Polling Characteristics
- **Execution Polling**: 1.0 seconds (Checks for due tasks continuously)
- **Hot-Reload Polling**: 5.0 seconds (Checks `os.path.getmtime` on the JSON file)
- **Overhead**: Negligible. Relying on file modification timestamps rather than deeply parsing the JSON every tick drastically minimizes CPU cycles.

### Concurrency Characteristics
- **Thread Spawning**: Horizontal scaling based on OS thread limits.
- **Blocking**: 0% blocking. Because each due task is dispatched to `threading.Thread(daemon=True)`, long-running tasks (like large downloads or complex scripts) will never block the 1-second polling loop.
- **Process Isolation**: The `RunScriptTask` safely sandboxes external scripts. If a user script segfaults or hits an infinite loop, the main Scheduler remains completely unaffected.

## Technical Implementation

### Architecture Components
- **Language**: Python 3.x
- **Data Persistence**: Local JSON file acting as a stateless configuration database.
- **Job Scheduling Pattern**: Custom implementation combining an in-memory queue with an event loop.

### Smart Hot-Reloading (Queue Merging)
The `TaskQueue` features a highly robust merging algorithm:
1. Tasks removed from JSON are wiped from the queue.
2. If a removed task is *currently running*, it is allowed to gracefully finish, but its interval is wiped so it never reschedules.
3. If an existing pending task is updated in the JSON, its object state is refreshed dynamically without dropping it.
4. JSON syntax errors (`JSONDecodeError`) are caught silently, preventing the scheduler from crashing if the user saves a half-written JSON file.

## Recommendations

### Potential Improvements
1. **Thread Pooling**: Replace the raw `threading.Thread` spawns with a `concurrent.futures.ThreadPoolExecutor`. This will prevent OS thread exhaustion if hundreds of tasks are scheduled for the exact same second.
2. **Cron Syntax Support**: While `interval_seconds` is great, adding support for standard cron string parsing (e.g. `0 9 * * 1-5`) would allow for more complex rules like "Every Monday at 9 AM".


