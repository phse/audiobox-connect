<template>
  <div class="modal-backdrop-custom" @click.self="$emit('close')">
    <div class="modal-box">
      <div class="modal-header-custom">
        <img v-if="cover" :src="cover" :alt="audiobook.title" class="modal-cover" />
        <div class="flex-grow-1">
          <h5 class="mb-0">{{ audiobook.title }}</h5>
          <div class="text-muted small">{{ audiobook.collection }}</div>
          <div v-if="audiobook.artist" class="text-muted small">{{ audiobook.artist }}</div>
        </div>
        <button
          type="button"
          class="listened-switch"
          role="switch"
          :aria-checked="listened"
          :class="{ on: listened }"
          @click="toggleListened"
        >
          <span class="listened-switch-track"><span class="listened-switch-thumb"></span></span>
          <span
            class="listened-switch-text"
          >{{ listened ? $t('upload.listened') : $t('upload.notListened') }}</span>
        </button>
      </div>

      <div class="modal-body-custom">
        <div v-if="loading" class="text-muted">{{ $t('upload.loadingTracks') }}</div>
        <template v-else>
          <div class="selection-bar">
            <span>
              <span
                v-html="$t('upload.selectedOf', {
                  selected: selectedIndexes.length, total: tracks.length,
                })"
              ></span>
              <span v-if="selectedDurationLabel">
                · <strong>{{ selectedDurationLabel }}</strong>
              </span>
            </span>
            <button type="button" class="btn btn-link btn-sm p-0" @click="toggleSelectAll">
              {{ allSelected ? $t('upload.deselectAll') : $t('upload.selectAll') }}
            </button>
          </div>
          <p v-if="lastUploadHint" class="last-upload-hint text-muted">{{ lastUploadHint }}</p>
          <ul class="track-list">
            <template v-for="group in groups">
              <li v-if="group.label" :key="`unit-${group.key}`" class="track-row unit-row">
                <label class="track-checkbox">
                  <input
                    type="checkbox"
                    :checked="unitState(group) === 'all'"
                    :indeterminate.prop="unitState(group) === 'some'"
                    :aria-label="$t('upload.selectUnit', { label: group.label })"
                    @change="toggleUnit(group)"
                  />
                </label>
                <button
                  type="button"
                  class="unit-toggle"
                  :aria-expanded="isExpanded(group) ? 'true' : 'false'"
                  @click="toggleExpanded(group)"
                >
                  <svg
                    viewBox="0 0 16 16" class="unit-chevron" :class="{ open: isExpanded(group) }"
                    fill="none" stroke="currentColor" stroke-width="2"
                    stroke-linecap="round" stroke-linejoin="round"
                  ><path d="M6 3l5 5-5 5" /></svg>
                  <span class="track-title">{{ group.label }}</span>
                </button>
                <span class="track-duration text-muted">
                  {{ selectedCount(group) }}/{{ group.indexes.length }}
                  · {{ formatClock(group.duration) }}
                </span>
              </li>
              <template v-if="!group.label || isExpanded(group)">
                <li
                  v-for="track in groupTracks(group)"
                  :key="track.index"
                  class="track-row"
                  :class="{ 'track-nested': group.label }"
                >
                  <label class="track-checkbox">
                    <input v-model="selectedIndexes" type="checkbox" :value="track.index" />
                  </label>
                  <MarqueeText :text="shortTitle(track, group)" class="track-title" />
                  <span class="track-duration text-muted">{{ formatClock(track.duration) }}</span>
                  <button
                    type="button"
                    class="track-play-btn"
                    :class="isTrackPlaying(track) ? 'is-playing' : 'is-idle'"
                    :aria-label="isTrackPlaying(track) ? $t('common.pause') : $t('upload.preview')"
                    @click="togglePreview(track)"
                  >
                    <svg v-if="isTrackPlaying(track)" viewBox="0 0 16 16" fill="currentColor">
                      <rect x="3" y="2" width="3.4" height="12" rx="1" />
                      <rect x="9.6" y="2" width="3.4" height="12" rx="1" />
                    </svg>
                    <svg v-else viewBox="0 0 16 16" fill="currentColor">
                      <path d="M4 2v12l10-6z" />
                    </svg>
                  </button>
                </li>
              </template>
            </template>
          </ul>

          <p class="mb-2 mt-3">{{ $t('upload.whichTonie') }}</p>
          <div class="tonie-list">
            <button
              v-for="tonie in tonies"
              :key="tonie.id"
              type="button"
              class="tonie-option"
              :class="{
                selected: selectedTonieId === tonie.id,
                'tonie-option-tight': !fitsOnTonie(tonie, 'append'),
              }"
              @click="selectedTonieId = tonie.id"
            >
              <img v-if="tonie.image" :src="tonie.image" :alt="tonie.name" />
              <span class="tonie-option-info">
                <span>{{ tonie.name }}</span>
                <span class="text-muted tonie-option-meta">
                  {{ $t('upload.free', { duration: formatDuration(tonie.seconds_remaining) }) }}
                </span>
              </span>
            </button>
          </div>

          <div class="tonie-warning-area">
            <p
              v-if="selectedTonie && !fitsOnTonie(selectedTonie, 'append')"
              class="tonie-warning mb-0"
            >
              {{ $t('upload.appendTooBig', {
                tonie: selectedTonie.name,
                free: formatDuration(selectedTonie.seconds_remaining),
                selected: formatDuration(selectedDuration),
              }) }}
            </p>
            <p
              v-else-if="selectedTonie && !fitsOnTonie(selectedTonie, 'replace')"
              class="tonie-warning mb-0"
            >
              {{ $t('upload.replaceTooBig', {
                tonie: selectedTonie.name,
                capacity: formatDuration(selectedTonieCapacity),
                selected: formatDuration(selectedDuration),
              }) }}
            </p>
          </div>
        </template>
      </div>

      <div class="modal-footer-custom">
        <button
          type="button"
          class="btn btn-secondary"
          @click="$emit('close')"
        >{{ $t('common.cancel') }}</button>
        <div v-if="selectedTonieId" class="modal-footer-actions">
          <button
            type="button"
            class="btn btn-outline-primary"
            :disabled="!canUpload || !fitsOnTonie(selectedTonie, 'append')"
            :title="$t('upload.appendTitle')"
            @click="upload('append')"
          >{{ $t('upload.append') }}</button>
          <button
            type="button"
            class="btn btn-primary"
            :disabled="!canUpload || !fitsOnTonie(selectedTonie, 'replace')"
            :title="$t('upload.replaceTitle')"
            @click="upload('replace')"
          >{{ $t('upload.replace') }}</button>
        </div>
      </div>

      <audio
        ref="previewAudio"
        @play="isPlaying = true"
        @pause="isPlaying = false"
        @ended="onPreviewEnded"
      ></audio>
    </div>
  </div>
