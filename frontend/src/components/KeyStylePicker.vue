<template>
  <div class="styles" role="radiogroup" aria-label="Key style">
    <button v-for="s in styles" :key="s.id" role="radio" :aria-checked="String(value === s.id)" class="card" @click="$emit('input', s.id)">
      <canvas :ref="'c-' + s.id" aria-hidden="true"></canvas>
      <span class="text"><strong>{{ s.name }}</strong><span class="small quiet">{{ s.words }}</span></span>
    </button>
  </div>
</template>

<script>
import { KEY_STYLES } from '../lib/keys';
import { Stage } from '../lib/stage';
import { calm } from '../lib/prefs';

// a little tune to show every state: held notes, a slide, one note sung too high, one not sung at all
const TUNE = [[0.3, 62], [0.95, 64], [1.6, 66], [2.35, 67], [3.3, 69], [4.0, 67], [4.6, 66], [5.3, 64], [6.1, 62], [6.9, 64]];
const NOTES = TUNE.map(([start, midi], i) => ({ start, end: (TUNE[i + 1] ? TUNE[i + 1][0] : start + 0.9) - 0.12, midi }));
const LOOP = 8.2;

/** Where the pretend singer is at time t: on the note, with vibrato, except where a beginner would slip. */
function sung(t) {
  const n = NOTES.find((x) => t >= x.start + 0.06 && t <= x.end + 0.04);
  if (!n) return null;
  const i = NOTES.indexOf(n);
  if (i === 6) return null;                       // not sung
  if (i === 4 && t < n.start + 0.45) return n.midi + 1.3; // too high, then found
  return n.midi + 0.12 * Math.sin(t * 34);
}

export default {
  name: 'KeyStylePicker',
  props: { value: { type: String, required: true } },
  data: () => ({ styles: KEY_STYLES }),
  mounted() {
    this.stages = KEY_STYLES.map((s) => {
      const st = new Stage(this.$refs[`c-${s.id}`][0], NOTES, 0.5, { style: s.id });
      st.range = { low: 59, high: 72 };
      st.layout = (w, h) => {
        const keyW = 30, nowX = keyW + Math.round((w - keyW) * 0.24);
        return { keyW, nowX, pps: (w - nowX) / 4, rowH: h / 14, low: 59, high: 72 };
      };
      return st;
    });
    this.visible = true;
    this.io = new IntersectionObserver(([e]) => { this.visible = e.isIntersecting; if (this.visible) this.loop(); });
    this.io.observe(this.$el);
    this.onTheme = () => this.still();
    window.addEventListener('singit-theme', this.onTheme);
    this.start = performance.now();
    if (calm()) this.still(); else this.loop();
  },
  beforeDestroy() {
    this.dead = true;
    cancelAnimationFrame(this.raf);
    this.io.disconnect();
    window.removeEventListener('singit-theme', this.onTheme);
  },
  deactivated() { cancelAnimationFrame(this.raf); this.raf = null; },
  activated() { if (calm()) this.still(); else this.loop(); },
  methods: {
    /** One finished picture, for people who want no motion. */
    still() {
      for (const st of this.stages) {
        st.reset(0);
        for (let t = 0; t <= 5.2; t += 1 / 30) { st.lastReal = performance.now() - 33; st.frame(t, sung(t), 0.08); }
      }
    },
    loop() {
      if (this.raf || this.dead || calm()) return;
      const tick = () => {
        this.raf = null;
        if (this.dead || !this.visible || calm()) return;
        const t = ((performance.now() - this.start) / 1000) % LOOP;
        for (const st of this.stages) {
          if (st.lastT != null && t < st.lastT) st.reset(0);
          st.frame(t, sung(t), 0.08);
        }
        this.raf = requestAnimationFrame(tick);
      };
      this.raf = requestAnimationFrame(tick);
    },
  },
};
</script>

<style scoped>
.styles { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 330px), 1fr)); gap: 1rem; }
.card { position: relative; display: grid; grid-template-rows: 116px auto; text-align: left; background: rgba(var(--bg-rgb), 0.85); isolation: isolate; }
.card::before { content: ''; position: absolute; inset: 0; border: 1px solid var(--line); pointer-events: none; transition: border-color 0.2s, box-shadow 0.2s; z-index: 1; }
.card:hover::before { border-color: var(--line-strong); }
.card[aria-checked='true']::before { border-color: var(--light); box-shadow: 0 0 0 1px var(--gold), 0 0 28px rgba(var(--gold-rgb), 0.3); }
canvas { width: 100%; height: 116px; display: block; background: var(--bg-900); }
.text { display: grid; gap: 0.15rem; padding: 0.7rem 0.9rem 0.85rem; }
.text strong { font-weight: 600; }
.card[aria-checked='true'] strong { color: var(--light); }
[data-daylight='yes'] .card[aria-checked='true'] strong { color: var(--deep); }
</style>
