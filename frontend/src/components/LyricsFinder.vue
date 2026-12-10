<template>
  <dialog ref="dialog" @close="$emit('close')" @cancel="onEscape" @pointerdown="pressedOutside = $event.target === $refs.dialog" @click="onClick">
    <div class="inner">
      <header><h2>{{ hasLyrics ? 'Change lyrics' : 'Find lyrics' }}</h2>
        <button class="icon-btn" @click="$refs.dialog.close()" aria-label="Close"><Icon name="close" /></button></header>
      <div class="choice" role="radiogroup" aria-label="Where the lyrics come from">
        <button role="radio" :aria-checked="String(tab === 'search')" @click="tab = 'search'">Search</button>
        <button role="radio" :aria-checked="String(tab === 'paste')" @click="tab = 'paste'">Paste your own</button>
      </div>

      <template v-if="tab === 'search'">
        <form @submit.prevent="search">
          <input v-model="query" type="text" placeholder="Song and artist" aria-label="Song and artist" />
          <button class="btn" :disabled="!query.trim() || busy">Search</button>
        </form>
        <ul v-if="results.length">
          <li v-for="r in results" :key="r.id">
            <div><strong>{{ r.track }}</strong>
              <span class="small quiet">{{ r.artist }}<template v-if="r.duration">, {{ formatTime(r.duration) }}</template><template v-if="!r.synced">, not timed</template></span></div>
            <button class="btn btn-sm" :disabled="busy" @click="use({ lrclib_id: r.id })">Use</button>
          </li>
        </ul>
        <p v-else-if="searched && !busy" class="quiet">Nothing found. Try only the song name, or paste the lyrics yourself.</p>
      </template>

      <template v-else>
        <textarea v-model="pasted" rows="9" aria-label="Lyrics" placeholder="One line of lyrics per row"></textarea>
        <p class="small quiet">Plain lyrics are placed roughly, phrase by phrase. Lyrics with times like [00:19.30] stay exact.</p>
        <button class="btn btn-main" :disabled="!pasted.trim() || busy" @click="use({ text: pasted })">Save lyrics</button>
      </template>

      <p v-if="error" class="error-text" role="alert">{{ error }}</p>
      <button v-if="hasLyrics" class="text-btn remove" :disabled="busy" @click="remove">Remove the current lyrics</button>
    </div>
  </dialog>
</template>

<script>
import { api } from '../lib/api';
import { formatTime } from '../lib/music';
import Icon from './Icon.vue';

export default {
  name: 'LyricsFinder',
  components: { Icon },
  props: { songId: { type: String, required: true }, initialQuery: { type: String, default: '' }, hasLyrics: { type: Boolean, default: false } },
  data() { return { tab: 'search', query: this.initialQuery, results: [], pasted: '', busy: false, error: null, searched: false }; },
  mounted() {
    this.pressedOutside = false;
    this.$refs.dialog.showModal();
    if (this.query) this.search();
  },
  methods: {
    formatTime,
    /**
     * A click beside the window closes it, but only if the press started there too: selecting text and letting go
     * past the edge also counts as a click outside. And never throw away lyrics someone is writing.
     */
    onClick(e) {
      if (e.target === this.$refs.dialog && this.pressedOutside && !this.pasted.trim()) this.$refs.dialog.close();
    },
    onEscape(e) {
      if (this.pasted.trim() && !window.confirm('Close without saving the lyrics you wrote?')) e.preventDefault();
    },
    async run(work) {
      this.busy = true;
      this.error = null;
      try { await work(); } catch (e) { this.error = e.message; } finally { this.busy = false; }
    },
    search() { return this.run(async () => { this.results = await api.searchLyrics(this.query.trim()); this.searched = true; }); },
    use(body) { return this.run(async () => { this.$emit('saved', await api.setLyrics(this.songId, body)); }); },
    remove() { return this.run(async () => { await api.deleteLyrics(this.songId); this.$emit('saved', { found: false }); }); },
  },
};
</script>

<style scoped>
dialog { margin: auto; width: min(620px, calc(100vw - 32px)); max-height: min(760px, calc(100vh - 48px)); border: 1px solid var(--gold); background: linear-gradient(160deg, rgba(var(--gold-rgb), 0.13), transparent 45%), var(--bg-800); box-shadow: 0 0 90px rgba(var(--gold-rgb), 0.22); color: var(--ink); overflow-y: auto; }
dialog::backdrop { background: rgba(var(--bg-rgb), 0.8); }
dialog[open] { animation: open 0.28s var(--ease); }
@keyframes open { from { opacity: 0; transform: translateY(10px); } }
.inner { padding: clamp(1.1rem, 4vw, 1.9rem); display: grid; gap: 1.1rem; justify-items: start; }
header { display: flex; justify-content: space-between; align-items: center; width: 100%; }
form { display: flex; gap: 0.7rem; width: 100%; align-items: end; }
ul { width: 100%; }
li { display: flex; justify-content: space-between; align-items: center; gap: 1rem; padding: 0.65rem 0; border-top: 1px solid var(--line); }
li div { min-width: 0; display: grid; }
li strong, li .small { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
li strong { font-weight: 550; }
.remove { color: var(--off); text-decoration-color: rgba(var(--off-rgb), 0.4); }
</style>
