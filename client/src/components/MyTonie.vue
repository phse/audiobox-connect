<template>
  <div>
    <div class="toolbar-bar">
      <div class="toolbar container">
        <div class="toolbar-row">
          <button
            type="button"
            class="back-button"
            :aria-label="$t('common.back')"
            :title="$t('common.back')"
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
          <h5 class="mb-0">{{ $t('mytonie.title') }}</h5>
        </div>
      </div>
    </div>

    <main role="main" class="container py-4">
      <p v-if="loading" class="text-muted">{{ $t('common.loading') }}</p>
      <p v-else-if="error" class="mytonie-error">{{ error }}</p>

      <div v-else>
        <p
          v-if="me"
          class="mytonie-me"
          v-html="$t('mytonie.signedInAs', { email: esc(me.email) })"
        ></p>

        <section v-for="household in householdSections" :key="household.id" class="mb-4">
          <button
            type="button"
            class="household-heading"
            @click="activeHouseholdId = household.id"
          >
            <h6 class="tonie-overview-title">{{ household.name }}</h6>
          </button>

          <div v-if="household.tonieboxes.length" class="mytonie-block">
            <h6 class="mytonie-block-title">{{ $t('mytonie.tonieboxes') }}</h6>
            <div class="tonie-overview-list">
              <button
                v-for="box in household.tonieboxes"
                :key="box.id"
                type="button"
                class="tonie-overview-card"
                @click="activeTonieboxId = box.id"
              >
                <img v-if="box.image" :src="box.image" :alt="box.name" />
                <span class="tonie-overview-info">
                  <span class="tonie-overview-name">{{ box.name }}</span>
                </span>
              </button>
            </div>
          </div>

          <div v-if="household.creativetonies.length" class="mytonie-block">
            <h6 class="mytonie-block-title">{{ $t('mytonie.creativeTonies') }}</h6>
            <div class="tonie-overview-list">
              <button
                v-for="tonie in household.creativetonies"
                :key="tonie.id"
                type="button"
                class="tonie-overview-card"
                @click="activeCreativeTonieId = tonie.id"
              >
                <img v-if="tonie.image" :src="tonie.image" :alt="tonie.name" />
                <span class="tonie-overview-info">
                  <span class="tonie-overview-name">{{ tonie.name }}</span>
                  <span class="tonie-overview-meta text-muted">
                    {{ $t('mytonie.tracksFree', {
                      tracks: $t('tile.tracks', { n: tonie.chapter_count }),
                      free: formatDuration(tonie.seconds_remaining),
                    }) }}
                  </span>
                </span>
              </button>
            </div>
          </div>

          <div
            v-if="contentToniesSupported && household.contentTonies.length"
            class="mytonie-block"
          >
            <h6 class="mytonie-block-title">{{ $t('mytonie.contentTonies') }}</h6>
            <div class="tonie-overview-list">
              <button
                v-for="tonie in household.contentTonies"
                :key="tonie.id"
                type="button"
                class="tonie-overview-card"
                @click="activeContentTonieId = tonie.id"
              >
                <img v-if="tonie.image" :src="tonie.image" :alt="tonie.title" />
                <span class="tonie-overview-info">
                  <span class="tonie-overview-name">{{ tonie.series || tonie.title }}</span>
                  <span v-if="tonie.series" class="tonie-overview-subtitle">{{ tonie.title }}</span>
                  <span class="tonie-overview-meta text-muted">
                    {{ formatDuration(tonie.seconds_present) }}
                  </span>
                </span>
              </button>
            </div>
          </div>
        </section>

        <p
          v-if="!contentToniesSupported"
          class="text-muted mytonie-hint"
          v-html="$t('mytonie.contentHint')"
        ></p>
      </div>
    </main>

    <HouseholdInfoModal
      v-if="activeHousehold"
      :household="activeHousehold"
      :toniebox-count="countFor(tonieboxes, activeHousehold.id)"
      :creative-tonie-count="countFor(creativetonies, activeHousehold.id)"
      :content-tonie-count="contentTonieCountForActiveHousehold"
      @close="activeHouseholdId = null"
      @renamed="patchList(households, $event)"
    />
    <TonieboxInfoModal
      v-if="activeToniebox"
      :toniebox="activeToniebox"
      @close="activeTonieboxId = null"
      @renamed="patchList(tonieboxes, $event)"
    />
    <TonieInfoModal
      v-if="activeCreativeTonie"
      :tonie="activeCreativeTonie"
      @close="activeCreativeTonieId = null"
      @changed="loadOverview"
      @renamed="patchList(creativetonies, $event)"
    />
    <ContentTonieInfoModal
      v-if="activeContentTonie"
      :content-tonie="activeContentTonie"
      @close="activeContentTonieId = null"
    />
  </div>
</template>

<script>
import { fetchMytonieOverview, formatDuration, extractErrorMessage } from '../api';
import navState from '../store/navigationStore';
import { escapeHtml } from '../i18n';
import HouseholdInfoModal from './HouseholdInfoModal.vue';
import TonieboxInfoModal from './TonieboxInfoModal.vue';
import TonieInfoModal from './TonieInfoModal.vue';
import ContentTonieInfoModal from './ContentTonieInfoModal.vue';

