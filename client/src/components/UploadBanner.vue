<template>
  <div v-if="active || done || error" class="upload-banner" :class="bannerClass">
    <div class="upload-banner-body">
      <div v-if="active">
        <span
          v-html="uploadingHtml"
        ></span>
        <span class="ml-2">({{ active.current }}/{{ active.total }})</span>
        <span v-if="queued" class="ml-2">
          · {{ $t('uploadBanner.queued', { n: queued }) }}
        </span>
        <div class="upload-banner-hint">
          {{ $t('uploadBanner.hint') }}
        </div>
        <div class="progress mt-1">
          <div
            class="progress-bar"
            role="progressbar"
            :style="{ width: progressPercent + '%' }"
          ></div>
        </div>
      </div>
      <div
        v-else-if="done"
        v-html="$t('uploadBanner.done', { title: esc(done.title), tonie: esc(done.tonieName) })"
      ></div>
      <div
        v-else-if="error"
        v-html="$t('uploadBanner.failed', { title: esc(error.title), message: esc(error.message) })"
      ></div>
    </div>
    <button
      v-if="active && !done && !error"
      type="button"
      class="upload-banner-cancel"
      @click="cancel"
    >{{ $t('common.cancel') }}</button>
    <button
      v-if="done || error"
      type="button"
      class="upload-banner-close"
      :aria-label="$t('common.close')"
      @click="close"
    >&times;</button>
  </div>
</template>

<script>
import state, { dismissDone, dismissError, cancelUpload } from '../store/uploadStore';
import { escapeHtml } from '../i18n';

export default {
  computed: {
    active() {
      return state.active;
    },
    queued() {
      return state.queued;
    },
    done() {
      return state.done;
    },
    error() {
      return state.error;
    },
    uploadingHtml() {
      return this.$t('uploadBanner.uploading', {
        title: escapeHtml(this.active.title), tonie: escapeHtml(this.active.tonieName),
      });
    },
    progressPercent() {
      if (!state.active || !state.active.total) return 0;
      return Math.round((state.active.current / state.active.total) * 100);
    },
    bannerClass() {
      if (this.error) return 'upload-banner-error';
      if (this.done) return 'upload-banner-done';
      return 'upload-banner-active';
    },
  },
  methods: {
    esc: escapeHtml,
    close() {
      dismissDone();
      dismissError();
    },
    cancel() {
      // eslint-disable-next-line no-alert
      if (!window.confirm(this.$t('uploadBanner.confirmCancel', { title: this.active.title }))) return;
      cancelUpload(this.active.jobId);
    },
  },
};
</script>

<style scoped>
.upload-banner {
  position: sticky;
  top: 0;
  z-index: 1030;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0.5rem 1rem;
  color: #fff;
}
.upload-banner-active { background: #343a40; }
.upload-banner-done { background: #28a745; }
.upload-banner-error { background: #dc3545; }
.upload-banner-body { flex: 1; }
.upload-banner-close {
  background: none;
  border: none;
  color: #fff;
  font-size: 1.5rem;
  line-height: 1;
  cursor: pointer;
  padding: 0 0.5rem;
}
.upload-banner-hint { font-size: 0.8rem; opacity: 0.75; }
.upload-banner-cancel {
  background: none;
  border: 1px solid rgba(255,255,255,0.6);
  border-radius: 4px;
  color: #fff;
  font-size: 0.85rem;
  padding: 0.15rem 0.6rem;
  margin-left: 0.75rem;
  cursor: pointer;
}
.progress { height: 4px; background: rgba(255,255,255,0.3); }
.progress-bar { background: #fff; }
</style>
