<template>
  <div class="map" @mousemove="hover" @mouseleave="peek = null">
    <canvas ref="canvas" aria-hidden="true"></canvas>
    <input type="range" min="0" :max="Math.max(1, Math.floor(duration - 5))" step="1" :value="start" @input="$emit('start', Number($event.target.value))"
      aria-label="Where to start singing" :aria-valuetext="formatTime(start)" />
    <p v-if="peek" class="peek small" :style="{ left: peek.x + '%' }" :class="{ right: peek.x > 60 }"><b class="num">{{ formatTime(peek.t) }}</b> {{ peek.text }}</p>
  </div>
</template>

<script>
import { formatTime } from '../lib/music';
import { lyricAt } from '../lib/lyrics';
import { C } from '../lib/themes';

export default {
  name: 'MelodyMap',
  props: {
    notes: { type: Array, required: true }, duration: { type: Number, required: true },
    start: { type: Number, default: 0 }, end: { type: Number, default: null }, lyrics: { type: Object, default: null },
  },
  data: () => ({ peek: null }),
  watch: { start: 'draw', end: 'draw', notes: 'draw' },
  mounted() {
    this.ro = new ResizeObserver(() => this.draw());
    this.ro.observe(this.$el);
    window.addEventListener('singit-theme', this.draw);
  },
  beforeDestroy() {
    this.ro.disconnect();
    window.removeEventListener('singit-theme', this.draw);
  },
  methods: {
    formatTime,
    hover(e) {
      const r = this.$el.getBoundingClientRect();
      const f = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width));
      const t = f * this.duration;
      this.peek = { x: f * 100, t, text: lyricAt(this.lyrics, t) };
    },
    draw() {
      const c = this.$refs.canvas;
      if (!c || !c.clientWidth) return;
      const dpr = Math.min(2, window.devicePixelRatio || 1), w = c.clientWidth, h = c.clientHeight;
      c.width = w * dpr;
      c.height = h * dpr;
      const ctx = c.getContext('2d');
      ctx.scale(dpr, dpr);
      const ms = this.notes.map((n) => n.midi).sort((a, b) => a - b);
      const lo = ms[Math.floor(ms.length * 0.01)] - 1, hi = ms[Math.floor(ms.length * 0.99)] + 1;
      const x = (t) => (t / this.duration) * w;
      const y = (m) => h - 6 - ((Math.max(lo, Math.min(hi, m)) - lo) / Math.max(1, hi - lo)) * (h - 12);
      const end = this.end || this.duration;
      for (const n of this.notes) {
        const inside = n.end > this.start && n.start < end;
        ctx.fillStyle = `rgba(${C.gold},${inside ? 1 : 0.28})`;
        ctx.fillRect(x(n.start), y(n.midi) - 1.25, Math.max(1.5, x(n.end) - x(n.start)), 2.5);
      }
      const mark = (t) => {
        ctx.fillStyle = `rgb(${C.daylight ? C.deep : C.light})`;
        ctx.fillRect(x(t) - 0.5, 0, 1, h);
        ctx.beginPath();
        ctx.moveTo(x(t) - 5, 0); ctx.lineTo(x(t) + 5, 0); ctx.lineTo(x(t), 7);
        ctx.fill();
      };
      if (this.start > 0) mark(this.start);
      if (this.end) mark(this.end);
    },
  },
};
</script>

<style scoped>
.map { position: relative; height: 112px; border-block: 1px solid var(--line); }
.map:focus-within { outline: 2px solid var(--light); outline-offset: 3px; }
canvas { width: 100%; height: 100%; display: block; }
input { position: absolute; inset: 0; height: 100%; opacity: 0; cursor: pointer; }
.peek { position: absolute; top: 0; bottom: 0; padding: 0.2rem 0.6rem; border-left: 1px solid var(--light); pointer-events: none; white-space: nowrap; max-width: 60%; overflow: hidden; text-overflow: ellipsis; text-shadow: 0 0 8px var(--bg-900), 0 0 8px var(--bg-900), 0 0 3px var(--bg-900); }
.peek.right { transform: translateX(-100%); border-left: 0; border-right: 1px solid var(--light); text-align: right; }
.peek b { color: var(--gold); margin-right: 0.3rem; }
</style>
