<template>
  <div class="lyrics" :class="prefs.lyrics_size">
    <transition name="rise" mode="out-in">
      <p v-if="current" :key="'l' + index" class="line"><span :style="{ '--p': progress + '%' }">{{ current.text }}</span></p>
      <p v-else-if="upcoming" key="wait" class="line waiting">{{ countdown > 0 ? `Lyrics in ${countdown}` : 'Now' }}</p>
      <p v-else key="end" class="line waiting">&nbsp;</p>
    </transition>
    <p class="next">{{ upcoming ? upcoming.text : '' }}</p>
  </div>
</template>

<script>
import { lineIndexAt } from '../lib/lyrics';
import { prefs } from '../lib/prefs';

export default {
  name: 'LyricsDisplay',
  props: { lines: { type: Array, required: true }, offset: { type: Number, default: 0 }, time: { type: Number, default: 0 } },
  data: () => ({ prefs }),
  computed: {
    t() { return this.time - this.offset; },
    index() { return lineIndexAt(this.lines, this.t); },
    current() {
      const ln = this.lines[this.index];
      return ln && this.t <= ln.end + 0.3 ? ln : null; // between lines, show what's coming instead
    },
    upcoming() { return this.lines[this.index + 1] || null; },
    countdown() { return this.upcoming ? Math.ceil(this.upcoming.start - this.t) : 0; },
    progress() {
      const ln = this.current;
      return ln ? Math.max(0, Math.min(100, ((this.t - ln.start) / Math.max(0.3, ln.end - ln.start)) * 100)) : 0;
    },
  },
};
</script>

<style scoped>
.lyrics { --k: 1; --line: calc(var(--k) * clamp(1.6rem, min(4vw, 5.4vh), 3.1rem)); text-align: center; height: calc(var(--line) * 2.5 + var(--k) * clamp(1rem, 1.8vw, 1.35rem) * 1.5 + 0.6rem); display: grid; grid-template-rows: 1fr auto; align-items: center; justify-items: center; gap: 0.3rem; padding: 0 1rem; overflow: hidden; }
p { max-width: 30ch; overflow-wrap: anywhere; }
.line { font-size: var(--line); max-height: 2.5em; overflow: hidden; font-weight: 600; font-stretch: 104%; line-height: 1.2; letter-spacing: -0.01em; text-wrap: balance; max-width: 26ch; }
.line span { background: linear-gradient(90deg, var(--gold), var(--light) var(--p), var(--ink) calc(var(--p) + 1%)); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; padding-block: 0.15em; }
.large { --k: 1.25; }
.huge { --k: 1.55; }
.waiting { color: var(--ink-3); font-weight: 450; font-variant-numeric: tabular-nums; }
.next { color: var(--ink-2); font-size: calc(var(--k) * clamp(1rem, 1.8vw, 1.35rem)); height: 1.5em; max-width: 60ch; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rise-enter-active { transition: opacity 0.16s, transform 0.22s var(--ease); }
.rise-leave-active { transition: opacity 0.08s; }
.rise-enter { opacity: 0; transform: translateY(0.35em); }
.rise-leave-to { opacity: 0; }
</style>
