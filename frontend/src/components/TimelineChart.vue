<template>
  <div class="timeline">
    <canvas ref="canvas" role="img" :aria-label="`Notes from ${formatTime(start)} to ${formatTime(start + windowSize)}`"></canvas>
    <input v-if="duration > windowSize" type="range" min="0" :max="duration - windowSize" step="0.1" v-model.number="start"
      :style="{ '--v': (start / (duration - windowSize)) * 100 + '%' }" aria-label="Move through the recording" />
    <div class="foot small quiet">
      <ul><li v-for="l in legend" :key="l.label"><i :class="l.kind"></i>{{ l.label }}</li></ul>
      <span class="num" v-if="duration > windowSize">{{ formatTime(start) }} to {{ formatTime(start + windowSize) }}</span>
    </div>
  </div>
</template>

<script>
import { PianoRoll, rangeFor } from '../lib/pianoRoll';
import { formatTime } from '../lib/music';

export default {
  name: 'TimelineChart',
  props: {
    notes: { type: Array, default: () => [] },  // [{start, end, midi, verdict?}]
    curve: { type: Object, default: null },      // {fps, midi: []}
    windowSize: { type: Number, default: 15 },
    initialStart: { type: Number, default: 0 },
    legend: { type: Array, default: () => [] },  // [{label, kind: hit|off|missed|you}]
  },
  data() { return { start: this.initialStart }; },
  computed: {
    duration() {
      const c = this.curve ? this.curve.midi.length / this.curve.fps : 0;
      const n = this.notes.length ? this.notes[this.notes.length - 1].end : 0;
      return Math.max(c, n, 1);
    },
  },
  watch: {
    start() { this.draw(); },
    initialStart(v) { this.start = Math.min(v, Math.max(0, this.duration - this.windowSize)); },
  },
  mounted() {
    this.roll = new PianoRoll(this.$refs.canvas);
    this.range = rangeFor(this.notes.map((n) => n.midi).concat(this.curve ? this.curve.midi : []), 2, 12);
    this.times = this.curve ? this.curve.midi.map((_, i) => i / this.curve.fps) : [];
    this.start = Math.min(this.start, Math.max(0, this.duration - this.windowSize));
    this.onResize = () => this.draw();
    window.addEventListener('resize', this.onResize);
    window.addEventListener('singit-theme', this.onResize);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(this.onResize);
    this.draw();
  },
  beforeDestroy() {
    window.removeEventListener('resize', this.onResize);
    window.removeEventListener('singit-theme', this.onResize);
  },
  methods: {
    formatTime,
    draw() {
      if (!this.$refs.canvas) return;
      this.roll.draw({
        t0: this.start, t1: this.start + Math.min(this.windowSize, this.duration), ...this.range, notes: this.notes,
        series: this.curve ? [{ times: this.times, midis: this.curve.midi, width: 2 }] : [],
      });
    },
  },
};
</script>

<style scoped>
.timeline { display: grid; gap: 0.5rem; }
canvas { width: 100%; height: 300px; display: block; border-bottom: 1px solid var(--line); }
.foot { display: flex; justify-content: space-between; gap: 1rem; flex-wrap: wrap; }
ul { display: flex; gap: 1.3rem; flex-wrap: wrap; }
li { display: flex; align-items: center; gap: 0.5rem; }
i { width: 18px; height: 9px; border: 1px solid var(--ink-3); }
i.hit { background: rgba(var(--gold-rgb), 0.5); border-color: var(--gold); }
i.off { background: rgba(var(--off-rgb), 0.5); border-color: var(--off); }
i.you { height: 2px; border: 0; background: var(--voice); }
</style>
