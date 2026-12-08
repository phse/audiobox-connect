<template>
  <div>
    <div class="toolbar-bar">
      <div class="toolbar container">
        <div class="toolbar-row">
          <button
            v-if="selectedCollection"
            type="button"
            class="back-button"
            :aria-label="$t('library.back')"
            :title="$t('library.back')"
            @click="goHome"
          >
            <svg class="back-button-arrow" viewBox="0 0 16 16" fill="none" aria-hidden="true">
              <path
                d="M10 3L5 8l5 5"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </button>

          <div class="search-field">
            <svg class="search-icon" viewBox="0 0 16 16" fill="none" aria-hidden="true">
              <circle cx="7" cy="7" r="5.25" stroke="currentColor" stroke-width="1.6" />
              <line
                x1="11.1"
                y1="11.1"
                x2="15"
                y2="15"
                stroke="currentColor"
                stroke-width="1.6"
                stroke-linecap="round"
              />
            </svg>
            <input
              v-model="searchInput"
              type="search"
              class="search-input"
              :placeholder="$t('library.searchPlaceholder')"
            />
            <button
              v-if="searchInput"
              type="button"
              class="search-clear"
              :aria-label="$t('library.clearSearch')"
              :title="$t('library.clearSearch')"
              @click="clearSearch"
            >
              <svg viewBox="0 0 16 16" width="11" height="11" fill="none" aria-hidden="true">
                <path
                  d="M3 3l10 10M13 3L3 13"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                />
              </svg>
            </button>
          </div>
        </div>

        <div class="filter-segment">
          <button
            type="button"
            class="segment"
            :class="{ 'segment-active': hideListened }"
            :aria-pressed="hideListened"
            @click="toggleHideListened"
          >
            <svg class="segment-icon" viewBox="0 0 16 16" fill="none" aria-hidden="true">
              <polyline
                points="3 8 6.5 11.5 13 4.5"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
            {{ $t('library.hideListened') }}
          </button>
          <button
            type="button"
            class="segment"
            :class="{ 'segment-active': showHidden }"
            :aria-pressed="showHidden"
            @click="toggleShowHidden"
          >
            <svg class="segment-icon" viewBox="0 0 16 16" fill="none" aria-hidden="true">
              <path
                d="M1 8s2.7-4.5 7-4.5S15 8 15 8s-2.7 4.5-7 4.5S1 8 1 8z"
                stroke="currentColor"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
              <circle cx="8" cy="8" r="1.8" stroke="currentColor" stroke-width="1.8" />
            </svg>
            {{ $t('library.showHidden') }}
          </button>
        </div>
      </div>
    </div>

    <main role="main" class="container py-4">
    <div v-if="isSearching">
      <h5 class="mb-3">{{ $t('library.searchResults') }}</h5>
      <div class="row">
        <div
          v-for="book in searchResults"
          :key="book.id"
          class="col-6 col-sm-4 col-md-3 col-lg-2"
        >
          <Tile
            :title="book.title"
            :subtitle="book.collection"
            :cover="coverUrl(book.cover_uri)"
            :listened="book.listened"
            menu-kind="audiobook"
            :menu-id="book.id"
            :renamable="book.renamable"
            :hidden="book.hidden"
            :collections="collectionNames"
            :track-count="book.track_count"
            :total-duration="book.total_duration"
            :is-playing="isPlayingBook(book.id)"
            :is-active="isActiveBook(book.id)"
            @click="openModal(book)"
            @menu-changed="onMenuChanged"
            @play-toggle="onPlayToggle(book)"
          />
        </div>
      </div>
      <p v-if="searchResults.length === 0" class="text-muted">{{ $t('library.noResults') }}</p>
    </div>

    <div v-else-if="selectedCollection">
      <h5 class="mb-3">{{ selectedCollection }}</h5>
      <div class="row">
        <div
          v-for="book in booksInSelectedCollection"
          :key="book.id"
          class="col-6 col-sm-4 col-md-3 col-lg-2"
        >
          <Tile
            :title="book.title"
            :cover="coverUrl(book.cover_uri)"
            :listened="book.listened"
            menu-kind="audiobook"
            :menu-id="book.id"
            :renamable="book.renamable"
            :hidden="book.hidden"
            :collections="collectionNames"
            :track-count="book.track_count"
            :total-duration="book.total_duration"
            :is-playing="isPlayingBook(book.id)"
            :is-active="isActiveBook(book.id)"
            @click="openModal(book)"
            @menu-changed="onMenuChanged"
            @play-toggle="onPlayToggle(book)"
          />
        </div>
      </div>
    </div>

    <div v-else>
      <router-link :to="{ name: 'mytonie' }" class="mytonie-button">
        <svg viewBox="0 0 20 20" width="20" height="20" fill="currentColor" aria-hidden="true">
          <path
            d="M10 1.5c-3.6 0-6 2.6-6 6.8 0 3.6 1.8 6.7 6 8.2
               4.2-1.5 6-4.6 6-8.2 0-4.2-2.4-6.8-6-6.8z"
          />
          <circle cx="7.6" cy="8.4" r="1.15" fill="#fff" />
          <circle cx="12.4" cy="8.4" r="1.15" fill="#fff" />
        </svg>
        <span>Tonie Home</span>
      </router-link>

      <h6 class="tonie-overview-title">{{ $t('library.yourAudiobooks') }}</h6>
      <div class="row">
        <div
          v-for="collection in visibleCollections"
          :key="collection.name"
          class="col-6 col-sm-4 col-md-3 col-lg-2"
        >
          <Tile
            :title="collection.name"
            :cover="coverUrl(collection.cover_uri)"
            :hidden="collection.hidden"
            menu-kind="collection"
            :menu-id="collection.name"
            @click="selectCollection(collection.name)"
            @menu-changed="onMenuChanged"
          />
        </div>
      </div>
    </div>

    <UploadModal
      v-if="modalBook"
      :audiobook="modalBook"
      :tonies="creativetonies"
      @close="closeModal"
      @listened-changed="onListenedChanged"
    />
    </main>
  </div>
