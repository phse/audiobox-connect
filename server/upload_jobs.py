"""
Background upload queue: uploads run on the server, independent of the browser.

The browser only submits a job and polls its progress - closing the tab does not
stop the upload. Jobs run one after another in a single worker thread (each track
is CPU-bound in ffmpeg on the NAS, running several at once would not be faster).

Jobs are persisted to a JSON file, so a backend restart (deploy, nightly restart)
does not lose them: a job that was queued or running is started again from its
first track when the backend comes back up.

This relies on the backend running as a single process (gunicorn -w 1, see
deploy/nas/run_backend.sh) - with several worker processes each would have its
own queue.
"""

import json
import logging
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, List, Optional

logger = logging.getLogger(__name__)

ACTIVE = ("queued", "running")
# Finished jobs kept for the app to show "done" / "failed" after reopening.
FINISHED_LIMIT = 30


class Cancelled(Exception):
    """Raised by a job's `check_cancel` callback to stop the job between tracks."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class UploadQueue:
    def __init__(self, path: Path, run: Callable[[dict, Callable[[int, int], None], Callable[[], None]], None]):
        """
        `run(job, progress, check_cancel)` does the actual upload; it calls
        `progress(current, total)` after each track and `check_cancel()` before each
        track (which raises Cancelled when the job was cancelled), and raises any
        other exception to fail the job with that message.
        """
        self._path = path
        self._run = run
        self._lock = threading.Lock()
        self._wakeup = threading.Condition(self._lock)
        self._cancel_requested = set()
        self._jobs: List[dict] = self._load()
        for job in self._jobs:
            if job["status"] == "running":
                job["status"] = "queued"
                job["current"] = 0
        self._worker: Optional[threading.Thread] = None

    def _load(self) -> List[dict]:
        if self._path.exists():
            try:
                return json.loads(self._path.read_text())
            except (OSError, ValueError) as e:
                logger.warning("Could not read upload queue %s, starting empty: %s", self._path, e)
        return []

    def _save(self) -> None:
        # Caller holds the lock.
        finished = [j["id"] for j in self._jobs if j["status"] not in ACTIVE]
        dropped = set(finished[:-FINISHED_LIMIT]) if len(finished) > FINISHED_LIMIT else set()
        self._jobs = [j for j in self._jobs if j["id"] not in dropped]
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(self._jobs, ensure_ascii=False))

    def start(self) -> None:
        with self._lock:
            if self._worker is None:
                self._worker = threading.Thread(target=self._loop, name="upload-queue", daemon=True)
                self._worker.start()

    def submit(self, **fields) -> dict:
        job = {
            "id": uuid.uuid4().hex,
            "status": "queued",
            "current": 0,
            "error": None,
            "created_at": _now(),
            "finished_at": None,
            **fields,
        }
        with self._lock:
            self._jobs.append(job)
            self._save()
            self._wakeup.notify()
            return dict(job)

    def jobs(self) -> List[dict]:
        with self._lock:
            return [dict(j) for j in self._jobs]

    def cancel(self, job_id: str) -> Optional[dict]:
        with self._lock:
            job = next((j for j in self._jobs if j["id"] == job_id), None)
            if job is None:
                return None
            if job["status"] == "queued":
                self._finish(job, "cancelled")
            elif job["status"] == "running":
                self._cancel_requested.add(job_id)
            return dict(job)

    def _finish(self, job: dict, status: str, error: Optional[str] = None) -> None:
        # Caller holds the lock.
        job["status"] = status
        job["error"] = error
        job["finished_at"] = _now()
        self._cancel_requested.discard(job["id"])
        self._save()

    def _loop(self) -> None:
        while True:
            with self._lock:
                job = next((j for j in self._jobs if j["status"] == "queued"), None)
                while job is None:
                    self._wakeup.wait()
                    job = next((j for j in self._jobs if j["status"] == "queued"), None)
                job["status"] = "running"
                job["current"] = 0
                self._save()

            def progress(current: int, total: int, job=job) -> None:
                with self._lock:
                    job["current"] = current
                    job["total"] = total
                    self._save()

            def check_cancel(job=job) -> None:
                with self._lock:
                    if job["id"] in self._cancel_requested:
                        raise Cancelled()

            try:
                self._run(dict(job), progress, check_cancel)
            except Cancelled:
                logger.info("Upload job %s (%s) cancelled", job["id"], job.get("title"))
                with self._lock:
                    self._finish(job, "cancelled")
            except Exception as e:  # noqa: BLE001 - any failure must end the job, not the worker
                logger.exception("Upload job %s (%s) failed", job["id"], job.get("title"))
                with self._lock:
                    self._finish(job, "failed", str(e) or e.__class__.__name__)
            else:
                with self._lock:
                    self._finish(job, "done")
