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
        <img v-if="toniebox.image" :src="toniebox.image" :alt="toniebox.name" class="modal-cover" />
        <NameEditor
          :value="toniebox.name"
          :save="saveName"
          @saved="$emit('renamed', $event)"
        />
      </div>

      <div class="modal-body-custom">
        <dl class="info-list">
          <dt>{{ $t('box.maxVolume') }}</dt>
          <dd>{{ percent(toniebox.max_volume) }}</dd>
          <dt>{{ $t('box.maxHeadphone') }}</dt>
          <dd>{{ percent(toniebox.max_headphone_volume) }}</dd>
          <dt>{{ $t('box.led') }}</dt>
          <dd>{{ ledLevelLabel(toniebox.led_level) }}</dd>
          <dt>{{ $t('box.accelerometer') }}</dt>
          <dd>{{ enabledLabel(toniebox.accelerometer_enabled) }}</dd>
          <dt>{{ $t('box.tapDirection') }}</dt>
          <dd>{{ directionLabel(toniebox.tap_direction) }}</dd>
          <dt>{{ $t('box.generation') }}</dt>
          <dd>{{ toniebox.generation }}</dd>
          <template v-if="toniebox.firmware_version">
            <dt>{{ $t('box.firmware') }}</dt>
            <dd>{{ toniebox.firmware_version }}</dd>
          </template>
          <dt>{{ $t('box.household') }}</dt>
          <dd>{{ toniebox.household.name }}</dd>
        </dl>
      </div>
    </div>
  </div>
</template>

<script>
import { renameToniebox } from '../api';
import NameEditor from './NameEditor.vue';

const LED_LEVEL_LABELS = { off: 'box.ledOff', dimmed: 'box.ledDimmed', full: 'box.ledFull' };
const DIRECTION_LABELS = { left: 'box.left', right: 'box.right' };

export default {
  components: { NameEditor },
  props: {
    toniebox: { type: Object, required: true },
  },
  mounted() {
    document.body.style.overflow = 'hidden';
  },
  beforeDestroy() {
    document.body.style.overflow = '';
  },
  methods: {
    async saveName(name) {
      const data = await renameToniebox(this.toniebox.id, name);
      return data.toniebox;
    },
    percent(value) {
      return value === null || value === undefined ? '–' : `${value}%`;
    },
    ledLevelLabel(level) {
      return LED_LEVEL_LABELS[level] ? this.$t(LED_LEVEL_LABELS[level]) : level || '–';
    },
    directionLabel(value) {
      return DIRECTION_LABELS[value] ? this.$t(DIRECTION_LABELS[value]) : value || '–';
    },
    enabledLabel(value) {
      if (value === null || value === undefined) return this.$t('box.notAvailable');
      return value ? this.$t('box.enabled') : this.$t('box.disabled');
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
  gap: 0.6rem;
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
.modal-body-custom {
  padding: 1rem;
  overflow-y: auto;
}
.info-list {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 0.4rem 0.75rem;
  margin: 0;
  font-size: 0.9rem;
}
.info-list dt {
  color: #6b7573;
  font-weight: 600;
}
.info-list dd {
  margin: 0;
}
</style>