</template>

<script>
import {
  fetchAudiobooks, fetchCreativeTonies, fetchAudiobookDetail, coverUrl, formatDuration,
  extractErrorMessage,
} from '../api';
import navState from '../store/navigationStore';
import uploadState from '../store/uploadStore';
import playerState, { playAlbum, togglePlayPause } from '../store/playerStore';
import Tile from './Tile.vue';
import UploadModal from './UploadModal.vue';

export default {
  components: {
    Tile, UploadModal,
  },
  data() {
    return {
      audiobooks: [],
      // Only used to feed the "Auf welchen Tonie?" picker in UploadModal -
      // the visual "Deine Tonies" overview lives on the /mytonie page now.
      creativetonies: [],
      searchInput: this.$route.query.q || '',
      searchDebounce: null,
      // Plain component state, not a route query - the info overlay is UI
      // state, not a navigable page, so opening/closing it must not touch
      // browser history at all.
      openBookId: null,
    };
  },
  computed: {
    selectedCollection() {
      return this.$route.params.collection || null;
    },
    isSearching() {
      return this.$route.name === 'search' && !!this.$route.query.q;
    },
    hideListened() {
      return this.$route.query.hideListened === '1';
    },
    showHidden() {
      return this.$route.query.showHidden === '1';
    },
    modalBook() {
      if (!this.openBookId) return null;
      return this.audiobooks.find((book) => book.id === this.openBookId) || null;
    },
    collections() {
      const byName = new Map();
      this.audiobooks.forEach((book) => {
        const cover = book.collection_cover_uri || book.cover_uri;
        if (!byName.has(book.collection)) {
          byName.set(book.collection, {
            name: book.collection,
            cover_uri: cover,
            hidden: book.collection_hidden,
          });
        } else if (book.collection_cover_uri) {
          byName.get(book.collection).cover_uri = book.collection_cover_uri;
        } else if (!byName.get(book.collection).cover_uri && cover) {
          byName.get(book.collection).cover_uri = cover;
        }
      });
      return Array.from(byName.values()).sort((a, b) => a.name.localeCompare(b.name));
    },
    visibleCollections() {
      return this.collections.filter((collection) => this.showHidden || !collection.hidden);
    },
    collectionNames() {
      return this.collections.map((c) => c.name);
    },
    booksInSelectedCollection() {
      return this.audiobooks
        .filter((book) => book.collection === this.selectedCollection)
        .filter((book) => !this.hideListened || !book.listened)
        .filter((book) => this.showHidden || !book.hidden)
        .sort(this.byEpisodeThenTitle);
    },
    searchResults() {
      const q = (this.$route.query.q || '').trim().toLowerCase();
      if (!q) return [];
      return this.audiobooks
        .filter((book) => (
          book.title.toLowerCase().includes(q) || book.collection.toLowerCase().includes(q)
        ))
        .filter((book) => !this.hideListened || !book.listened)
        .filter((book) => this.showHidden || !book.hidden)
        .filter((book) => this.showHidden || !book.collection_hidden)
        .sort(this.byEpisodeThenTitle);
    },
  },
  watch: {
    searchInput(value) {
      clearTimeout(this.searchDebounce);
      this.searchDebounce = setTimeout(() => this.applySearch(value), 200);
    },
    // eslint-disable-next-line func-names
    '$route.query.q': function (value) {
      if ((value || '') !== this.searchInput) this.searchInput = value || '';
    },
  },
  async created() {
    [this.audiobooks, this.creativetonies] = await Promise.all([
      fetchAudiobooks(),
      fetchCreativeTonies(),
    ]);

    // The server marks a book listened only once its last track is on a tonie (books
    // uploaded in parts stay unlistened until then) - take its word for it.
    const syncListened = async (id) => {
      try {
        const detail = await fetchAudiobookDetail(id);
        this.onListenedChanged({ id, listened: detail.listened });
      } catch (e) {
        // not important enough to report - the next reload shows the right state
      }
    };
    if (uploadState.done) syncListened(uploadState.done.id);
    this.$watch(() => uploadState.done, async (done) => {
      if (!done) return;
      syncListened(done.id);
      // The upload just changed what's on the tonie (chapter count, free
      // space) - refetch so the next upload dialog shows the new state
      // instead of what was loaded when the page opened.
      await this.refreshCreativeTonies();
    });
  },
  methods: {
    coverUrl,
    formatDuration,
    async refreshCreativeTonies() {
      this.creativetonies = await fetchCreativeTonies();
    },
    byEpisodeThenTitle(a, b) {
      if (a.episode_number === null && b.episode_number === null) {
        return a.title.localeCompare(b.title);
      }
      if (a.episode_number === null) return 1;
      if (b.episode_number === null) return -1;
      return a.episode_number - b.episode_number;
    },
    applySearch(value) {
      const trimmed = value.trim();
      if (trimmed) {
        this.$router.replace({ name: 'search', query: { ...this.$route.query, q: trimmed } }).catch(() => {});
      } else if (this.$route.name === 'search') {
        this.$router.replace({ name: 'collections' }).catch(() => {});
      }
    },
    selectCollection(name) {
      this.$router.push({ name: 'collection', params: { collection: name } }).catch(() => {});
    },
    clearSearch() {
      this.searchInput = '';
    },
    isPlayingBook(id) {
      return playerState.audiobookId === id && playerState.isPlaying;
    },
    isActiveBook(id) {
      return playerState.audiobookId === id;
    },
    async onPlayToggle(book) {
      if (playerState.audiobookId === book.id) {
        togglePlayPause();
        return;
      }
      try {
        const detail = await fetchAudiobookDetail(book.id);
        playAlbum(book, detail.tracks);
      } catch (e) {
        // eslint-disable-next-line no-console
        console.error(extractErrorMessage(e));
      }
    },
    goHome() {
      // router.back() (not push) so the router's scrollBehavior recognizes
      // this as backward navigation and restores the scroll position the
      // overview was at before the collection was opened - but only if we
      // actually got here via an in-app navigation; otherwise (e.g. a
      // direct/deep link into a collection) back() would leave the app.
      if (navState.hasInAppHistory) {
        this.$router.back();
      } else {
        this.$router.push({ name: 'collections' }).catch(() => {});
      }
    },
    openModal(book) {
      this.openBookId = book.id;
    },
    closeModal() {
      this.openBookId = null;
    },
    toggleHideListened() {
      const query = { ...this.$route.query };
      if (query.hideListened) {
        delete query.hideListened;
      } else {
        query.hideListened = '1';
      }
      this.$router.replace({ query });
    },
    toggleShowHidden() {
      const query = { ...this.$route.query };
      if (query.showHidden) {
        delete query.showHidden;
      } else {
        query.showHidden = '1';
      }
      this.$router.replace({ query });
    },
    onListenedChanged({ id, listened }) {
      const book = this.audiobooks.find((b) => b.id === id);
      if (book) book.listened = listened;
    },
    patchBook(id, patch) {
      const book = this.audiobooks.find((b) => b.id === id);
      if (book) Object.assign(book, patch);
    },
    replaceBook(oldId, newBook) {
      const index = this.audiobooks.findIndex((b) => b.id === oldId);
      if (index === -1) return;
      this.audiobooks.splice(index, 1, { ...this.audiobooks[index], ...newBook });
      if (this.openBookId === oldId) {
        this.openBookId = newBook.id;
      }
    },
    patchCollectionCover(name, coverUri) {
      for (let i = 0; i < this.audiobooks.length; i += 1) {
        if (this.audiobooks[i].collection === name) {
          this.audiobooks[i].collection_cover_uri = coverUri;
        }
      }
    },
    patchCollectionHidden(name, hidden) {
      for (let i = 0; i < this.audiobooks.length; i += 1) {
        if (this.audiobooks[i].collection === name) {
          this.audiobooks[i].collection_hidden = hidden;
        }
      }
    },
    async onMenuChanged(event) {
      switch (event.action) {
        case 'book-updated':
          this.replaceBook(event.book.id, event.book);
          break;
        case 'book-listened':
          this.patchBook(event.id, { listened: event.listened });
          break;
        case 'book-hidden':
          this.patchBook(event.id, { hidden: event.hidden });
          break;
        case 'book-episode-number':
          this.patchBook(event.id, { episode_number: event.episodeNumber });
          break;
        case 'book-renamed':
          this.replaceBook(event.oldId, event.book);
          break;
        case 'collection-cover':
          this.patchCollectionCover(event.name, event.coverUri);
          break;
        case 'collection-hidden':
          this.patchCollectionHidden(event.name, event.hidden);
          break;
        case 'collection-renamed':
          [this.audiobooks, this.creativetonies] = await Promise.all([
            fetchAudiobooks(),
            fetchCreativeTonies(),
          ]);
          break;
        default:
          break;
      }
    },
  },
};
</script>

