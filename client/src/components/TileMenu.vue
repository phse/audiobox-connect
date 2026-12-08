<template>
  <div class="tile-menu" :class="{ open }" @click.stop>
    <button
      type="button"
      class="tile-menu-toggle"
      :title="$t('menu.options')"
      @click="toggle"
    >⋮</button>

    <div v-if="open" class="tile-menu-popover">
      <template v-if="mode === 'list'">
        <button type="button" :disabled="busy" @click="triggerCoverUpload">
          {{ hasCover ? $t('menu.replaceCover') : $t('menu.addCover') }}
        </button>
        <button v-if="hasCover" type="button" :disabled="busy" @click="onDeleteCover">
          {{ $t('menu.removeCover') }}
        </button>
        <button
          type="button"
          :disabled="busy"
          @click="onSearchCover"
        >{{ $t('menu.searchCover') }}</button>
        <button
          type="button"
          :disabled="!canRename"
          :title="!canRename ? unsupportedReason : null"
          @click="mode = 'rename'"
        >{{ $t('menu.rename') }}</button>
        <template v-if="kind === 'audiobook'">
          <button type="button" :disabled="busy" @click="onToggleListened">
            {{ listened ? $t('menu.markUnlistened') : $t('menu.markListened') }}
          </button>
          <button
            type="button"
            :disabled="busy"
            @click="mode = 'episode'"
          >{{ $t('menu.episodeNumber') }}</button>
          <button
            type="button"
            :disabled="!canRename"
            :title="!canRename ? unsupportedReason : null"
            @click="mode = 'move'"
          >{{ $t('menu.moveCollection') }}</button>
        </template>
        <button type="button" :disabled="busy" @click="onToggleHidden">
          {{ hidden ? $t('menu.show') : $t('menu.hide') }}
        </button>
      </template>

      <template v-else-if="mode === 'rename'">
        <input
          v-model="renameInput"
          type="text"
          :placeholder="$t('menu.newTitle')"
          @keyup.enter="onRename"
        />
        <div class="tile-menu-actions">
          <button
            type="button"
            :disabled="busy"
            @click="mode = 'list'"
          >{{ $t('common.cancel') }}</button>
          <button type="button" :disabled="busy || !renameInput.trim()" @click="onRename">
            {{ $t('common.save') }}
          </button>
        </div>
      </template>

      <template v-else-if="mode === 'episode'">
        <input
          v-model.number="episodeInput"
          type="number"
          :placeholder="$t('menu.episodeNumberPlaceholder')"
          @keyup.enter="onEpisodeNumber"
        />
        <div class="tile-menu-actions">
          <button
            type="button"
            :disabled="busy"
            @click="mode = 'list'"
          >{{ $t('common.cancel') }}</button>
          <button
            type="button"
            :disabled="busy"
            @click="onEpisodeNumber"
          >{{ $t('common.save') }}</button>
        </div>
      </template>

      <template v-else-if="mode === 'move'">
        <select v-model="moveTarget">
          <option value="">{{ $t('menu.newCollection') }}</option>
          <option v-for="name in collections" :key="name" :value="name">{{ name }}</option>
        </select>
        <input
          v-if="!moveTarget"
          v-model="moveNewName"
          type="text"
          :placeholder="$t('menu.newCollectionName')"
        />
        <div class="tile-menu-actions">
          <button
            type="button"
            :disabled="busy"
            @click="mode = 'list'"
          >{{ $t('common.cancel') }}</button>
          <button type="button" :disabled="busy || !effectiveMoveTarget" @click="onMove">
            {{ $t('menu.move') }}
          </button>
        </div>
      </template>

      <p v-if="error" class="tile-menu-error">{{ error }}</p>
    </div>

    <input
      ref="fileInput"
      type="file"
      accept="image/*"
      class="tile-menu-file-input"
      @change="onFileSelected"
      @click.stop
    />
  </div>
</template>

<script>
import {
  uploadCover, deleteCover, searchCover,
  setListened, setHidden, setCollectionHidden, setEpisodeNumber,
  renameAudiobook, moveToCollection, renameCollection,
  extractErrorMessage,
} from '../api';

