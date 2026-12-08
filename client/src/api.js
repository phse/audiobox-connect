import axios from 'axios';
import { t, lang } from './i18n';

// Tells the backend which language to answer messages in (a CORS-safelisted header).
axios.defaults.headers.common['Accept-Language'] = lang;

// Absolute backend URL when VUE_APP_BACKEND_HOST is set at build time (npm run serve,
// deploy_nas.sh); otherwise same origin, e.g. in the Docker image where Flask
// serves the frontend itself.
const backendUrl = process.env.VUE_APP_BACKEND_HOST
  ? `${process.env.VUE_APP_BACKEND_SCHEME}://${process.env.VUE_APP_BACKEND_HOST}:${process.env.VUE_APP_BACKEND_PORT}`
  : '';

export function coverUrl(coverUri) {
  // coverUri already carries a `?v=<mtime>` query param from the backend
  // (see app.py's _versioned_cover_uri) - the URL itself changes whenever
  // the underlying cover file does, so no separate cache-busting is needed
  // here.
  return coverUri ? `/assets/covers/${coverUri}` : null;
}

export async function fetchAudiobooks() {
  const res = await axios.get(`${backendUrl}/audiobooks`);
  return res.data.audiobooks;
}

export async function fetchCreativeTonies() {
  const res = await axios.get(`${backendUrl}/creativetonies`);
  return res.data.creativetonies;
}

export async function clearTonieChapters(tonieId) {
  const res = await axios.delete(`${backendUrl}/creativetonies/${tonieId}/chapters`);
  return res.data;
}

export async function deleteTonieChapter(tonieId, chapterId) {
  const res = await axios.delete(`${backendUrl}/creativetonies/${tonieId}/chapters/${chapterId}`);
  return res.data;
}

export async function reorderTonieChapters(tonieId, chapterIds) {
  const res = await axios.put(`${backendUrl}/creativetonies/${tonieId}/chapters/order`, {
    chapter_ids: chapterIds,
  });
  return res.data;
}

export async function fetchMytonieOverview() {
  const res = await axios.get(`${backendUrl}/mytonie-overview`);
  return res.data;
}

export async function fetchContentTonieDetail(contentTonieId) {
  const res = await axios.get(`${backendUrl}/contenttonies/${contentTonieId}`);
  return res.data.content_tonie;
}

export async function renameToniebox(tonieboxId, name) {
  const res = await axios.patch(`${backendUrl}/tonieboxes/${tonieboxId}`, { name });
  return res.data;
}

export async function renameHousehold(householdId, name) {
  const res = await axios.patch(`${backendUrl}/households/${householdId}`, { name });
  return res.data;
}

export async function renameCreativeTonie(tonieId, name) {
  const res = await axios.patch(`${backendUrl}/creativetonies/${tonieId}`, { name });
  return res.data;
}

export async function fetchAudiobookDetail(audiobookId) {
  const res = await axios.get(`${backendUrl}/audiobooks/${audiobookId}`);
  return res.data.audiobook;
}

// Uploads run on the server (see server/upload_jobs.py) - the browser may be closed meanwhile.
export async function createUploadJob(tonieId, audiobookId, mode = 'replace', trackIndexes = null) {
  const res = await axios.post(`${backendUrl}/upload/jobs`, {
    tonie_id: tonieId,
    audiobook_id: audiobookId,
    mode,
    track_indexes: trackIndexes,
  });
  return res.data.job;
}

export async function fetchUploadJobs() {
  const res = await axios.get(`${backendUrl}/upload/jobs`);
  return res.data.jobs;
}

export async function cancelUploadJob(jobId) {
  const res = await axios.delete(`${backendUrl}/upload/jobs/${jobId}`);
  return res.data.job;
}

export async function fetchTonieHistory(tonieId) {
  const res = await axios.get(`${backendUrl}/creativetonies/${tonieId}/history`);
  return res.data.history;
}