<style scoped>
/* A sticky element must span the full viewport width to read as a header
   bar - a rounded, inset "card" version leaves gaps at the sides that
   scrolling content shows through behind it. So the sticky/background/shadow
   live on this full-bleed wrapper, while .toolbar (which carries Bootstrap's
   .container class too) only aligns its actual content to the same gutters
   the rest of the page uses. */
.toolbar-bar {
  position: sticky;
  top: 0;
  z-index: 10;
  width: 100%;
  background: #fff;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.08), 0 4px 14px rgba(0, 0, 0, 0.06);
}

.toolbar {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  /* padding-top/bottom only, deliberately not the padding shorthand - this
     element also carries Bootstrap's .container class for its left/right
     gutters (matching the page content below), and `padding: 0.75rem 0`
     would zero those out by setting left/right to 0 too. */
  padding-top: 0.75rem;
  padding-bottom: 0.75rem;
}

.toolbar-row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.back-button {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  width: 38px;
  height: 38px;
  border: none;
  border-radius: 50%;
  background: #eef2f2;
  color: #0e8074;
  cursor: pointer;
  transition: background-color 0.15s ease-in-out, transform 0.1s ease-in-out;
}
.back-button:hover {
  background: #e0eae9;
}
.back-button:active {
  transform: scale(0.94);
}
.back-button-arrow {
  width: 16px;
  height: 16px;
}

