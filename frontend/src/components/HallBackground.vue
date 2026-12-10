<template>
  <div class="hall" :class="{ dim }" aria-hidden="true">
    <svg class="wheel" viewBox="-500 -500 1000 1000" fill="none" stroke="currentColor">
      <circle r="492" stroke-width="1.5" /><circle r="484" stroke-width=".6" />
      <circle r="468" stroke-width="16" stroke-dasharray="1 7.168" opacity=".7" />
      <circle r="462" stroke-width="28" stroke-dasharray="2 238.9" />
      <circle r="446" stroke-width=".6" /><circle r="392" stroke-width="1" /><circle r="386" stroke-width=".5" />
      <g v-for="i in 12" :key="i" :transform="`rotate(${i * 30})`">
        <path d="M0-440v40" stroke-width=".8" /><path d="M0-424l5 8-5 8-5-8z" fill="currentColor" stroke="none" />
        <path d="M0-386A386 386 0 0 1 193-334L0 0z" stroke-width=".35" opacity=".55" />
      </g>
      <circle v-for="r in [300, 262, 170]" :key="r" :r="r" stroke-width=".7" :stroke-dasharray="r === 262 ? '3 6' : null" />
    </svg>
    <canvas ref="canvas"></canvas>
  </div>
</template>

<script>
import { Ambience } from '../lib/ambience';
import { prefs, calm } from '../lib/prefs';

export default {
  name: 'HallBackground',
  props: {
    level: { type: Number, default: 0 },     // loudness of the voice, 0 to 1
    height: { type: Number, default: 0.2 },
    paused: { type: Boolean, default: false },
    dim: { type: Boolean, default: false },   // behind pages with a lot to read
  },
  data: () => ({ prefs }),
  watch: {
    level(v) { this.scene.setLevel(v); },
    paused: 'run',
    'prefs.effects': 'run',
  },
  mounted() {
    this.scene = new Ambience(this.$refs.canvas, { height: this.height });
    this.run();
  },
  beforeDestroy() { this.scene.destroy(); },
  methods: {
    run() {
      if (this.paused) this.scene.stop();
      else if (calm()) this.scene.hold();
      else this.scene.play();
    },
  },
};
</script>

<style scoped>
.hall {
  position: absolute; inset: 0; overflow: hidden; pointer-events: none;
  background:
    radial-gradient(75% 65% at 88% -8%, color-mix(in srgb, var(--haze) 42%, transparent), transparent 62%),
    radial-gradient(60% 46% at 50% 108%, color-mix(in srgb, var(--haze) 30%, transparent), transparent 70%),
    radial-gradient(46% 60% at -6% 42%, color-mix(in srgb, var(--haze) 20%, transparent), transparent 70%);
}
canvas { position: absolute; inset: 0; width: 100%; height: 100%; transition: opacity 0.9s var(--ease); }
.dim canvas { opacity: 0.5; }
.wheel { position: absolute; width: max(86vw, 1000px); left: -34vw; bottom: -46vw; color: var(--gold); opacity: 0.2; animation: turn 420s linear infinite; }
[data-effects='calm'] .wheel { animation: none; }
[data-effects='off'] canvas { opacity: 0.6; }
@keyframes turn { to { transform: rotate(360deg); } }
</style>