export default {
  components: {
    HouseholdInfoModal, TonieboxInfoModal, TonieInfoModal, ContentTonieInfoModal,
  },
  data() {
    return {
      loading: true,
      error: null,
      me: null,
      households: [],
      tonieboxes: [],
      creativetonies: [],
      contentTonies: [],
      contentToniesSupported: false,
      activeHouseholdId: null,
      activeTonieboxId: null,
      activeCreativeTonieId: null,
      activeContentTonieId: null,
    };
  },
  computed: {
    householdSections() {
      return this.households.map((household) => ({
        ...household,
        tonieboxes: this.tonieboxes.filter((box) => box.household.id === household.id),
        creativetonies: this.creativetonies.filter((tonie) => tonie.household.id === household.id),
        contentTonies: this.contentTonies.filter((tonie) => tonie.household.id === household.id),
      }));
    },
    activeHousehold() {
      return this.households.find((h) => h.id === this.activeHouseholdId) || null;
    },
    activeToniebox() {
      return this.tonieboxes.find((b) => b.id === this.activeTonieboxId) || null;
    },
    activeCreativeTonie() {
      return this.creativetonies.find((t) => t.id === this.activeCreativeTonieId) || null;
    },
    activeContentTonie() {
      return this.contentTonies.find((t) => t.id === this.activeContentTonieId) || null;
    },
    contentTonieCountForActiveHousehold() {
      if (!this.contentToniesSupported || !this.activeHousehold) return null;
      return this.countFor(this.contentTonies, this.activeHousehold.id);
    },
  },
  async created() {
    try {
      await this.loadOverview();
    } catch (e) {
      this.error = extractErrorMessage(e);
    } finally {
      this.loading = false;
    }
  },
  methods: {
    formatDuration,
    esc: escapeHtml,
    countFor(list, householdId) {
      return list.filter((item) => item.household.id === householdId).length;
    },
    patchList(list, updated) {
      const index = list.findIndex((item) => item.id === updated.id);
      if (index !== -1) list.splice(index, 1, updated);
    },
    async loadOverview() {
      const data = await fetchMytonieOverview();
      this.me = data.me;
      this.households = data.households;
      this.tonieboxes = data.tonieboxes;
      this.creativetonies = data.creativetonies;
      this.contentTonies = data.content_tonies;
      this.contentToniesSupported = data.content_tonies_supported;
    },
    goHome() {
      if (navState.hasInAppHistory) {
        this.$router.back();
      } else {
        this.$router.push({ name: 'collections' }).catch(() => {});
      }
    },
  },
};
</script>

<style scoped>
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
  padding-top: 0.75rem;
  padding-bottom: 0.75rem;
}
.toolbar-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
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

.mytonie-error {
  color: #c0392b;
}
.mytonie-me {
  color: #6b7573;
  margin-bottom: 1.25rem;
}
.household-heading {
  display: block;
  background: none;
  border: none;
  padding: 0;
  margin: 0 0 0.5rem;
  cursor: pointer;
  text-align: left;
}
.household-heading .tonie-overview-title {
  margin-bottom: 0;
  transition: color 0.15s ease-in-out;
}
.household-heading:hover .tonie-overview-title {
  color: #0e8074;
}
.tonie-overview-title {
  font-size: 0.85rem;
  font-weight: 700;
  color: #6b7573;
  text-transform: uppercase;
  letter-spacing: 0.03em;
}
.mytonie-block {
  margin-bottom: 1rem;
}
.mytonie-block-title {
  font-size: 0.75rem;
  font-weight: 600;
  color: #9aa5a4;
  margin-bottom: 0.4rem;
}
.tonie-overview-list {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}
.tonie-overview-card {
  box-sizing: border-box;
  display: flex;
  align-items: center;
  gap: 0.7rem;
  border: 2px solid #dde3e2;
  background: #fff;
  border-radius: 10px;
  padding: 0.5rem 0.85rem;
  width: 260px;
  flex: 0 0 260px;
  height: 84px;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s ease-in-out;
}
.tonie-overview-card:hover {
  border-color: #0e8074;
}
.tonie-overview-card img {
  width: 44px;
  height: 44px;
  object-fit: cover;
  border-radius: 50%;
  flex-shrink: 0;
}
.tonie-overview-info {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 0.15rem;
  min-width: 0;
}
.tonie-overview-name {
  font-weight: 600;
  font-size: 0.9rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.tonie-overview-subtitle {
  font-size: 0.8rem;
  color: #6b7573;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.tonie-overview-meta {
  font-size: 0.75rem;
  display: flex;
  align-items: center;
  gap: 0.35rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.mytonie-hint {
  font-size: 0.8rem;
}
@media (max-width: 600px) {
  .tonie-overview-card {
    width: 100%;
    flex: 1 1 100%;
  }
}
</style>
