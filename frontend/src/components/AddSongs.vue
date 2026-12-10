<template>
  <div class="add plate">
    <p v-if="first" class="quiet">Your library is empty. Paste a link or drop in a song file, and Singit turns it into something you can sing along to.</p>
    <form @submit.prevent="submit(false)">
      <label class="small quiet" for="song-link">YouTube link to a song or a playlist</label>
      <input id="song-link" ref="link" v-model="url" type="url" placeholder="https://www.youtube.com/…" autocomplete="off" />
      <div v-if="url.trim()" class="row">
        <button v-if="hasVideo || !hasList" class="btn btn-main" :disabled="busy">Add this song</button>
        <button v-if="hasList" type="button" class="btn" :class="{ 'btn-main': !hasVideo }" :disabled="busy" @click="submit(true)">Add whole playlist</button>
      </div>
    </form>
    <label class="btn btn-sm file" :class="{ off: busy }">
      <Icon name="upload" :size="16" /> Choose files
      <input type="file" multiple accept="audio/*,video/mp4,.mp3,.wav,.m4a,.flac,.ogg" :disabled="busy" class="sr-only" @change="pick" />
    </label>
    <p v-if="message" class="small" :class="failed ? 'error-text' : 'done'" role="status">{{ message }}</p>
  </div>
</template>

<script>
import { api } from '../lib/api';
import Icon from './Icon.vue';

const plural = (n, one, many = one + 's') => `${n} ${n === 1 ? one : many}`;

export default {
  name: 'AddSongs',
  components: { Icon },
  props: { first: { type: Boolean, default: false } },
  data: () => ({ url: '', busy: false, message: '', failed: false }),
  computed: {
    hasList() { return /[?&]list=/.test(this.url); },
    hasVideo() { return /[?&]v=|youtu\.be\/|\/shorts\//.test(this.url); },
  },
  mounted() { if (!this.first) this.$refs.link.focus(); },
  methods: {
    say(text, failed = false) { this.message = text; this.failed = failed; },
    async submit(playlist) {
      const url = this.url.trim();
      if (!url || this.busy) return;
      if (!playlist && this.hasList && !this.hasVideo) playlist = true;
      this.busy = true;
      this.say(playlist ? 'Reading the playlist…' : '');
      try {
        if (playlist) {
          const r = await api.addPlaylist(url);
          const extra = [r.already && `${r.already} already in your library`, r.skipped && `${r.skipped} skipped (private or over 12 minutes)`].filter(Boolean);
          this.say(`Added ${plural(r.added.length, 'song')} from “${r.title}”${extra.length ? `, ${extra.join(', ')}` : ''}.`);
          this.$emit('added', r.added[0]);
        } else {
          const s = await api.addYoutube(url);
          this.say(s.status === 'ready' ? 'That song is already in your library.' : 'Added. It will be ready in a few minutes.');
          this.$emit('added', s.id);
        }
        this.url = '';
      } catch (e) {
        this.say(e.message, true);
      } finally {
        this.busy = false;
      }
    },
    pick(e) {
      const files = [...e.target.files];
      e.target.value = '';
      this.uploadAll(files);
    },
    async uploadAll(files) {
      this.busy = true;
      const problems = [];
      let ok = 0, first = null;
      for (const f of files) {
        this.say(files.length > 1 ? `Adding ${ok + problems.length + 1} of ${files.length}…` : 'Adding your file…');
        try {
          const s = await api.uploadSong(f);
          first = first || s.id;
          ok++;
        } catch (e) {
          problems.push(e.message);
        }
      }
      this.busy = false;
      if (problems.length) this.say(`${ok ? `Added ${plural(ok, 'song')}. ` : ''}${problems[0]}`, true);
      else this.say(`Added ${plural(ok, 'song')}.`);
      if (first) this.$emit('added', first);
    },
  },
};
</script>

<style scoped>
.add { display: grid; gap: 1rem; justify-items: start; }
form { display: grid; gap: 0.4rem; width: 100%; }
.row { display: flex; flex-wrap: wrap; gap: 0.6rem; margin-top: 0.9rem; }
.file { cursor: pointer; }
.file:focus-within { outline: 2px solid var(--voice); outline-offset: 3px; }
.file.off { opacity: 0.42; pointer-events: none; }
.done { color: var(--gold); }
</style>
