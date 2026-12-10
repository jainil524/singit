<template>
  <div class="pending">
    <h2 class="metal">{{ song.name || song.title }}</h2>
    <template v-if="song.status === 'error'">
      <p class="error-text msg" role="alert">{{ song.error }}</p>
      <div class="actions">
        <button v-if="song.url" class="btn btn-main" @click="$emit('retry')"><Icon name="retry" /> Try again</button>
        <button class="btn" @click="$emit('remove')">Remove song</button>
      </div>
    </template>
    <template v-else>
      <p class="quiet">{{ summary }}</p>
      <ol>
        <li v-for="(s, i) in steps" :key="s.name" :class="{ done: i < at, now: i === at }">
          <span>{{ s.name }}</span>
          <span class="num small">{{ i === at && s.measured ? Math.round((song.progress || 0) * 100) + '%' : '' }}</span>
          <i :style="{ transform: `scaleX(${i < at ? 1 : i === at ? song.progress || 0 : 0})` }"></i>
        </li>
      </ol>
      <p class="faint small">You can keep singing other songs while this runs. It only happens once per song.</p>
      <button class="text-btn" @click="$emit('remove')">Remove from the queue</button>
    </template>
  </div>
</template>

<script>
import Icon from './Icon.vue';

const AT = { queued: 0, downloading: 0, waiting: 1, separating: 1, analyzing: 2 };

export default {
  name: 'SongPending',
  components: { Icon },
  props: { song: { type: Object, required: true }, ahead: { type: Number, default: 0 } },
  computed: {
    steps() {
      return [
        { name: this.song.source === 'upload' ? 'Read your file' : 'Download the audio', measured: true },
        { name: 'Lift the voice out of the music', measured: true },
        { name: 'Find every note the singer hits' },
      ];
    },
    at() { return this.song.source === 'upload' && this.song.status === 'queued' ? 1 : AT[this.song.status] || 0; },
    summary() {
      if (this.ahead > 0) return `${this.ahead} ${this.ahead === 1 ? 'song is' : 'songs are'} ahead of this one.`;
      if (this.song.status === 'separating' && this.song.duration) {
        const left = this.song.duration * 0.65 * (1 - (this.song.progress || 0));
        return left > 75 ? `About ${Math.round(left / 60)} minutes left.` : 'About a minute left.';
      }
      return 'Getting this song ready to sing.';
    },
  },
};
</script>

<style scoped>
.pending { display: grid; gap: 1.2rem; justify-items: start; align-content: center; min-height: calc(100vh - 160px); padding: 1rem var(--gutter) 2rem clamp(1.5rem, 5vw, 5rem); max-width: 760px; }
h2 { font-size: var(--t-2xl); }
ol { list-style: none; width: 100%; }
li { position: relative; display: flex; justify-content: space-between; padding: 0.9rem 0 0.8rem; border-bottom: 1px solid var(--line); color: var(--ink-3); }
li.now { color: var(--ink); font-weight: 550; }
li.done { color: var(--ink-2); }
li i { position: absolute; left: 0; bottom: -1px; width: 100%; height: 2px; background: var(--gold); box-shadow: 0 0 10px var(--gold); transform-origin: left; transition: transform 1s linear; }
.actions { display: flex; gap: 0.7rem; flex-wrap: wrap; }
.msg { font-size: var(--t-md); overflow-wrap: anywhere; }
</style>
