<template>
  <div class="modal-backdrop-custom" @click.self="$emit('close')">
    <div class="modal-box">
      <div class="modal-header-custom">
        <button
          type="button"
          class="modal-close"
          :aria-label="$t('common.close')"
          @click="$emit('close')"
        >
          &times;
        </button>
        <div class="now-playing-header-row">
          <img v-if="cover" :src="cover" :alt="state.audiobookTitle" class="modal-cover" />
          <div class="now-playing-header-info">
            <h5 class="mb-0">{{ state.audiobookTitle }}</h5>
            <div v-if="state.collection" class="text-muted small">{{ state.collection }}</div>
          </div>
        </div>

        <div class="now-playing-progress" @click="onSeek">
          <div class="now-playing-progress-fill" :style="{ width: progressPercent + '%' }"></div>
        </div>
        <div class="now-playing-time text-muted">
          {{ formatClock(state.currentTime) }} / {{ formatClock(state.duration) }}
        </div>

        <div class="now-playing-controls">
          <button
            type="button"
            class="now-playing-toggle"
            :class="{ active: state.shuffle }"
            :aria-label="$t('player.shuffle')"
            :aria-pressed="state.shuffle"
            @click="toggleShuffle"
          >
            <svg viewBox="0 0 16 16" width="15" height="15" fill="none">
              <path
                d="M1 3.5h2.8L10.5 12.5H14M10.2 3.5H14M1 12.5h2.8L7 8"
                stroke="currentColor"
                stroke-width="1.4"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
              <path
                d="M12 1.8L14 3.5L12 5.2M12 10.8L14 12.5L12 14.2"
                stroke="currentColor"
                stroke-width="1.4"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </button>
          <button
            type="button"
            :disabled="!state.loop && isAtStart"
            :aria-label="$t('player.previous')"
            @click="playPrevious"
          >
            <svg viewBox="0 0 16 16" width="16" height="16" fill="currentColor">
              <rect x="2.5" y="2" width="2" height="12" rx="0.5" />
              <path d="M13.5 2v12L4.5 8z" />
            </svg>
          </button>
          <button
            type="button"
            class="now-playing-playpause"
            :aria-label="state.isPlaying ? $t('common.pause') : $t('common.play')"
            @click="togglePlayPause"
          >
            <svg
              v-if="state.isPlaying"
              viewBox="0 0 16 16"
              width="20"
              height="20"
              fill="currentColor"
            >
              <rect x="3" y="2" width="3.4" height="12" rx="1" />
              <rect x="9.6" y="2" width="3.4" height="12" rx="1" />
            </svg>
            <svg v-else viewBox="0 0 16 16" width="20" height="20" fill="currentColor">
              <path d="M4 2v12l10-6z" />
            </svg>
          </button>
          <button
            type="button"
            :disabled="!state.loop && isAtEnd"
            :aria-label="$t('player.next')"
            @click="playNext"
          >
            <svg viewBox="0 0 16 16" width="16" height="16" fill="currentColor">
              <rect x="11.5" y="2" width="2" height="12" rx="0.5" />
              <path d="M2.5 2v12L11.5 8z" />
            </svg>
          </button>
          <button
            type="button"
            class="now-playing-toggle"
            :class="{ active: state.loop }"
            :aria-label="$t('player.repeat')"
            :aria-pressed="state.loop"
            @click="toggleLoop"
          >
            <svg viewBox="0 0 16 16" width="15" height="15" fill="none">
              <path
                d="M2 8a5 5 0 0 1 5-5h5M12 3v3M12 3H9"
                stroke="currentColor"
                stroke-width="1.4"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
              <path
                d="M14 8a5 5 0 0 1-5 5H4M4 13v-3M4 13h3"
                stroke="currentColor"
                stroke-width="1.4"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </button>
          <span ref="volumeWrap" class="now-playing-volume-wrap" @click.stop>
            <button
              type="button"
              class="now-playing-toggle"
              :class="{ active: showVolumeSlider }"
              :aria-label="$t('player.volume')"
              :aria-pressed="showVolumeSlider"
              @click="toggleVolumeSlider"
            >
              <svg viewBox="0 0 16 16" width="15" height="15" fill="currentColor">
                <path d="M2 6v4h2.5L8 12.5v-9L4.5 6H2z" />
                <path
                  d="M10.3 5.3a3.5 3.5 0 0 1 0 5.4"
                  stroke="currentColor"
                  stroke-width="1.3"
                  fill="none"
                  stroke-linecap="round"
                />
              </svg>
            </button>
            <div v-if="showVolumeSlider" class="now-playing-volume-popover">
              <input
                type="range"
                min="0"
                max="1"
                step="0.01"
                class="now-playing-volume-slider"
                :value="state.volume"
                :aria-label="$t('player.volume')"
                @input="onVolumeInput"
              />
            </div>
          </span>
        </div>
      </div>

      <div class="modal-body-custom">
        <ul class="track-list">
          <li
            v-for="(track, index) in state.tracks"
            :key="track.index"
            class="track-row"
            :class="{ 'track-row-active': index === state.currentIndex }"
            @click="playTrackAt(index)"
          >
            <span class="track-number">
              <svg
                v-if="index === state.currentIndex"
                class="track-playing-icon"
                viewBox="0 0 16 16"
                width="12"
                height="12"
                fill="currentColor"
              >
                <path d="M4 2v12l10-6z" />
              </svg>
              <template v-else>{{ index + 1 }}</template>
            </span>
            <MarqueeText :text="track.title" class="track-title" />
            <span class="text-muted track-duration">{{ formatClock(track.duration) }}</span>
          </li>
        </ul>
      </div>
    </div>
  </div>