export default {
  props: {
    kind: { type: String, required: true }, // 'audiobook' | 'collection'
    id: { type: String, required: true }, // book id or collection name
    title: { type: String, required: true },
    coverUri: { type: String, default: null },
    renamable: { type: Boolean, default: true },
    hidden: { type: Boolean, default: false },
    listened: { type: Boolean, default: false },
    collections: { type: Array, default: () => [] },
  },
  data() {
    return {
      open: false,
      mode: 'list',
      busy: false,
      error: null,
      renameInput: this.title,
      episodeInput: null,
      moveTarget: '',
      moveNewName: '',
    };
  },
  computed: {
    hasCover() {
      return !!this.coverUri;
    },
    canRename() {
      return this.kind === 'collection' || this.renamable;
    },
    unsupportedReason() {
      return this.$t('menu.unsupported');
    },
    effectiveMoveTarget() {
      return this.moveTarget || this.moveNewName.trim();
    },
  },
  watch: {
    open(value) {
      this.$emit('open-change', value);
    },
  },
  beforeDestroy() {
    this.detachListeners();
  },
  methods: {
    toggle() {
      this.open = !this.open;
      if (this.open) {
        this.mode = 'list';
        this.error = null;
        this.renameInput = this.title;
        this.episodeInput = null;
        this.moveTarget = '';
        this.moveNewName = '';
        document.addEventListener('click', this.onDocumentClick, true);
        document.addEventListener('keydown', this.onKeydown);
      } else {
        this.detachListeners();
      }
    },
    close() {
      this.open = false;
      this.detachListeners();
    },
    detachListeners() {
      document.removeEventListener('click', this.onDocumentClick, true);
      document.removeEventListener('keydown', this.onKeydown);
    },
    onDocumentClick(event) {
      if (!this.$el.contains(event.target)) this.close();
    },
    onKeydown(event) {
      if (event.key === 'Escape') this.close();
    },
    async run(fn) {
      this.busy = true;
      this.error = null;
      try {
        await fn();
      } catch (error) {
        this.error = extractErrorMessage(error);
        this.busy = false;
        return;
      }
      this.busy = false;
      this.close();
    },
    triggerCoverUpload() {
      this.$refs.fileInput.click();
    },
    onFileSelected(event) {
      const [file] = event.target.files;
      this.$refs.fileInput.value = '';
      if (!file) return;
      this.run(async () => {
        const data = await uploadCover(this.kind, this.id, file);
        this.emitCoverChanged(data);
      });
    },
    onDeleteCover() {
      this.run(async () => {
        const data = await deleteCover(this.kind, this.id);
        this.emitCoverChanged(data);
      });
    },
    onSearchCover() {
      this.run(async () => {
        const data = await searchCover(this.id);
        this.emitCoverChanged(data);
      });
    },
    emitCoverChanged(data) {
      if (this.kind === 'collection') {
        this.$emit('changed', { action: 'collection-cover', name: this.id, coverUri: data.collection_cover_uri });
      } else {
        this.$emit('changed', { action: 'book-updated', book: data.audiobook });
      }
    },
    onToggleListened() {
      this.run(async () => {
        const data = await setListened(this.id, !this.listened);
        this.$emit('changed', { action: 'book-listened', id: this.id, listened: data.listened });
      });
    },
    onToggleHidden() {
      this.run(async () => {
        if (this.kind === 'collection') {
          const data = await setCollectionHidden(this.id, !this.hidden);
          this.$emit('changed', { action: 'collection-hidden', name: this.id, hidden: data.hidden });
        } else {
          const data = await setHidden(this.id, !this.hidden);
          this.$emit('changed', { action: 'book-hidden', id: this.id, hidden: data.hidden });
        }
      });
    },
    onEpisodeNumber() {
      this.run(async () => {
        const value = this.episodeInput === '' || this.episodeInput === null ? null : this.episodeInput;
        const data = await setEpisodeNumber(this.id, value);
        this.$emit('changed', { action: 'book-episode-number', id: this.id, episodeNumber: data.episode_number });
      });
    },
    onRename() {
      const value = this.renameInput.trim();
      if (!value) return;
      this.run(async () => {
        if (this.kind === 'collection') {
          await renameCollection(this.id, value);
          this.$emit('changed', { action: 'collection-renamed' });
        } else {
          const data = await renameAudiobook(this.id, value);
          this.$emit('changed', { action: 'book-renamed', oldId: this.id, book: data.audiobook });
        }
      });
    },
    onMove() {
      const target = this.effectiveMoveTarget;
      if (!target) return;
      this.run(async () => {
        const data = await moveToCollection(this.id, target);
        this.$emit('changed', { action: 'book-renamed', oldId: this.id, book: data.audiobook });
      });
    },
  },
};
</script>

<style scoped>
.tile-menu {
  position: absolute;
  top: 6px;
  left: 6px;
  z-index: 5;
}
.tile-menu-toggle {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  border: none;
  background: rgba(0, 0, 0, 0.55);
  color: #fff;
  font-size: 1.1rem;
  line-height: 1;
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.1s ease-in-out;
}
.tile-menu.open .tile-menu-toggle,
.tile-menu-toggle:focus {
  opacity: 1;
}
@media (hover: none) {
  .tile-menu-toggle {
    opacity: 1;
  }
}
.tile-menu-popover {
  position: absolute;
  top: 32px;
  left: 0;
  min-width: 200px;
  background: #fff;
  border-radius: 6px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.3);
  padding: 0.35rem;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.tile-menu-popover button,
.tile-menu-popover input,
.tile-menu-popover select {
  font-size: 0.8rem;
}
.tile-menu-popover > button {
  text-align: left;
  background: none;
  border: none;
  border-radius: 4px;
  padding: 0.4rem 0.5rem;
  cursor: pointer;
  color: #212529;
}
.tile-menu-popover > button:hover:not(:disabled) {
  background: #f1f3f5;
}
.tile-menu-popover > button:disabled {
  color: #adb5bd;
  cursor: not-allowed;
}
.tile-menu-popover input,
.tile-menu-popover select {
  width: 100%;
  padding: 0.3rem 0.4rem;
  border: 1px solid #dee2e6;
  border-radius: 4px;
  margin-bottom: 0.3rem;
}
.tile-menu-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.35rem;
}
.tile-menu-actions button {
  background: #f1f3f5;
  border: none;
  border-radius: 4px;
  padding: 0.3rem 0.6rem;
  cursor: pointer;
}
.tile-menu-error {
  color: #dc3545;
  font-size: 0.75rem;
  margin: 0.3rem 0 0;
}
.tile-menu-file-input {
  display: none;
}
</style>
