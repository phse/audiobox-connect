<template>
  <div class="tile" @click="$emit('click')">
    <div class="tile-image" :class="{ 'menu-open': menuOpen }">
      <img v-if="cover" :src="cover" :alt="title" loading="lazy" decoding="async" />
      <div v-else class="tile-placeholder">
        <span>{{ title }}</span>
      </div>
      <div v-if="listened" class="tile-listened-badge" :title="$t('tile.listened')">✓</div>
      <div v-if="trackCount !== null" class="tile-hover-info">
        {{ $t('tile.tracks', { n: trackCount }) }}
        <span v-if="totalDuration">· {{ formatDuration(totalDuration) }}</span>
      </div>
      <div v-if="isActive" class="tile-playing-overlay">
        <span class="eq-bar" :class="{ paused: !isPlaying }"></span>
        <span class="eq-bar" :class="{ paused: !isPlaying }"></span>
        <span class="eq-bar" :class="{ paused: !isPlaying }"></span>
        <span class="eq-bar" :class="{ paused: !isPlaying }"></span>
      </div>
      <button
        v-if="menuKind === 'audiobook'"
        type="button"
        class="tile-play-btn"
        :aria-label="isPlaying ? $t('common.pause') : $t('tile.playAlbum')"
        @click.stop="$emit('play-toggle')"
      >
        <svg v-if="isPlaying" viewBox="0 0 16 16" width="14" height="14" fill="currentColor">
          <rect x="3" y="2" width="3.4" height="12" rx="1" />
          <rect x="9.6" y="2" width="3.4" height="12" rx="1" />
        </svg>
        <svg v-else viewBox="0 0 16 16" width="14" height="14" fill="currentColor">
          <path d="M4 2v12l10-6z" />
        </svg>
      </button>
      <TileMenu
        v-if="menuKind"
        :kind="menuKind"
        :id="menuId"
        :title="title"
        :cover-uri="cover"
        :renamable="renamable"
        :hidden="hidden"
        :listened="listened"
        :collections="collections"
        @changed="$emit('menu-changed', $event)"
        @open-change="menuOpen = $event"
      />
    </div>
    <div class="tile-title" :title="title">{{ title }}</div>
    <div v-if="subtitle" class="tile-subtitle">{{ subtitle }}</div>
  </div>
</template>

<script>
import TileMenu from './TileMenu.vue';
import { formatDuration } from '../api';

export default {
  components: { TileMenu },
  props: {
    title: { type: String, required: true },
    cover: { type: String, default: null },
    subtitle: { type: String, default: null },
    listened: { type: Boolean, default: false },
    menuKind: { type: String, default: null }, // 'audiobook' | 'collection' | null (no menu)
    menuId: { type: String, default: null },
    renamable: { type: Boolean, default: true },
    hidden: { type: Boolean, default: false },
    collections: { type: Array, default: () => [] },
    trackCount: { type: Number, default: null },
    totalDuration: { type: Number, default: null },
    isPlaying: { type: Boolean, default: false },
    // True whenever this album is the one loaded in the player (playing or
    // paused) - keeps the cover veiled while paused; only actually stopping
    // playback (banner's X) clears it and un-veils the cover again.
    isActive: { type: Boolean, default: false },
  },
  data() {
    return {
      menuOpen: false,
    };
  },
  methods: {
    formatDuration,
  },
};
</script>

<style scoped>
.tile {
  cursor: pointer;
  margin-bottom: 1rem;
}
.tile-image {
  position: relative;
  width: 100%;
  aspect-ratio: 1 / 1;
  background: #55595c;
  border-radius: 6px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.2);
  transition: transform 0.1s ease-in-out;
}
.tile:hover .tile-image {
  transform: scale(1.03);
}
.tile-image.menu-open {
  /* Explicit (non-auto) z-index promotes this tile above sibling tiles in
     the shared stacking context, so its open popover isn't painted behind
     a neighboring tile's cover image. Also drop the hover scale while open
     so the popover's position (anchored to the unscaled toggle button)
     doesn't drift. */
  z-index: 20;
  transform: none !important;
}
.tile:hover ::v-deep .tile-menu-toggle {
  opacity: 1;
}
.tile-image img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  border-radius: 6px;
}
.tile-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #eceeef;
  font-size: 0.75rem;
  text-align: center;
  padding: 0.5rem;
  border-radius: 6px;
}
.tile-listened-badge {
  position: absolute;
  top: 6px;
  right: 6px;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: #28a745;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.8rem;
  font-weight: 700;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.4);
}
.tile-title {
  margin-top: 0.4rem;
  font-size: 0.85rem;
  font-weight: 600;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  line-height: 1.2em;
  max-height: 2.4em;
}
.tile-hover-info {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  padding: 0.3rem 0.5rem;
  background: linear-gradient(transparent, rgba(0, 0, 0, 0.75));
  color: #fff;
  font-size: 0.7rem;
  border-radius: 0 0 6px 6px;
  opacity: 0;
  transition: opacity 0.15s ease-in-out;
  pointer-events: none;
}
.tile:hover .tile-hover-info {
  opacity: 1;
}
.tile-play-btn {
  position: absolute;
  bottom: 6px;
  right: 6px;
  width: 28px;
  height: 28px;
  border: none;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.6);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.4);
  z-index: 5;
  outline: none;
}
.tile-play-btn:hover {
  background: rgba(14, 128, 116, 0.9);
}
.tile-playing-overlay {
  position: absolute;
  inset: 0;
  background: rgba(30, 30, 30, 0.75);
  border-radius: 6px;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  gap: 3px;
  padding-top: 40%;
  padding-bottom: 40%;
  z-index: 4;
}
.eq-bar {
  width: 4px;
  height: 20%;
  background: #fff;
  border-radius: 2px;
  animation: eq-bounce 1.5s ease-in-out infinite;
}
.eq-bar.paused {
  animation-play-state: paused;
}
.eq-bar:nth-child(1) {
  animation-delay: 0s;
}
.eq-bar:nth-child(2) {
  animation-delay: 0.2s;
}
.eq-bar:nth-child(3) {
  animation-delay: 0.4s;
}
.eq-bar:nth-child(4) {
  animation-delay: 0.1s;
}
@keyframes eq-bounce {
  0%, 100% {
    height: 20%;
  }
  50% {
    height: 85%;
  }
}
.tile-subtitle {
  font-size: 0.75rem;
  color: #6c757d;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
