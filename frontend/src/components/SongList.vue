<template>
  <ul class="list" @keydown.down.prevent="move(1)" @keydown.up.prevent="move(-1)" @keydown.enter="enter">
    <li v-for="s in songs" :key="s.id" :class="{ on: s.id === selectedId, busy: !settled(s), failed: s.status === 'error' }">
      <button :ref="'row-' + s.id" @click="$emit('select', s)" @dblclick="s.status === 'ready' && $emit('sing', s)" :aria-current="s.id === selectedId ? 'true' : null">
        <span class="thumb"><img v-if="s.thumbnail" :src="s.thumbnail" alt="" loading="lazy" referrerpolicy="no-referrer" @error="$event.target.style.visibility = 'hidden'" /></span>
        <span class="text">
          <strong>{{ s.name || s.title }}</strong>
          <span class="small">{{ line(s) }}</span>
        </span>
        <span v-if="s.best != null" class="best num" :title="`Your best score: ${s.best}`"><b>{{ grade(s.best) }}</b>{{ s.best }}</span>
      </button>
      <i v-if="!settled(s)" class="fill" :style="{ transform: `scaleX(${s.progress || 0})` }"></i>
    </li>
  </ul>
</template>

<script>
import { gradeOf } from '../lib/music';

export default {
  name: 'SongList',
  props: { songs: { type: Array, required: true }, selectedId: { type: String, default: null } },
  methods: {
    settled(s) { return s.status === 'ready' || s.status === 'error'; },
    grade(score) { return gradeOf(score).letter; },
    line(s) {
      const pct = `${Math.round((s.progress || 0) * 100)}%`;
      switch (s.status) {
        case 'ready': return s.by || s.artist || 'Your file';
        case 'queued': return 'In line to download';
        case 'downloading': return `Downloading ${pct}`;
        case 'waiting': return 'Downloaded, next in line';
        case 'separating': return `Lifting out the voice ${pct}`;
        case 'analyzing': return 'Finding the notes';
        default: return "Couldn't be prepared";
      }
    },
    move(step) {
      const i = this.songs.findIndex((s) => s.id === this.selectedId);
      const next = this.songs[Math.max(0, Math.min(this.songs.length - 1, i + step))];
      if (!next) return;
      this.$emit('select', next);
      this.$nextTick(() => { const b = this.$refs['row-' + next.id]; if (b && b[0]) b[0].focus(); });
    },
    enter(e) {
      // Enter on the row that is already selected starts it
      const s = this.songs.find((x) => x.id === this.selectedId);
      if (s && s.status === 'ready' && e.target === (this.$refs['row-' + s.id] || [])[0]) { e.preventDefault(); this.$emit('sing', s); }
    },
  },
};
</script>

<style scoped>
.list { display: grid; }
li { position: relative; border-top: 1px solid var(--line); }
li:last-child { border-bottom: 1px solid var(--line); }
button { display: grid; grid-template-columns: 92px minmax(0, 1fr) auto; gap: 0.9rem; align-items: center; width: 100%; padding: 0.7rem 1rem 0.7rem 0; text-align: left; position: relative; transition: padding 0.35s var(--ease); }
button:focus-visible { outline-offset: -2px; }
/* the chosen song slides forward under a band of light */
button::before { content: ''; position: absolute; inset: 0; background: linear-gradient(90deg, transparent, rgba(var(--gold-rgb), 0.34) 30%, rgba(var(--gold-rgb), 0.05)); transform: scaleX(0); transform-origin: left; transition: transform 0.45s var(--ease); }
li.on button { padding-left: 1rem; }
li.on button::before { transform: scaleX(1); }
li::after { content: ''; position: absolute; left: -4px; top: calc(50% - 4px); width: 8px; height: 8px; background: linear-gradient(135deg, #fff, var(--gold)); box-shadow: 0 0 14px var(--gold); transform: rotate(45deg) scale(0); transition: transform 0.3s var(--ease); }
li.on::after { transform: rotate(45deg) scale(1); }
.thumb { position: relative; height: 54px; background: linear-gradient(120deg, var(--light), var(--gold) 40%, var(--deep)); padding: 1.5px; clip-path: polygon(12px 0, 100% 0, calc(100% - 12px) 100%, 0 100%); }
li:not(.on) .thumb { background: var(--line-strong); }
.thumb img { width: 100%; height: 100%; object-fit: cover; filter: sepia(0.25) saturate(0.8) brightness(0.85); transition: filter 0.4s; clip-path: inherit; background: var(--bg-700); display: block; }
li.on img, button:hover img { filter: none; }
li.busy img, li.failed img { filter: grayscale(1) brightness(0.5); }
.text { position: relative; min-width: 0; display: grid; }
strong, .small { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
strong { font-weight: 550; line-height: 1.35; }
.small { color: var(--ink-3); }
li.busy .small { color: var(--gold); }
li.failed .small { color: var(--off); }
.best { position: relative; display: grid; justify-items: end; line-height: 1.15; color: var(--ink-3); font-size: var(--t-sm); }
.best b { color: var(--gold); font-size: var(--t-lg); font-weight: 650; font-stretch: 110%; }
.fill { position: absolute; left: 0; bottom: -1px; height: 1px; width: 100%; background: var(--gold); box-shadow: 0 0 8px var(--gold); transform-origin: left; transition: transform 1s linear; }
</style>
