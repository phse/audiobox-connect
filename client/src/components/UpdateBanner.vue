<template>
  <div v-if="waitingWorker" class="update-banner">
    <span>{{ $t('update.available') }}</span>
    <button type="button" class="update-banner-button" :disabled="reloading" @click="reload">
      {{ reloading ? $t('update.reloading') : $t('update.reload') }}
    </button>
  </div>
</template>

<script>
import state from '../store/updateStore';

// Fallback in case the controllerchange event below never fires (observed
// in the wild on some browsers) - a plain reload picks up the new service
// worker's cache either way once it has taken over.
const RELOAD_FALLBACK_MS = 1500;

export default {
  data() {
    return {
      reloading: false,
    };
  },
  computed: {
    waitingWorker() {
      return state.waitingWorker;
    },
  },
  methods: {
    reload() {
      if (this.reloading) return;
      this.reloading = true;

      navigator.serviceWorker.addEventListener('controllerchange', () => {
        window.location.reload();
      });
      this.waitingWorker.postMessage({ type: 'SKIP_WAITING' });

      setTimeout(() => window.location.reload(), RELOAD_FALLBACK_MS);
    },
  },
};
</script>

<style scoped>
.update-banner {
  position: sticky;
  top: 0;
  z-index: 1040;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.75rem;
  padding: 0.5rem 1rem;
  background: #0e8074;
  color: #fff;
  font-size: 0.9rem;
}
.update-banner-button {
  border: none;
  border-radius: 999px;
  padding: 0.3rem 0.9rem;
  background: #fff;
  color: #0e8074;
  font-weight: 600;
  font-size: 0.85rem;
  cursor: pointer;
}
.update-banner-button:disabled {
  opacity: 0.7;
  cursor: default;
}
</style>