</template>

<script>
import state, {
  togglePlayPause, playNext, playPrevious, playTrackAt, seekTo, seekBy,
  toggleLoop, toggleShuffle, setVolume,
} from '../store/playerStore';
import { coverUrl, formatClock } from '../api';
import MarqueeText from './MarqueeText.vue';

export default {
  components: { MarqueeText },
  data() {
    return { state, showVolumeSlider: false };
  },
  computed: {
    cover() {
      return coverUrl(state.coverUri);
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
  mounted() {
    document.body.style.overflow = 'hidden';
    window.addEventListener('keydown', this.onKeydown);
  },
  beforeDestroy() {
    document.body.style.overflow = '';
    window.removeEventListener('keydown', this.onKeydown);
    document.removeEventListener('click', this.onDocumentClick, true);
  },
  methods: {
    formatClock,
    togglePlayPause,
    playNext,
    playPrevious,
    playTrackAt,
    toggleLoop,
    toggleShuffle,
    onSeek(event) {
      const rect = event.currentTarget.getBoundingClientRect();
      seekTo((event.clientX - rect.left) / rect.width);
    },
    onVolumeInput(event) {
      setVolume(event.target.valueAsNumber);
    },
    toggleVolumeSlider() {
      this.showVolumeSlider = !this.showVolumeSlider;
      if (this.showVolumeSlider) {
        document.addEventListener('click', this.onDocumentClick, true);
      } else {
        document.removeEventListener('click', this.onDocumentClick, true);
      }
    },
    onDocumentClick(event) {
      if (this.$refs.volumeWrap && !this.$refs.volumeWrap.contains(event.target)) {
        this.showVolumeSlider = false;
        document.removeEventListener('click', this.onDocumentClick, true);
      }
    },
    onKeydown(event) {
      // Don't hijack arrow/space keys while the volume slider (or anything
      // else focusable) has its own native handling for them.
      if (event.target.tagName === 'INPUT') return;
      if (event.code === 'Space') {
        event.preventDefault();
        togglePlayPause();
      } else if (event.code === 'ArrowLeft') {
        event.preventDefault();
        seekBy(-10);
      } else if (event.code === 'ArrowRight') {
        event.preventDefault();
        seekBy(10);
      }
    },
  },
};
</script>

<style scoped>
.modal-backdrop-custom {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1060;
  padding: 1rem;
}
.modal-box {
  /* Explicit reset: this modal is mounted inside PlayBanner, whose green
     background sets color:#fff for its own text - CSS color inheritance
     follows the DOM tree, not the fixed-position visual placement, so
     without this every element here without its own color would otherwise
     inherit white-on-white from that ancestor. */
  color: #212529;
  background: #fff;
  border-radius: 8px;
  max-width: 420px;
  width: 100%;
  max-height: 85vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.modal-header-custom {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  padding: 1rem;
  border-bottom: 1px solid #dee2e6;
}
.now-playing-header-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  text-align: left;
  /* Leaves room so the row's text doesn't run under the close button. */
  padding-right: 1.5rem;
}
.now-playing-header-info {
  flex: 1 1 auto;
  min-width: 0;
}
.modal-cover {
  width: 56px;
  height: 56px;
  object-fit: cover;
  border-radius: 4px;
  flex-shrink: 0;
}
.modal-close {
  position: absolute;
  top: 0.5rem;
  right: 0.5rem;
  background: none;
  border: none;
  font-size: 1.3rem;
  line-height: 1;
  cursor: pointer;
  color: #6c757d;
  padding: 0 0.25rem;
  outline: none;
}
.now-playing-progress {
  width: 100%;
  height: 6px;
  border-radius: 3px;
  background: #eef2f2;
  cursor: pointer;
  margin-top: 0.5rem;
}
.now-playing-progress-fill {
  height: 100%;
  border-radius: 3px;
  background: #0e8074;
  pointer-events: none;
}
.now-playing-time {
  font-size: 0.75rem;
  text-align: center;
}
.now-playing-controls {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.6rem;
  margin-top: 0.4rem;
}
.now-playing-controls button {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border: none;
  border-radius: 50%;
  background: #eef2f2;
  color: #0e8074;
  cursor: pointer;
  padding: 0;
  outline: none;
}
.now-playing-controls button:disabled {
  opacity: 0.4;
  cursor: default;
}
.now-playing-controls button:hover:not(:disabled) {
  background: #e0eae9;
}
.now-playing-playpause {
  width: 44px !important;
  height: 44px !important;
  background: #0e8074 !important;
  color: #fff !important;
}
.now-playing-playpause:hover:not(:disabled) {
  background: #0b6a60 !important;
}
.now-playing-controls .now-playing-toggle {
  background: none;
  color: #9aa5a4;
}
.now-playing-controls .now-playing-toggle:hover {
  background: #eef2f2;
}
.now-playing-controls .now-playing-toggle.active {
  color: #0e8074;
  background: #eaf6f4;
}
.now-playing-volume-wrap {
  position: relative;
}
.now-playing-volume-popover {
  position: absolute;
  bottom: 44px;
  right: 0;
  display: flex;
  justify-content: center;
  padding: 0.75rem 0.6rem;
  background: #fff;
  border: 1px solid #dde3e2;
  border-radius: 8px;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.15);
}
.now-playing-volume-slider {
  writing-mode: vertical-lr;
  direction: rtl;
  width: 6px;
  height: 90px;
  accent-color: #0e8074;
  cursor: pointer;
}
.modal-body-custom {
  padding: 1rem;
  overflow-y: auto;
}
.track-list {
  padding-left: 0;
  list-style: none;
  margin: 0;
  font-size: 0.85rem;
}
.track-row {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 0.4rem 0.5rem;
  border-bottom: 1px solid #f1f3f4;
  cursor: pointer;
  border-radius: 4px;
}
.track-row:last-child {
  border-bottom: none;
}
.track-row:hover {
  background: #f8f9fa;
}
.track-row-active {
  background: #eaf6f4;
  color: #0e8074;
  font-weight: 600;
}
.track-number {
  flex-shrink: 0;
  width: 18px;
  text-align: center;
  color: #9aa5a4;
  font-size: 0.8rem;
}
.track-row-active .track-number {
  color: #0e8074;
  display: flex;
  align-items: center;
  justify-content: center;
}
.track-title {
  flex: 1 1 auto;
  min-width: 0;
}
.track-duration {
  flex-shrink: 0;
  font-size: 0.8rem;
}
</style>
