<template>
  <div class="name-editor">
    <span class="name-editor-input-wrap">
      <input
        v-model="input"
        type="text"
        class="name-editor-input"
        :disabled="saving"
        @keyup.enter="submit"
      />
      <button
        v-if="dirty"
        type="button"
        class="name-editor-revert"
        :aria-label="$t('name.revert')"
        :title="$t('name.revert')"
        :disabled="saving"
        @click="revert"
      >
        <svg viewBox="0 0 16 16" width="13" height="13" fill="none" aria-hidden="true">
          <path
            d="M3 8a5 5 0 1 1 1.6 3.7"
            stroke="currentColor"
            stroke-width="1.6"
            stroke-linecap="round"
          />
          <path d="M3 4.5V8h3.5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
        </svg>
      </button>
    </span>
    <button type="button" class="name-editor-save" :disabled="!dirty || saving" @click="submit">
      {{ saving ? $t('common.saving') : $t('common.save') }}
    </button>
    <p v-if="error" class="name-editor-error">{{ error }}</p>
  </div>
</template>

<script>
import { extractErrorMessage } from '../api';

export default {
  props: {
    value: { type: String, required: true },
    // async (newName) => updated entity, emitted back via "saved"
    save: { type: Function, required: true },
  },
  data() {
    return {
      input: this.value,
      saving: false,
      error: null,
    };
  },
  computed: {
    dirty() {
      const trimmed = this.input.trim();
      return !!trimmed && trimmed !== this.value;
    },
  },
  watch: {
    value(newValue) {
      if (!this.saving) this.input = newValue;
    },
  },
  methods: {
    revert() {
      this.input = this.value;
    },
    async submit() {
      if (!this.dirty || this.saving) return;
      this.saving = true;
      this.error = null;
      try {
        const updated = await this.save(this.input.trim());
        this.$emit('saved', updated);
      } catch (e) {
        this.error = extractErrorMessage(e);
      } finally {
        this.saving = false;
      }
    },
  },
};
</script>

<style scoped>
.name-editor {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 0.4rem;
  width: 100%;
}
.name-editor-input-wrap {
  position: relative;
  flex: 1 1 auto;
  min-width: 120px;
  display: flex;
}
.name-editor-input {
  width: 100%;
  padding: 0.4rem 1.85rem 0.4rem 0.55rem;
  border: 1px solid #dde3e2;
  border-radius: 6px;
  font-size: 0.95rem;
}
.name-editor-input:focus {
  outline: none;
  border-color: #0e8074;
  box-shadow: 0 0 0 3px rgba(14, 128, 116, 0.15);
}
.name-editor-revert {
  position: absolute;
  top: 50%;
  right: 0.4rem;
  transform: translateY(-50%);
  display: flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  border: none;
  background: none;
  color: #9aa5a4;
  cursor: pointer;
  padding: 0;
}
.name-editor-revert:hover:not(:disabled) {
  color: #0e8074;
}
.name-editor-revert:disabled {
  cursor: default;
  opacity: 0.5;
}
.name-editor-save {
  flex-shrink: 0;
  border: none;
  background: #0e8074;
  color: #fff;
  font-weight: 600;
  font-size: 0.85rem;
  border-radius: 6px;
  padding: 0.4rem 0.75rem;
  cursor: pointer;
}
.name-editor-save:disabled {
  background: #dde3e2;
  color: #9aa5a4;
  cursor: default;
}
.name-editor-error {
  flex-basis: 100%;
  color: #c0392b;
  font-size: 0.8rem;
  margin: 0;
}
</style>
