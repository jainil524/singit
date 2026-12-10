<template>
  <section class="hero">
    <div class="words">
      <p class="grade" :class="'g-' + grade.letter"><span>{{ grade.letter }}</span></p>
      <h1 class="metal">{{ headline || grade.words }}</h1>
      <p class="quiet" v-if="detail">{{ detail }}</p>
      <Measures :items="measures" />
      <div class="actions"><slot name="actions" /></div>
    </div>
    <figure class="dial">
      <PitchCompass ref="compass" mode="print" :print="print">
        <span class="score num" :aria-label="`Score ${score} out of 100`"><span class="metal">{{ shown }}</span></span>
        <span class="quiet small">out of 100</span>
      </PitchCompass>
      <figcaption class="faint small">{{ caption }}</figcaption>
    </figure>
  </section>
</template>

<script>
import PitchCompass from './PitchCompass.vue';
import Measures from './Measures.vue';
import { gradeOf } from '../lib/music';
import { calm } from '../lib/prefs';

export default {
  name: 'ResultHero',
  components: { PitchCompass, Measures },
  props: {
    score: { type: Number, required: true },
    headline: { type: String, default: '' },
    detail: { type: String, default: '' },
    measures: { type: Array, required: true },
    print: { type: Object, required: true },
    caption: { type: String, default: '' },
  },
  data: () => ({ shown: 0 }),
  computed: { grade() { return gradeOf(this.score); } },
  mounted() {
    if (calm()) { this.shown = this.score; return; }
    const t0 = performance.now();
    const step = () => {
      const p = Math.min(1, (performance.now() - t0) / 1500);
      this.shown = Math.round(this.score * (1 - Math.pow(1 - p, 3)));
      if (p < 1) this.raf = requestAnimationFrame(step);
    };
    step();
  },
  beforeDestroy() { cancelAnimationFrame(this.raf); },
  methods: {
    setPlayhead(t) { if (this.$refs.compass) this.$refs.compass.setPlayhead(t); },
  },
};
</script>

<style scoped>
.hero { display: grid; grid-template-columns: minmax(300px, 5fr) 7fr; align-items: center; gap: clamp(1.5rem, 5vw, 5rem); }
.words { display: grid; gap: 1.1rem; justify-items: start; }
.words > .measures { width: 100%; }
h1 { font-size: var(--t-2xl); font-stretch: 112%; letter-spacing: -0.02em; }
/* the grade is a cut gem in a gold setting */
.grade { display: grid; place-items: center; width: 78px; height: 78px; position: relative; font-size: 2.3rem; font-weight: 720; font-stretch: 115%; line-height: 1; color: var(--light); margin-left: 6px; }
[data-daylight='yes'] .grade { color: var(--deep); }
.grade span { position: relative; padding-top: 0.12em; }
.grade::before { content: ''; position: absolute; inset: 11px; transform: rotate(45deg); background: linear-gradient(135deg, rgba(var(--light-rgb), 0.4), rgba(var(--gold-rgb), 0.08) 50%, rgba(var(--gold-rgb), 0.3)); border: 1.5px solid var(--gold); }
.grade::after { content: ''; position: absolute; inset: 4px; transform: rotate(45deg); border: 1px solid var(--line-strong); }
.grade.g-S { color: var(--on-metal); }
.g-S::before, .g-A::before { box-shadow: 0 0 46px rgba(var(--gold-rgb), 0.55); }
.g-S::before { background: var(--metal); }
.actions { display: flex; flex-wrap: wrap; gap: 0.7rem; margin-top: 0.6rem; }
.dial { width: 100%; max-width: min(640px, 76vh); justify-self: center; display: grid; gap: 0.8rem; justify-items: center; }
.dial .compass { width: 100%; }
.score { font-size: clamp(3.4rem, 9vw, 6.6rem); font-weight: 680; line-height: 0.95; letter-spacing: -0.03em; }
figcaption { text-align: center; max-width: 50ch; }
@media (max-width: 860px) {
  .hero { grid-template-columns: 1fr; gap: 1.5rem; }
  .dial { order: -1; max-width: 420px; }
}
</style>