.mytonie-button {
  display: inline-flex;
  align-items: center;
  gap: 0.6rem;
  margin-bottom: 1rem;
  padding: 0.75rem 1.25rem;
  border-radius: 14px;
  background: #0e8074;
  color: #fff;
  font-weight: 700;
  font-size: 0.95rem;
  text-decoration: none;
  box-shadow: 0 2px 10px rgba(14, 128, 116, 0.35);
  transition: background-color 0.15s ease-in-out, transform 0.1s ease-in-out;
}
.mytonie-button:hover {
  background: #0b6a60;
  color: #fff;
  text-decoration: none;
}
.mytonie-button:active {
  transform: scale(0.99);
}

.search-field {
  position: relative;
  display: flex;
  align-items: center;
  flex: 1 1 auto;
  min-width: 0;
}
.search-icon {
  position: absolute;
  left: 0.75rem;
  width: 15px;
  height: 15px;
  color: #9aa5a4;
  pointer-events: none;
}
.search-input {
  width: 100%;
  padding: 0.55rem 2.15rem 0.55rem 2.15rem;
  border: 1px solid #dde3e2;
  border-radius: 10px;
  background: #fff;
  font-size: 0.9rem;
  color: #2b3230;
  transition: border-color 0.15s ease-in-out, box-shadow 0.15s ease-in-out;
}
.search-input::placeholder {
  color: #9aa5a4;
}
.search-input:focus {
  outline: none;
  border-color: #0e8074;
  box-shadow: 0 0 0 3px rgba(14, 128, 116, 0.15);
}
.search-input::-webkit-search-decoration,
.search-input::-webkit-search-cancel-button,
.search-input::-webkit-search-results-button,
.search-input::-webkit-search-results-decoration {
  -webkit-appearance: none;
}
.search-clear {
  position: absolute;
  right: 0.6rem;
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
.search-clear:hover {
  color: #0e8074;
}

.filter-segment {
  display: flex;
  gap: 0.5rem;
}
.segment {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  padding: 0.42rem 0.65rem;
  border: 1px solid #dde3e2;
  border-radius: 8px;
  background: #fff;
  color: #6b7573;
  font-size: 0.68rem;
  font-weight: 600;
  cursor: pointer;
  transition:
    background-color 0.15s ease-in-out,
    color 0.15s ease-in-out,
    border-color 0.15s ease-in-out;
}
.segment:hover {
  color: #2b3230;
  border-color: #c7cfce;
}
.segment-active {
  background: #eaf6f4;
  color: #0e8074;
  border-color: #0e8074;
}
.segment-active:hover {
  color: #0e8074;
}
.segment-icon {
  width: 13px;
  height: 13px;
  flex-shrink: 0;
}

.tonie-overview-title {
  font-size: 0.85rem;
  font-weight: 700;
  color: #6b7573;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  margin-bottom: 0.5rem;
}
</style>
