"""Local task diagnostics. Never serialize module arguments or result payloads."""

import datetime
import os
from pathlib import Path

from ansible.plugins.callback import CallbackBase


class CallbackModule(CallbackBase):
    CALLBACK_VERSION = 2.0
    CALLBACK_TYPE = "aggregate"
    CALLBACK_NAME = "dotfiles_events"
    CALLBACK_NEEDS_ENABLED = True

    def event(self, task, status):
        log = os.environ.get("DOTFILES_TASK_LOG")
        if not log:
            return
        try:
            source, _, line = task.get_path().rpartition(":")
            path = Path(source).resolve()
            relative = path.relative_to(Path(__file__).resolve().parents[2])
            # Read the declaration, never the evaluated task name or loop item.
            label = path.read_text().splitlines()[int(line) - 1].strip()
            if task.no_log or not label.startswith("- name:") or "{{" in label:
                label = ""
            stamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
            entry = f"{stamp} {status} {relative}:{line} {label[7:180].strip()}\n"
            fd = os.open(log, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, "ab") as stream:
                if os.fstat(fd).st_size < 1024 * 1024 - 4096:
                    stream.write(entry.encode())
        except (OSError, ValueError, IndexError, AttributeError):
            pass

    def v2_playbook_on_task_start(self, task, is_conditional):
        self.event(task, "task")

    def v2_runner_on_failed(self, result, ignore_errors=False):
        task = result._task
        data = result._result
        status = "ignored" if ignore_errors else "failed"
        if not task.no_log and not data.get("_ansible_no_log"):
            text = " ".join(str(data.get(key, ""))[:4096] for key in ("msg", "stderr")).lower()
            for phrase, category in (
                ("lock-frontend", "package manager locked"),
                ("could not find the requested service", "service missing"),
                ("permission denied", "permission denied"),
                ("not installed", "installation missing"),
                ("no such file", "file missing"),
                ("timed out", "timeout"),
                ("checksum", "checksum error"),
                ("no space left", "disk full"),
            ):
                if phrase in text:
                    status += " " + category
                    break
            if type(data.get("rc")) is int:
                status += f" rc={data['rc']}"
        self.event(task, status)

    def v2_runner_on_unreachable(self, result):
        self.event(result._task, "unreachable")
