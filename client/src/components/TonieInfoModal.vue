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
        <img v-if="tonie.image" :src="tonie.image" :alt="tonie.name" class="modal-cover" />
        <NameEditor
          :value="tonie.name"
          :save="saveName"
          @saved="$emit('renamed', $event)"
        />
        <div class="text-muted small">
          {{ $t('mytonie.tracksFree', {
            tracks: $t('tile.tracks', { n: tonie.chapter_count }),
            free: formatDuration(tonie.seconds_remaining),
          }) }}
        </div>
        <button
          v-if="orderedChapters.length"
          type="button"
          class="clear-all-btn"
          :disabled="clearing"
          @click="clearAll"
        >{{ clearing ? $t('tonie.deleting') : $t('tonie.deleteAll') }}</button>
      </div>

      <div class="modal-body-custom">
        <p v-if="error" class="tonie-error">{{ error }}</p>
        <ul v-if="orderedChapters.length" ref="chapterList" class="chapter-list">
          <li
            v-for="(chapter, index) in orderedChapters"
            :key="chapter.id"
            class="chapter-row"
            :class="{ 'drag-active': dragIndex === index }"
          >
            <span
              class="chapter-handle"
              :aria-label="$t('tonie.dragHandle')"
              @pointerdown="startDrag(index, $event)"
            >
              <svg viewBox="0 0 16 16" fill="currentColor">
                <circle cx="5" cy="4" r="1.3" />
                <circle cx="11" cy="4" r="1.3" />
                <circle cx="5" cy="8" r="1.3" />
                <circle cx="11" cy="8" r="1.3" />
                <circle cx="5" cy="12" r="1.3" />
                <circle cx="11" cy="12" r="1.3" />
              </svg>
            </span>
            <MarqueeText :text="chapter.title" class="chapter-title" />
            <span v-if="chapter.transcoding" class="text-muted chapter-duration">
              {{ $t('tonie.processing') }}
            </span>
            <span v-else class="text-muted chapter-duration">
              {{ formatClock(chapter.seconds) }}
            </span>
            <button
              type="button"
              class="chapter-delete-btn"
              :aria-label="$t('tonie.deleteTrack')"
              :disabled="deletingId === chapter.id"
              @click="deleteChapter(chapter)"
            >
              <svg viewBox="0 0 16 16" fill="currentColor">
                <path d="M6 2h4l.4 1H13v1H3V3h2.6L6 2z" />
                <path d="M4.5 5h7l-.6 8.1a1 1 0 0 1-1 .9H6.1a1 1 0 0 1-1-.9L4.5 5z" />
              </svg>
            </button>
          </li>
        </ul>
        <p v-else class="text-muted mb-0">{{ $t('tonie.empty') }}</p>

        <section v-if="nextEpisode || nextMessage" class="tonie-section">
          <h6 class="section-title">{{ $t('tonie.nextEpisode') }}</h6>
          <div v-if="nextEpisode" class="history-row">
            <img v-if="nextCover" :src="nextCover" alt="" class="history-cover" />
            <span v-else class="history-cover history-cover-empty" />
            <span class="history-text">
              <MarqueeText :text="nextEpisode.title" class="history-title" />
              <span class="text-muted history-meta">{{ nextEpisode.collection }}</span>
            </span>
            <button
              type="button"
              class="history-btn"
              :disabled="uploadBusy"
              @click="upload(nextEpisode, null)"
            >
              <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"
                   stroke-linecap="round" stroke-linejoin="round">
                <path d="M8 11V3M4.5 6.5 8 3l3.5 3.5M3 13h10" />
              </svg>
              {{ $t('tonie.putOn') }}
            </button>
          </div>
          <p v-else class="text-muted small mb-0">{{ nextMessage }}</p>
        </section>

        <section v-if="history.length" class="tonie-section">
          <h6 class="section-title">{{ $t('tonie.history') }}</h6>
          <ul class="history-list">
            <li v-for="entry in history" :key="entry.id" class="history-row">
              <img
                v-if="entry.cover_uri"
                :src="coverUrl(entry.cover_uri)"
                alt=""
                class="history-cover"
              />
              <span v-else class="history-cover history-cover-empty" />
              <span class="history-text">
                <MarqueeText :text="entry.title" class="history-title" />
                <span class="text-muted history-meta">
                  {{ historyMeta(entry) }}
                </span>
              </span>
              <button
                v-if="entry.available"
                type="button"
                class="history-btn"
                :disabled="uploadBusy"
                :aria-label="$t('tonie.reupload')"
                :title="$t('tonie.reupload')"
                @click="reupload(entry)"
              >
                <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"
                     stroke-linecap="round" stroke-linejoin="round">
                  <path d="M13 8a5 5 0 1 1-1.5-3.6M13 2.5V5h-2.5" />
                </svg>
              </button>
              <span v-else class="text-muted history-meta">{{ $t('tonie.gone') }}</span>
            </li>
          </ul>
        </section>
      </div>
    </div>
  </div>