// { next, current, message } - next is null when there is nothing to suggest.
export async function fetchNextEpisode(tonieId) {
  const res = await axios.get(`${backendUrl}/creativetonies/${tonieId}/next-episode`);
  return res.data;
}

export function trackAudioUrl(audiobookId, trackIndex) {
  return `${backendUrl}/audiobooks/${audiobookId}/tracks/${trackIndex}/audio`;
}

export async function setListened(audiobookId, listened) {
  const res = await axios.put(`${backendUrl}/audiobooks/${audiobookId}/listened`, { listened });
  return res.data;
}

export async function setHidden(audiobookId, hidden) {
  const res = await axios.put(`${backendUrl}/audiobooks/${audiobookId}/hidden`, { hidden });
  return res.data;
}

export async function setCollectionHidden(name, hidden) {
  const res = await axios.put(`${backendUrl}/collections/${encodeURIComponent(name)}/hidden`, { hidden });
  return res.data;
}

export async function setEpisodeNumber(audiobookId, episodeNumber) {
  const res = await axios.put(`${backendUrl}/audiobooks/${audiobookId}/episode_number`, {
    episode_number: episodeNumber,
  });
  return res.data;
}

export async function renameAudiobook(audiobookId, title) {
  const res = await axios.patch(`${backendUrl}/audiobooks/${audiobookId}`, { title });
  return res.data;
}

export async function moveToCollection(audiobookId, collection) {
  const res = await axios.patch(`${backendUrl}/audiobooks/${audiobookId}/collection`, { collection });
  return res.data;
}

export async function renameCollection(name, newName) {
  const res = await axios.patch(`${backendUrl}/collections/${encodeURIComponent(name)}`, { name: newName });
  return res.data;
}

function coverBase(kind, id) {
  return kind === 'collection' ? `${backendUrl}/collections/${encodeURIComponent(id)}` : `${backendUrl}/audiobooks/${id}`;
}

export async function uploadCover(kind, id, file) {
  const formData = new FormData();
  formData.append('cover', file);
  const res = await axios.post(`${coverBase(kind, id)}/cover`, formData);
  return res.data;
}

export async function deleteCover(kind, id) {
  const res = await axios.delete(`${coverBase(kind, id)}/cover`);
  return res.data;
}

export async function searchCover(audiobookId) {
  const res = await axios.post(`${backendUrl}/audiobooks/${audiobookId}/cover/search`);
  return res.data;
}

export function formatDuration(seconds) {
  if (!seconds) return t('duration.min', { m: 0 });
  const totalSeconds = Math.round(seconds);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  if (hours > 0) return t('duration.hmin', { h: hours, m: minutes });
  return t('duration.min', { m: minutes });
}

// Precise m:ss (or h:mm:ss) clock format for a single track's runtime, as
// opposed to formatDuration()'s "X Min" rounding used for totals/capacities.
export function formatClock(seconds) {
  if (!seconds && seconds !== 0) return '';
  const totalSeconds = Math.round(seconds);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const secs = totalSeconds % 60;
  const paddedSecs = String(secs).padStart(2, '0');
  if (hours > 0) return `${hours}:${String(minutes).padStart(2, '0')}:${paddedSecs}`;
  return `${minutes}:${paddedSecs}`;
}

// Literal mm:ss (total minutes, no hour rollover) - used for a content
// tonie's Spieldauer, as opposed to formatClock()'s h:mm:ss for long tracks.
export function formatMinutesSeconds(seconds) {
  if (!seconds && seconds !== 0) return '';
  const totalSeconds = Math.round(seconds);
  const minutes = Math.floor(totalSeconds / 60);
  const secs = totalSeconds % 60;
  return `${minutes}:${String(secs).padStart(2, '0')}`;
}

export function extractErrorMessage(error) {
  const { response } = error;
  return (response && response.data && response.data.message) || error.message;
}
