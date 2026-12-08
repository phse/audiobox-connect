import Vue from 'vue';
import {
  createUploadJob, fetchUploadJobs, cancelUploadJob, extractErrorMessage,
} from '../api';

// Uploads run as jobs on the server (server/upload_jobs.py): the browser only
// starts them and polls their progress, so the tab may be closed meanwhile.
// After reopening, running jobs show up again, and a job that finished while
// the app was closed is reported once (remembered in localStorage).

const POLL_MS = 3000;
const SEEN_KEY = 'uploadJobsSeen';
const REPORT_WITHIN_MS = 24 * 60 * 60 * 1000;

const state = Vue.observable({
  // Running job (or the next queued one): { jobId, id, title, tonieName, current, total }
  active: null,
  // Further jobs waiting behind `active`.
  queued: 0,
  // All queued/running jobs as the server sent them.
  jobs: [],
  done: null,
  error: null,
});

export default state;

let pollTimer = null;

function loadSeen() {
  try {
    return new Set(JSON.parse(localStorage.getItem(SEEN_KEY)) || []);
  } catch (e) {
    return new Set();
  }
}

function markSeen(seen, ids) {
  ids.forEach((id) => seen.add(id));
  localStorage.setItem(SEEN_KEY, JSON.stringify([...seen].slice(-100)));
}

function report(job) {
  if (job.status === 'done') {
    state.done = { id: job.audiobook_id, title: job.title, tonieName: job.tonie_name };
  } else if (job.status === 'failed') {
    state.error = { id: job.audiobook_id, title: job.title, message: job.error };
  }
}

function schedule(active) {
  clearTimeout(pollTimer);
  // eslint-disable-next-line no-use-before-define
  pollTimer = active ? setTimeout(refreshUploads, POLL_MS) : null;
}

export async function refreshUploads() {
  let jobs;
  try {
    jobs = await fetchUploadJobs();
  } catch (error) {
    // Backend restarting (deploy) or offline - try again later, keep the last state.
    schedule(Boolean(state.active));
    return;
  }

  const active = jobs.filter((j) => j.status === 'queued' || j.status === 'running');
  const running = active.find((j) => j.status === 'running') || active[0];
  state.jobs = active;
  state.queued = Math.max(0, active.length - 1);
  state.active = running ? {
    jobId: running.id,
    id: running.audiobook_id,
    title: running.title,
    tonieName: running.tonie_name,
    current: running.current,
    total: running.total,
  } : null;

  const seen = loadSeen();
  const now = Date.now();
  const unreported = jobs.filter((j) => !seen.has(j.id)
    && (j.status === 'done' || j.status === 'failed' || j.status === 'cancelled')
    && now - Date.parse(j.finished_at) < REPORT_WITHIN_MS);
  unreported.forEach(report);
  markSeen(seen, unreported.map((j) => j.id));

  schedule(active.length > 0);
}

export function initUploads() {
  refreshUploads();
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') refreshUploads();
  });
}

export async function startUpload(audiobook, tonie, { trackIndexes, mode = 'replace' } = {}) {
  state.error = null;
  state.done = null;
  try {
    await createUploadJob(tonie.id, audiobook.id, mode, trackIndexes || null);
  } catch (error) {
    state.error = { id: audiobook.id, title: audiobook.title, message: extractErrorMessage(error) };
    return;
  }
  await refreshUploads();
}

export async function cancelUpload(jobId) {
  try {
    await cancelUploadJob(jobId);
  } catch (error) {
    state.error = { title: state.active ? state.active.title : '', message: extractErrorMessage(error) };
  }
  await refreshUploads();
}

export function dismissDone() {
  state.done = null;
}

export function dismissError() {
  state.error = null;
}
