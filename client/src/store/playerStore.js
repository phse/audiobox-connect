import Vue from 'vue';
import { trackAudioUrl } from '../api';

// A single Audio element living at module scope (not inside any component)
// so playback survives navigating between routes/closing modals - only a
// full page reload tears it down. This is what makes "play the whole album"
// keep running in the background while the user browses elsewhere.
const audio = new Audio();

const state = Vue.observable({
  audiobookId: null,
  audiobookTitle: '',
  collection: '',
  coverUri: null,
  tracks: [],
  currentIndex: 0,
  isPlaying: false,
  currentTime: 0,
  duration: 0,
  volume: 1,
  loop: false,
  shuffle: false,
  // A shuffled permutation of track indices, fixed at the moment shuffle is
  // turned on (or a new album starts) - not re-rolled on every "next", so
  // going back and forward again retraces the same tracks instead of
  // picking something new each time. shufflePosition is where
  // state.currentIndex currently sits within that permutation.
  shuffleOrder: [],
  shufflePosition: 0,
});

audio.volume = state.volume;

function shuffledIndices(length) {
  const order = Array.from({ length }, (_, i) => i);
  for (let i = order.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [order[i], order[j]] = [order[j], order[i]];
  }
  return order;
}

function reshuffleFrom(currentTrackIndex) {
  state.shuffleOrder = shuffledIndices(state.tracks.length);
  const position = state.shuffleOrder.indexOf(currentTrackIndex);
  state.shufflePosition = position === -1 ? 0 : position;
}

function loadCurrentTrack(autoplay) {
  const track = state.tracks[state.currentIndex];
  if (!track) return;
  state.currentTime = 0;
  state.duration = 0;
  audio.src = trackAudioUrl(state.audiobookId, track.index);
  if (autoplay) audio.play().catch(() => {});
}

// Track index to advance to, or -1 if playback should stop here (end of
// the album/shuffle order, not looping). Shared by the manual "next"
// button and the autoplay-on-"ended" handler below, so shuffle/loop behave
// identically whether the user skips or a track just finishes on its own.
function nextIndex() {
  if (state.shuffle) {
    if (state.shufflePosition < state.shuffleOrder.length - 1) {
      state.shufflePosition += 1;
      return state.shuffleOrder[state.shufflePosition];
    }
    if (!state.loop) return -1;
    // The whole shuffled order just played through - reshuffle for the
    // next lap instead of repeating the exact same order again.
    state.shuffleOrder = shuffledIndices(state.tracks.length);
    state.shufflePosition = 0;
    return state.shuffleOrder[0];
  }
  if (state.currentIndex < state.tracks.length - 1) return state.currentIndex + 1;
  return state.loop ? 0 : -1;
}

function previousIndex() {
  if (state.shuffle) {
    if (state.shufflePosition > 0) {
      state.shufflePosition -= 1;
      return state.shuffleOrder[state.shufflePosition];
    }
    if (!state.loop) return -1;
    state.shufflePosition = state.shuffleOrder.length - 1;
    return state.shuffleOrder[state.shufflePosition];
  }
  if (state.currentIndex > 0) return state.currentIndex - 1;
  return state.loop ? state.tracks.length - 1 : -1;
}

audio.addEventListener('play', () => { state.isPlaying = true; });
audio.addEventListener('pause', () => { state.isPlaying = false; });
audio.addEventListener('timeupdate', () => { state.currentTime = audio.currentTime; });
audio.addEventListener('loadedmetadata', () => { state.duration = audio.duration; });
audio.addEventListener('ended', () => {
  const index = nextIndex();
  if (index === -1) {
    // eslint-disable-next-line no-use-before-define
    stopPlayback();
  } else {
    state.currentIndex = index;
    loadCurrentTrack(true);
  }
});

export function playAlbum(audiobook, tracks, startIndex = 0) {
  state.audiobookId = audiobook.id;
  state.audiobookTitle = audiobook.title;
  state.collection = audiobook.collection;
  state.coverUri = audiobook.cover_uri;
  state.tracks = tracks;
  state.currentIndex = startIndex;
  if (state.shuffle) reshuffleFrom(startIndex);
  loadCurrentTrack(true);
}

export function togglePlayPause() {
  if (!state.audiobookId) return;
  if (audio.paused) {
    audio.play().catch(() => {});
  } else {
    audio.pause();
  }
}

export function playNext() {
  const index = nextIndex();
  if (index === -1) return;
  state.currentIndex = index;
  loadCurrentTrack(true);
}

export function playPrevious() {
  const index = previousIndex();
  if (index === -1) return;
  state.currentIndex = index;
  loadCurrentTrack(true);
}

export function toggleLoop() {
  state.loop = !state.loop;
}

export function toggleShuffle() {
  state.shuffle = !state.shuffle;
  if (state.shuffle) reshuffleFrom(state.currentIndex);
}

export function setVolume(value) {
  const clamped = Math.min(Math.max(value, 0), 1);
  audio.volume = clamped;
  state.volume = clamped;
}

export function playTrackAt(index) {
  if (index < 0 || index >= state.tracks.length || index === state.currentIndex) return;
  state.currentIndex = index;
  if (state.shuffle) {
    const position = state.shuffleOrder.indexOf(index);
    state.shufflePosition = position === -1 ? 0 : position;
  }
  loadCurrentTrack(true);
}

export function seekTo(fraction) {
  if (!audio.duration) return;
  audio.currentTime = Math.min(Math.max(fraction, 0), 1) * audio.duration;
}

export function seekBy(deltaSeconds) {
  if (!audio.duration) return;
  audio.currentTime = Math.min(Math.max(audio.currentTime + deltaSeconds, 0), audio.duration);
}

export function stopPlayback() {
  audio.pause();
  audio.removeAttribute('src');
  state.audiobookId = null;
  state.audiobookTitle = '';
  state.collection = '';
  state.coverUri = null;
  state.tracks = [];
  state.currentIndex = 0;
  state.currentTime = 0;
  state.duration = 0;
  state.shuffleOrder = [];
  state.shufflePosition = 0;
}

export default state;
