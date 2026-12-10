<template>
  <div class="songs" :class="['view-' + view, { 'detail-open': detailOpen }]" @dragenter.prevent="dragIn" @dragover.prevent @dragleave="dragOut" @drop.prevent="drop">
    <section v-show="view === 'setup'" class="library" aria-label="Your songs">
      <header>
        <h1 class="metal">Songs</h1>
        <button class="btn btn-sm" @click="adding = !adding" :aria-expanded="String(adding || !songs.length)" v-if="songs.length">
          <Icon :name="adding ? 'close' : 'plus'" :size="16" /> {{ adding ? 'Close' : 'Add songs' }}
        </button>
      </header>
      <AddSongs v-if="!loading && !offline && (adding || !songs.length)" ref="add" :first="!songs.length" @added="onAdded" />
      <p v-if="error" class="error-text" role="alert">{{ error }}</p>
      <SongList :songs="songs" :selected-id="selectedId" @select="select" @sing="sing" />
    </section>

    <section v-if="selected" class="detail" aria-label="Selected song">
      <button v-if="view === 'setup'" class="btn btn-sm to-list" @click="detailOpen = false"><Icon name="back" :size="16" /> All songs</button>
      <SingAlong v-if="selected.status === 'ready'" ref="sing" :key="selected.id" :song="selected"
        @view="view = $event" @scored="scored" @remove="remove(selected)" />
      <SongPending v-else :key="selected.id" :song="selected" :ahead="ahead" @retry="retry(selected)" @remove="remove(selected)" />
    </section>

    <div v-if="dropping" class="drop"><p>Drop your songs to add them</p></div>
  </div>
</template>

<script>
import { api } from '../lib/api';
import Icon from './Icon.vue';
import AddSongs from './AddSongs.vue';
import SongList from './SongList.vue';
import SongPending from './SongPending.vue';
import SingAlong from './SingAlong.vue';
import { refreshProgress } from '../lib/progress';

const SETTLED = ['ready', 'error'];

export default {
  name: 'SongMode',
  components: { Icon, AddSongs, SongList, SongPending, SingAlong },
  props: { open: { type: String, default: null }, part: { type: Object, default: null } }, // a song to show, and a part of it to practice
  data() {
    return { songs: [], selectedId: null, view: 'setup', adding: false, detailOpen: false, loading: true, offline: false, error: null, dropping: false };
  },
  computed: {
    selected() { return this.songs.find((s) => s.id === this.selectedId) || null; },
    /** Songs that will be prepared before the selected one. */
    ahead() {
      const order = this.songs.filter((s) => !SETTLED.includes(s.status));
      const rank = { separating: 0, analyzing: 0, waiting: 1, downloading: 2, queued: 3 };
      order.sort((a, b) => (rank[a.status] - rank[b.status]) || 0);
      return Math.max(0, order.findIndex((s) => s.id === this.selectedId));
    },
  },
  watch: {
    view(v) { this.$emit('stage', v === 'stage'); },
    open: 'openAsked',
  },
  activated() {
    if (this.mountedOnce && this.view === 'setup') this.refresh();
    this.openAsked();
  },
  async mounted() {
    this.dragDepth = 0;
    await this.refresh();
    this.mountedOnce = true;
    this.openAsked();
    this.timer = setInterval(() => {
      if (this.view === 'setup' && (this.offline || this.songs.some((s) => !SETTLED.includes(s.status)))) this.refresh();
    }, 1500);
  },
  beforeDestroy() { clearInterval(this.timer); },
  methods: {
    /** Another page sent us here for one song. */
    async openAsked() {
      const song = this.open && this.songs.find((s) => s.id === this.open);
      if (!song || this.asked === this.open + JSON.stringify(this.part)) { if (!this.open) this.asked = null; return; }
      this.asked = this.open + JSON.stringify(this.part);
      this.select(song);
      await this.$nextTick();
      const sing = this.$refs.sing;
      if (!sing) return;
      sing.toSetup();
      if (this.part) sing.practiceWhenReady(this.part);
    },
    async refresh() {
      try {
        this.songs = await api.listSongs();
        if (this.offline) this.error = null;
        this.offline = false;
        if (!this.selected) {
          const first = this.songs.find((s) => s.status === 'ready') || this.songs[0];
          this.selectedId = first ? first.id : null;
        }
      } catch (e) {
        this.error = e.message;
        this.offline = true; // keep trying
      } finally {
        this.loading = false;
      }
    },
    scored() {
      this.refresh();
      refreshProgress();
    },
    select(song) {
      this.error = null;
      this.selectedId = song.id;
      this.detailOpen = true;
    },
    sing(song) {
      this.select(song);
      this.$nextTick(() => { if (this.$refs.sing) this.$refs.sing.beginWhenReady(); });
    },
    async onAdded(id) {
      await this.refresh();
      if (id) this.selectedId = id;
    },
    async retry(song) {
      try {
        await api.addYoutube(song.url);
      } catch (e) {
        this.error = e.message;
      }
      this.refresh();
    },
    async remove(song) {
      try {
        await api.deleteSong(song.id);
        this.detailOpen = false;
      } catch (e) {
        this.error = e.message;
      }
      this.refresh();
    },
    // ----- drag and drop -----
    dragIn(e) {
      if (this.view !== 'setup' || ![...e.dataTransfer.types].includes('Files')) return;
      this.dragDepth++;
      this.dropping = true;
    },
    dragOut() {
      this.dragDepth = Math.max(0, this.dragDepth - 1);
      if (!this.dragDepth) this.dropping = false;
    },
    async drop(e) {
      this.dragDepth = 0;
      if (!this.dropping) return;
      this.dropping = false;
      const files = [...e.dataTransfer.files];
      if (!files.length) return;
      this.adding = true;
      await this.$nextTick();
      this.$refs.add.uploadAll(files);
    },
  },
};
</script>

<style scoped>
.songs { flex: 1; display: grid; grid-template-columns: minmax(320px, 410px) minmax(0, 1fr); align-items: start; }
.view-report { display: block; }
.library { padding: 0.5rem 0 2rem var(--gutter); display: grid; gap: 1.2rem; align-content: start; height: calc(100vh - var(--bar)); height: calc(100dvh - var(--bar)); overflow-y: auto; position: sticky; top: 0; scrollbar-width: thin; scrollbar-color: var(--bg-500) transparent; }
.library::before { content: ''; position: fixed; z-index: -1; left: 0; top: 0; bottom: 0; width: 470px; background: linear-gradient(90deg, rgba(var(--bg-rgb), 0.86) 55%, transparent); pointer-events: none; }
.library h1 { font-size: 2.3rem; font-weight: 650; font-stretch: 116%; }
@media (max-width: 960px) { .library::before { display: none; } }
.library header { display: flex; justify-content: space-between; align-items: center; min-height: 48px; }
.detail { min-width: 0; }
.to-list { display: none; }
.drop { position: fixed; inset: 0; z-index: 40; display: grid; place-items: center; background: rgba(var(--bg-rgb), 0.88); pointer-events: none; }
.drop p { font-size: var(--t-xl); font-weight: 600; padding: 3rem 4rem; border: 1px dashed var(--gold); }
@media (max-width: 960px) {
  .songs { display: block; }
  .library { height: auto; position: static; padding-right: var(--gutter); }
  .detail { display: none; }
  .detail-open .library { display: none !important; }
  .detail-open .detail, .view-stage .detail, .view-report .detail { display: block; }
  .to-list { display: inline-flex; margin: 0 var(--gutter) 0.8rem; }
}
</style>
