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
        <img
          v-if="contentTonie.cover_url"
          :src="contentTonie.cover_url"
          :alt="contentTonie.title"
          class="modal-cover"
        />
        <h5 class="mb-0">{{ contentTonie.title }}</h5>
        <div v-if="contentTonie.series" class="text-muted small">{{ contentTonie.series }}</div>
        <span v-if="contentTonie.genre" class="genre-tag">{{ contentTonie.genre }}</span>
        <div class="text-muted small">{{ formatMinutesSeconds(contentTonie.seconds_present) }}</div>
      </div>

      <div class="modal-body-custom">
        <p v-if="contentTonie.description" class="description">{{ contentTonie.description }}</p>
        <p v-if="authorsLabel" class="authors">{{ authorsLabel }}</p>

        <h6 class="chapters-title">{{ $t('content.tracks') }}</h6>
        <p v-if="loadingChapters" class="text-muted">{{ $t('upload.loadingTracks') }}</p>
        <ul v-else-if="chapters.length" class="chapter-list">
          <li v-for="(chapter, index) in chapters" :key="index" class="chapter-row">
            <MarqueeText :text="chapter.title" class="chapter-title" />
            <span class="text-muted chapter-duration">{{ formatClock(chapter.seconds) }}</span>
          </li>
        </ul>
        <p v-else class="text-muted mb-0">{{ $t('content.noTracks') }}</p>
      </div>
    </div>
  </div>
</template>

<script>
import {
  formatClock, formatMinutesSeconds, extractErrorMessage, fetchContentTonieDetail,
} from '../api';
import MarqueeText from './MarqueeText.vue';

export default {
  components: { MarqueeText },
  props: {
    contentTonie: { type: Object, required: true },
  },
  data() {
    return {
      chapters: this.contentTonie.chapters || [],
      loadingChapters: true,
      error: null,
    };
  },
  computed: {
    authorsLabel() {
      const authors = this.contentTonie.authors || [];
      return authors.length ? authors.join(', ') : '';
    },
  },
  async created() {
    try {
      const detail = await fetchContentTonieDetail(this.contentTonie.id);
      this.chapters = detail.chapters;
    } catch (e) {
      this.error = extractErrorMessage(e);
    } finally {
      this.loadingChapters = false;
    }
  },
  mounted() {
    document.body.style.overflow = 'hidden';
  },
  beforeDestroy() {
    document.body.style.overflow = '';
  },
  methods: {
    formatClock,
    formatMinutesSeconds,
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
  border-radius: 8px;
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
.genre-tag {
  display: inline-block;
  background: #eaf6f4;
  color: #0e8074;
  font-size: 0.7rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  border-radius: 999px;
  padding: 0.15rem 0.6rem;
}
.modal-body-custom {
  padding: 1rem;
  overflow-y: auto;
}
.description {
  font-size: 0.85rem;
  color: #2b3230;
  white-space: pre-line;
}
.authors {
  margin-top: 0.5rem;
  margin-bottom: 0;
  font-size: 0.8rem;
  color: #6b7573;
}
.chapters-title {
  font-size: 0.75rem;
  font-weight: 600;
  color: #9aa5a4;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  margin-bottom: 0.4rem;
  margin-top: 1rem;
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
  padding: 0.3rem 0;
  border-bottom: 1px solid #f1f3f4;
}
.chapter-row:last-child {
  border-bottom: none;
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
</style>