</template>

<script>
import {
  formatDuration, formatClock, extractErrorMessage, clearTonieChapters, deleteTonieChapter,
  reorderTonieChapters, renameCreativeTonie, fetchTonieHistory, fetchNextEpisode, coverUrl,
} from '../api';
import uploadState, { startUpload } from '../store/uploadStore';
import { locale } from '../i18n';
import NameEditor from './NameEditor.vue';
import MarqueeText from './MarqueeText.vue';

export default {
  components: { NameEditor, MarqueeText },
  props: {
    tonie: { type: Object, required: true },
  },
  data() {
    return {
      deletingId: null,
      clearing: false,
      error: null,
      orderedChapters: [...this.tonie.chapters],
      dragIndex: null,
      savingOrder: false,
      history: [],
      nextEpisode: null,
      nextMessage: null,
    };
  },
  computed: {
    uploadBusy() {
      // Other tonies' uploads just queue up - only avoid stacking jobs on this one.
      return uploadState.jobs.some((job) => job.tonie_id === this.tonie.id);
    },
    uploadDone() {
      return uploadState.done;
    },
    nextCover() {
      const book = this.nextEpisode;
      return book ? coverUrl(book.cover_uri || book.collection_cover_uri) : null;
    },
  },
  watch: {
    uploadDone(done) {
      if (done) {
        this.$emit('changed');
        this.loadHistory();
      }
    },
    tonie(newTonie) {
      // A drag in progress (or its save still in flight) already reflects
      // the intended order locally - don't let a refetch elsewhere (e.g. the
      // "Deine Tonies" reload button) clobber it mid-gesture.
      if (this.dragIndex === null && !this.savingOrder) {
        this.orderedChapters = [...newTonie.chapters];
      }
    },
  },
  mounted() {
    document.body.style.overflow = 'hidden';
    this.loadHistory();
  },
  beforeDestroy() {
    document.body.style.overflow = '';
    this.endDrag();
  },
  methods: {
    formatDuration,
    formatClock,
    coverUrl,
    async loadHistory() {
      try {
        const [history, next] = await Promise.all([
          fetchTonieHistory(this.tonie.id),
          fetchNextEpisode(this.tonie.id),
        ]);
        this.history = history;
        this.nextEpisode = next.next;
        // "No history yet" is obvious from the empty list - only explain other cases.
        this.nextMessage = history.length ? next.message : null;
      } catch (e) {
        this.error = extractErrorMessage(e);
      }
    },
    historyMeta(entry) {
      let meta = this.formatWhen(entry.at);
      if (entry.mode === 'append') meta += this.$t('tonie.appended');
      if (entry.track_indexes) meta += ` · ${this.$t('tile.tracks', { n: entry.track_indexes.length })}`;
      return meta;
    },
    formatWhen(iso) {
      return new Date(iso).toLocaleString(locale, {
        weekday: 'short', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit',
      });
    },
    upload(book, trackIndexes, mode = 'replace') {
      const key = mode === 'append' ? 'tonie.confirmAppend' : 'tonie.confirmReplace';
      // eslint-disable-next-line no-alert
      if (!window.confirm(this.$t(key, { title: book.title, tonie: this.tonie.name }))) return;
      startUpload(book, this.tonie, { trackIndexes: trackIndexes || undefined, mode });
    },
    reupload(entry) {
      this.upload({ id: entry.audiobook_id, title: entry.title }, entry.track_indexes, entry.mode);
    },
    async saveName(name) {
      const data = await renameCreativeTonie(this.tonie.id, name);
      return data.tonie;
    },
    async deleteChapter(chapter) {
      // eslint-disable-next-line no-alert
      if (!window.confirm(this.$t('tonie.confirmDelete', { title: chapter.title }))) return;
      this.error = null;
      this.deletingId = chapter.id;
      try {
        await deleteTonieChapter(this.tonie.id, chapter.id);
        this.$emit('changed');
      } catch (e) {
        this.error = extractErrorMessage(e);
      } finally {
        this.deletingId = null;
      }
    },
    async clearAll() {
      const count = this.orderedChapters.length;
      // eslint-disable-next-line no-alert
      if (!window.confirm(this.$t('tonie.confirmDeleteAll', { n: count, tonie: this.tonie.name }))) return;
      this.error = null;
      this.clearing = true;
      try {
        await clearTonieChapters(this.tonie.id);
        this.$emit('changed');
      } catch (e) {
        this.error = extractErrorMessage(e);
      } finally {
        this.clearing = false;
      }
    },
    startDrag(index, event) {
      if (this.savingOrder) return;
      event.preventDefault();
      this.dragIndex = index;
      window.addEventListener('pointermove', this.onDragMove);
      window.addEventListener('pointerup', this.onDragEnd);
      window.addEventListener('pointercancel', this.onDragEnd);
    },
    onDragMove(event) {
      if (this.dragIndex === null || !this.$refs.chapterList) return;
      const rows = Array.from(this.$refs.chapterList.querySelectorAll('.chapter-row'));
      let newIndex = rows.length - 1;
      for (let i = 0; i < rows.length; i += 1) {
        const rect = rows[i].getBoundingClientRect();
        if (event.clientY < rect.top + rect.height / 2) {
          newIndex = i;
          break;
        }
      }
      if (newIndex !== this.dragIndex) {
        const moved = this.orderedChapters.splice(this.dragIndex, 1)[0];
        this.orderedChapters.splice(newIndex, 0, moved);
        this.dragIndex = newIndex;
      }
    },
    async onDragEnd() {
      this.endDrag();
      this.savingOrder = true;
      this.error = null;
      try {
        await reorderTonieChapters(this.tonie.id, this.orderedChapters.map((c) => c.id));
        this.$emit('changed');
      } catch (e) {
        this.error = extractErrorMessage(e);
        this.orderedChapters = [...this.tonie.chapters];
      } finally {
        this.savingOrder = false;
      }
    },
    endDrag() {
      this.dragIndex = null;
      window.removeEventListener('pointermove', this.onDragMove);
      window.removeEventListener('pointerup', this.onDragEnd);
      window.removeEventListener('pointercancel', this.onDragEnd);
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
  align-items: center;
  gap: 0.35rem;
  padding: 1.25rem 1rem 1rem;
  border-bottom: 1px solid #dee2e6;
  text-align: center;
}
.modal-cover {
  width: 96px;
  height: 96px;
  object-fit: cover;
  border-radius: 50%;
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
}
.clear-all-btn {
  margin-top: 0.25rem;
  border: 1px solid #dc3545;
  background: #fff;
  color: #dc3545;
  border-radius: 6px;
  font-size: 0.75rem;
  padding: 0.25rem 0.6rem;
  cursor: pointer;
}
.clear-all-btn:disabled {
  opacity: 0.6;
  cursor: default;
}
.modal-body-custom {
  padding: 1rem;
  overflow-y: auto;
  /* Scroll-shadow trick: two "local" gradients fade the list into the white
     background and scroll with the content (so they vanish at the very top
     /bottom), while two "scroll" radial gradients behind them stay fixed to
     the viewport as a subtle persistent shadow - together they only show a
     shadow on whichever edge still has more content to reveal. */
  background:
    linear-gradient(#fff 30%, rgba(255, 255, 255, 0)),
    linear-gradient(rgba(255, 255, 255, 0), #fff 70%) 0 100%,
    radial-gradient(farthest-side at 50% 0, rgba(0, 0, 0, 0.15), rgba(0, 0, 0, 0)),
    radial-gradient(farthest-side at 50% 100%, rgba(0, 0, 0, 0.15), rgba(0, 0, 0, 0)) 0 100%;
  background-repeat: no-repeat;
  background-color: #fff;
  background-size: 100% 24px, 100% 24px, 100% 10px, 100% 10px;
  background-attachment: local, local, scroll, scroll;
}
.tonie-error {
  color: #c0392b;
  font-size: 0.85rem;
}
.chapter-list {
  padding-left: 0;
  list-style: none;
  margin: 0;
  font-size: 0.85rem;
}
.chapter-row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.3rem 0.5rem;
  border-bottom: 1px solid #f1f3f4;
  background: #fff;
}
.chapter-row:last-child {
  border-bottom: none;
}
.chapter-row:nth-child(even) {
  background: #f8f9fa;
}
.chapter-row.drag-active {
  background: #eaf6f4;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.15);
  position: relative;
  z-index: 1;
}
.chapter-handle {
  flex-shrink: 0;
  width: 20px;
  height: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #adb5bd;
  cursor: grab;
  touch-action: none;
  -webkit-user-select: none;
  user-select: none;
}
.chapter-handle svg {
  width: 12px;
  height: 12px;
}
.chapter-row.drag-active .chapter-handle {
  color: #0e8074;
  cursor: grabbing;
}
.chapter-title {
  flex: 1 1 auto;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.chapter-duration {
  flex-shrink: 0;
  font-size: 0.8rem;
}
.chapter-delete-btn {
  flex-shrink: 0;
  width: 20px;
  height: 20px;
  border: none;
  background: none;
  color: #adb5bd;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  outline: none;
}
.chapter-delete-btn svg {
  width: 12px;
  height: 12px;
}
.chapter-delete-btn:hover:not(:disabled) {
  color: #dc3545;
}
.chapter-delete-btn:disabled {
  opacity: 0.5;
  cursor: default;
}
.tonie-section {
  margin-top: 1.25rem;
}
.section-title {
  font-size: 0.75rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: #6c757d;
  margin-bottom: 0.4rem;
}
.history-list {
  padding-left: 0;
  list-style: none;
  margin: 0;
}
.history-row {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 0.3rem 0;
  font-size: 0.85rem;
}
.history-cover {
  flex-shrink: 0;
  width: 36px;
  height: 36px;
  border-radius: 4px;
  object-fit: cover;
  border: 1px solid #dee2e6;
}
.history-cover-empty {
  background: #f1f3f4;
}
.history-text {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.history-title {
  overflow: hidden;
  white-space: nowrap;
}
.history-meta {
  font-size: 0.75rem;
  white-space: nowrap;
}
.history-btn {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 0.3rem;
  min-width: 32px;
  height: 32px;
  justify-content: center;
  border: 1px solid #0e8074;
  background: #fff;
  color: #0e8074;
  border-radius: 6px;
  font-size: 0.75rem;
  padding: 0 0.5rem;
  cursor: pointer;
}
.history-btn svg {
  width: 14px;
  height: 14px;
}
.history-btn:disabled {
  opacity: 0.5;
  cursor: default;
}
/* Coarse pointer = touch (finger, not mouse/trackpad) - grow both the drag
   handle and the delete button towards the ~44px minimum touch size, with
   more row spacing so the bigger targets don't crowd each other. */
@media (pointer: coarse) {
  .chapter-row {
    gap: 0.75rem;
    padding: 0.4rem 0.5rem;
  }
  .chapter-handle,
  .chapter-delete-btn {
    width: 34px;
    height: 34px;
  }
  .chapter-handle svg,
  .chapter-delete-btn svg {
    width: 16px;
    height: 16px;
  }
}
</style>
