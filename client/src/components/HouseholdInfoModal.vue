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
        <NameEditor
          :value="household.name"
          :save="saveName"
          @saved="$emit('renamed', $event)"
        />
      </div>

      <div class="modal-body-custom">
        <dl class="info-list">
          <dt>{{ $t('mytonie.tonieboxes') }}</dt>
          <dd>{{ tonieboxCount }}</dd>
          <dt>{{ $t('mytonie.creativeTonies') }}</dt>
          <dd>{{ creativeTonieCount }}</dd>
          <template v-if="contentTonieCount !== null">
            <dt>{{ $t('mytonie.contentTonies') }}</dt>
            <dd>{{ contentTonieCount }}</dd>
          </template>
        </dl>
      </div>
    </div>
  </div>
</template>

<script>
import { renameHousehold } from '../api';
import NameEditor from './NameEditor.vue';

export default {
  components: { NameEditor },
  props: {
    household: { type: Object, required: true },
    tonieboxCount: { type: Number, required: true },
    creativeTonieCount: { type: Number, required: true },
    contentTonieCount: { type: Number, default: null },
  },
  mounted() {
    document.body.style.overflow = 'hidden';
  },
  beforeDestroy() {
    document.body.style.overflow = '';
  },
  methods: {
    async saveName(name) {
      const data = await renameHousehold(this.household.id, name);
      return data.household;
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
