<template>
  <div v-if="state.audiobookId" class="play-banner">
    <div class="play-banner-row">
      <button
        type="button"
        class="play-banner-tap-area"
        :aria-label="$t('player.openOverview')"
        @click="showNowPlaying = true"
      >
        <img v-if="cover" :src="cover" :alt="state.audiobookTitle" class="play-banner-cover" />
        <div class="play-banner-info">
          <MarqueeText :text="currentTrackTitle" class="play-banner-title" />
          <MarqueeText :text="subtitleText" class="play-banner-subtitle" />
        </div>
      </button>
      <div class="play-banner-counter">{{ state.currentIndex + 1 }}/{{ state.tracks.length }}</div>
      <div class="play-banner-controls">
        <button
          type="button"
          :disabled="!state.loop && isAtStart"
          :aria-label="$t('player.previous')"
          @click="playPrevious"
        >
          <svg viewBox="0 0 16 16" width="14" height="14" fill="currentColor">
            <rect x="2.5" y="2" width="2" height="12" rx="0.5" />
            <path d="M13.5 2v12L4.5 8z" />
          </svg>
        </button>
        <button
          type="button"
          class="play-banner-playpause"
          :aria-label="state.isPlaying ? $t('common.pause') : $t('common.play')"
          @click="togglePlayPause"
        >
          <svg
            v-if="state.isPlaying"
            viewBox="0 0 16 16"
            width="16"
            height="16"
            fill="currentColor"
          >
            <rect x="3" y="2" width="3.4" height="12" rx="1" />
            <rect x="9.6" y="2" width="3.4" height="12" rx="1" />
          </svg>
          <svg v-else viewBox="0 0 16 16" width="16" height="16" fill="currentColor">
            <path d="M4 2v12l10-6z" />
          </svg>
        </button>
        <button
          type="button"
          :disabled="!state.loop && isAtEnd"
          :aria-label="$t('player.next')"
          @click="playNext"
        >
          <svg viewBox="0 0 16 16" width="14" height="14" fill="currentColor">
            <rect x="11.5" y="2" width="2" height="12" rx="0.5" />
            <path d="M2.5 2v12L11.5 8z" />
          </svg>
        </button>
      </div>
      <button
        type="button"
        class="play-banner-close"
        :aria-label="$t('player.stop')"
        @click="stopPlayback"
      >
        &times;
      </button>
    </div>
    <div
      class="play-banner-progress"
      role="slider"
      tabindex="0"
      :aria-label="$t('player.position')"
      :aria-valuenow="Math.round(progressPercent)"
      aria-valuemin="0"
      aria-valuemax="100"
      @click="onSeek"
    >
      <div class="play-banner-progress-fill" :style="{ width: progressPercent + '%' }"></div>
    </div>

    <NowPlayingModal v-if="showNowPlaying" @close="showNowPlaying = false" />
  </div>
</template>

<script>
import state, {
  togglePlayPause, playNext, playPrevious, stopPlayback, seekTo,
} from '../store/playerStore';
import { coverUrl } from '../api';
import MarqueeText from './MarqueeText.vue';
import NowPlayingModal from './NowPlayingModal.vue';

export default {
  components: { MarqueeText, NowPlayingModal },
  data() {
    return { state, showNowPlaying: false };
  },
  computed: {
    cover() {
      return coverUrl(state.coverUri);
    },
    currentTrackTitle() {
      const track = state.tracks[state.currentIndex];
      return track ? track.title : '';
    },
    subtitleText() {
      return state.collection ? `${state.collection} · ${state.audiobookTitle}` : state.audiobookTitle;
    },
    progressPercent() {
      return state.duration ? (state.currentTime / state.duration) * 100 : 0;
    },
    isAtStart() {
      if (state.shuffle) return state.shufflePosition === 0;
      return state.currentIndex === 0;
    },
    isAtEnd() {
      if (state.shuffle) return state.shufflePosition >= state.shuffleOrder.length - 1;
      return state.currentIndex >= state.tracks.length - 1;
    },
  },
  methods: {
    togglePlayPause,
    playNext,
    playPrevious,
    stopPlayback,
    onSeek(event) {
      const rect = event.currentTarget.getBoundingClientRect();
      seekTo((event.clientX - rect.left) / rect.width);
    },
  },
};
</script>

<style scoped>
.play-banner {
  position: sticky;
  top: 0;
  z-index: 1040;
  background: #0e8074;
  color: #fff;
}
.play-banner-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.5rem 0.75rem;
}
.play-banner-tap-area {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  flex: 1 1 auto;
  min-width: 0;
  border: none;
  background: none;
  color: inherit;
  text-align: left;
  padding: 0;
  cursor: pointer;
  outline: none;
}
.play-banner-cover {
  width: 36px;
  height: 36px;
  object-fit: cover;
  border-radius: 4px;
  flex-shrink: 0;
}
.play-banner-info {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.play-banner-title {
  font-weight: 700;
  font-size: 0.9rem;
}
.play-banner-subtitle {
  font-size: 0.75rem;
  opacity: 0.85;
}
.play-banner-counter {
  flex-shrink: 0;
  font-size: 0.75rem;
  opacity: 0.85;
  white-space: nowrap;
}
.play-banner-controls {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  flex-shrink: 0;
}
.play-banner-controls button {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border: none;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.15);
  color: #fff;
  cursor: pointer;
  padding: 0;
  outline: none;
}
.play-banner-controls button:disabled {
  opacity: 0.4;
  cursor: default;
}
.play-banner-controls button:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.28);
}
.play-banner-playpause {
  width: 32px !important;
  height: 32px !important;
  background: rgba(255, 255, 255, 0.25) !important;
}
.play-banner-close {
  flex-shrink: 0;
  background: none;
  border: none;
  color: #fff;
  font-size: 1.4rem;
  line-height: 1;
  cursor: pointer;
  padding: 0 0.25rem;
  outline: none;
}
.play-banner-progress {
  height: 6px;
  background: rgba(255, 255, 255, 0.25);
  cursor: pointer;
  border-bottom: 2px solid #0e8074;
}
.play-banner-progress-fill {
  height: 100%;
  background: #fff;
  pointer-events: none;
}
</style>