</template>

<script>
import {
  fetchAudiobookDetail, coverUrl, extractErrorMessage, setListened, formatDuration, formatClock,
  trackAudioUrl,
} from '../api';
import { startUpload } from '../store/uploadStore';
import { locale } from '../i18n';
import MarqueeText from './MarqueeText.vue';

export default {
  components: { MarqueeText },
  props: {
    audiobook: { type: Object, required: true },
    tonies: { type: Array, required: true },
  },
  data() {
    return {
      loading: true,
      tracks: [],
      units: [],
      nextUnits: null,
      expanded: [],
      selectedIndexes: [],
      selectedTonieId: null,
      previewingIndex: null,
      isPlaying: false,
      listened: !!this.audiobook.listened,
    };
  },
  computed: {
    cover() {
      return coverUrl(this.audiobook.cover_uri);
    },
    selectedDuration() {
      return this.tracks
        .filter((t) => this.selectedIndexes.includes(t.index))
        .reduce((sum, t) => sum + (t.duration || 0), 0);
    },
    selectedDurationLabel() {
      return this.selectedDuration ? formatDuration(this.selectedDuration) : null;
    },
    tracksByIndex() {
      return Object.fromEntries(this.tracks.map((t) => [t.index, t]));
    },
    // Units (stories, advent days) as collapsible groups; without units one plain list.
    groups() {
      if (this.units.length) return this.units.map((u) => ({ ...u, key: u.indexes[0] }));
      return [{ key: 'all', label: null, indexes: this.tracks.map((t) => t.index) }];
    },
    lastUploadHint() {
      const next = this.nextUnits;
      if (!next || !next.last_upload || !next.last_units.length) return null;
      const labels = next.last_units;
      const what = labels.length > 2
        ? this.$t('upload.rangeTo', { first: labels[0], last: labels[labels.length - 1] })
        : labels.join(', ');
      const when = new Date(next.last_upload.at).toLocaleDateString(locale, {
        weekday: 'short', day: 'numeric', month: 'numeric',
      });
      return this.$t('upload.lastHint', { what, when, tonie: next.last_upload.tonie_name });
    },
    selectedTonie() {
      return this.tonies.find((t) => t.id === this.selectedTonieId) || null;
    },
    canUpload() {
      return !!this.selectedTonieId && !this.loading && this.selectedIndexes.length > 0;
    },
    allSelected() {
      return this.tracks.length > 0 && this.selectedIndexes.length === this.tracks.length;
    },
    selectedTonieCapacity() {
      if (!this.selectedTonie) return 0;
      return this.selectedTonie.seconds_present + this.selectedTonie.seconds_remaining;
    },
  },
  async created() {
    try {
      const detail = await fetchAudiobookDetail(this.audiobook.id);
      this.tracks = detail.tracks;
      this.units = detail.units || [];
      this.nextUnits = detail.next_units || null;
      // With units only the next one is preselected (after the one uploaded last).
      this.selectedIndexes = this.nextUnits && this.nextUnits.indexes.length
        ? [...this.nextUnits.indexes]
        : detail.tracks.map((t) => t.index);
    } catch (error) {
      // eslint-disable-next-line no-console
      console.error(extractErrorMessage(error));
    } finally {
      this.loading = false;
    }
  },
  mounted() {
    document.body.style.overflow = 'hidden';
  },
  beforeDestroy() {
    this.stopPreview();
    document.body.style.overflow = '';
  },
  methods: {
    formatDuration,
    formatClock,
    fitsOnTonie(tonie, mode) {
      if (!tonie || !this.selectedDuration) return true;
      const available = mode === 'replace'
        ? tonie.seconds_present + tonie.seconds_remaining
        : tonie.seconds_remaining;
      return this.selectedDuration <= available;
    },
    groupTracks(group) {
      return group.indexes.map((i) => this.tracksByIndex[i]).filter(Boolean);
    },
    // Below its unit a track is listed by the short name the server derived ("Teil 02").
    shortTitle(track, group) {
      const position = group.short_titles ? group.indexes.indexOf(track.index) : -1;
      return (position >= 0 && group.short_titles[position]) || track.title || '';
    },
    isExpanded(group) {
      return this.expanded.includes(group.key);
    },
    toggleExpanded(group) {
      this.expanded = this.isExpanded(group)
        ? this.expanded.filter((k) => k !== group.key)
        : [...this.expanded, group.key];
    },
    selectedCount(group) {
      return group.indexes.filter((i) => this.selectedIndexes.includes(i)).length;
    },
    unitState(unit) {
      const selected = this.selectedCount(unit);
      if (selected === 0) return 'none';
      return selected === unit.indexes.length ? 'all' : 'some';
    },
    toggleUnit(unit) {
      const others = this.selectedIndexes.filter((i) => !unit.indexes.includes(i));
      const next = this.unitState(unit) === 'all' ? others : [...others, ...unit.indexes];
      // Keep playing order - the upload sorts too, but the list stays readable.
      this.selectedIndexes = next.sort((a, b) => a - b);
    },
    toggleSelectAll() {
      this.selectedIndexes = this.allSelected ? [] : this.tracks.map((t) => t.index);
    },
    isTrackPlaying(track) {
      return this.previewingIndex === track.index && this.isPlaying;
    },
    togglePreview(track) {
      const audio = this.$refs.previewAudio;
      if (this.previewingIndex === track.index) {
        // Same track already loaded - toggle real pause/resume, keeping
        // playback position (reassigning `src` below would restart it).
        if (audio.paused) {
          audio.play();
        } else {
          audio.pause();
        }
        return;
      }
      audio.src = trackAudioUrl(this.audiobook.id, track.index);
      audio.play();
      this.previewingIndex = track.index;
    },
    stopPreview() {
      const audio = this.$refs.previewAudio;
      if (audio) {
        audio.pause();
        audio.removeAttribute('src');
      }
      this.previewingIndex = null;
    },
    onPreviewEnded() {
      this.previewingIndex = null;
      this.isPlaying = false;
    },
    upload(mode) {
      const tonie = this.tonies.find((t) => t.id === this.selectedTonieId);
      this.stopPreview();
      startUpload(this.audiobook, tonie, { trackIndexes: [...this.selectedIndexes], mode });
      this.$emit('close');
    },
    async toggleListened() {
      const next = !this.listened;
      try {
        await setListened(this.audiobook.id, next);
        this.listened = next;
        this.$emit('listened-changed', { id: this.audiobook.id, listened: next });
      } catch (error) {
        // eslint-disable-next-line no-console
        console.error(extractErrorMessage(error));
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
  z-index: 1050;
  padding: 1rem;
}
.modal-box {
  background: #fff;
  border-radius: 8px;
  max-width: 480px;
  width: 100%;
  max-height: 85vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.modal-header-custom {
  display: flex;
  gap: 0.75rem;
  align-items: center;
  padding: 1rem;
  border-bottom: 1px solid #dee2e6;
}
.listened-switch {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  flex-shrink: 0;
  border: none;
  background: none;
  cursor: pointer;
  padding: 0;
}
.listened-switch-track {
  position: relative;
  width: 34px;
  height: 20px;
  border-radius: 999px;
  background: #ced4da;
  transition: background-color 0.15s ease-in-out;
}
.listened-switch.on .listened-switch-track {
  background: #28a745;
}
.listened-switch-thumb {
  position: absolute;
  top: 2px;
  left: 2px;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: #fff;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.3);
  transition: transform 0.15s ease-in-out;
}
.listened-switch.on .listened-switch-thumb {
  transform: translateX(14px);
}
.listened-switch-text {
  font-size: 0.75rem;
  color: #6c757d;
  white-space: nowrap;
  /* Fixed width (sized for the longer "Nicht gehört") so the switch itself
     doesn't shift position when the label text changes length on toggle. */
  width: 5.4rem;
  text-align: left;
}
.listened-switch.on .listened-switch-text {
  color: #28a745;
}
.modal-cover {
  width: 56px;
  height: 56px;
  object-fit: cover;
  border-radius: 4px;
}
.modal-body-custom {
  padding: 1rem;
  overflow-y: auto;
}
.modal-footer-custom {
  padding: 1rem;
  border-top: 1px solid #dee2e6;
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
}
.modal-footer-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.5rem;
}
.track-list {
  max-height: 45vh;
  overflow-y: auto;
  padding-left: 0;
  list-style: none;
  font-size: 0.85rem;
}
.track-row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.2rem 0;
}
.track-checkbox {
  display: flex;
  margin: 0;
}
.selection-bar {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 0.5rem;
  margin-bottom: 0.5rem;
}
.unit-row {
  font-weight: 600;
}
.last-upload-hint {
  font-size: 0.8rem;
  margin: -0.25rem 0 0.5rem;
}
.unit-toggle {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 0.25rem;
  padding: 0;
  border: none;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}
.unit-chevron {
  flex-shrink: 0;
  width: 12px;
  height: 12px;
  transition: transform 0.15s;
}
.unit-chevron.open {
  transform: rotate(90deg);
}
.track-nested {
  padding-left: 1.5rem;
}
.track-title {
  flex: 1 1 auto;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.track-duration {
  flex-shrink: 0;
  font-size: 0.75rem;
}
.track-play-btn {
  flex-shrink: 0;
  width: 22px;
  height: 22px;
  line-height: 1;
  border: none;
  border-radius: 50%;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  color: #fff;
  outline: none;
}
.track-play-btn svg {
  width: 9px;
  height: 9px;
}
.track-play-btn.is-idle {
  background: #007bff;
}
.track-play-btn.is-playing {
  background: #dc3545;
}
/* Coarse pointer = touch (finger, not mouse/trackpad) - grow the tap target
   towards the ~44px minimum touch size and give it more breathing room in
   the row, without bloating the row on desktop where a precise pointer
   makes the smaller size perfectly usable. */
@media (pointer: coarse) {
  .track-row {
    gap: 0.85rem;
  }
  .track-play-btn {
    width: 34px;
    height: 34px;
  }
  .track-play-btn svg {
    width: 14px;
    height: 14px;
  }
}
.tonie-list {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
.tonie-option {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  border: 2px solid #dee2e6;
  background: #fff;
  border-radius: 6px;
  padding: 0.4rem 0.75rem;
  cursor: pointer;
}
.tonie-option.selected {
  border-color: #007bff;
  background: #eaf3ff;
}
.tonie-option img {
  width: 28px;
  height: 28px;
  object-fit: cover;
  border-radius: 50%;
}
.tonie-option-info {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  line-height: 1.2;
}
.tonie-option-meta {
  font-size: 0.75rem;
}
.tonie-option-tight .tonie-option-meta {
  color: #c0392b !important;
}
.tonie-warning-area {
  margin-top: 0.5rem;
  font-size: 0.85rem;
  line-height: 1.2em;
  /* Reserve two lines of height up front so a warning appearing/disappearing
     (e.g. while switching between tonies) doesn't shift the buttons below. */
  min-height: 2.4em;
}
.tonie-warning {
  color: #c0392b;
}
</style>
