<template>
  <div class="compass">
    <canvas ref="canvas" aria-hidden="true"></canvas>
    <div class="core"><slot /></div>
  </div>
</template>

<script>
import { Compass } from '../lib/compass';

export default {
  name: 'PitchCompass',
  props: {
    mode: { type: String, default: 'idle' },   // idle | live | print
    print: { type: Object, default: null },    // { notes, curve, from, to }
    excited: { type: Boolean, default: false }, // stronger rings, e.g. while the button is hovered
  },
  watch: {
    mode(v) { if (v === 'print') this.applyPrint(); else this.compass.setMode(v); },
    print() { this.applyPrint(); },
    excited(v) { this.compass.exciteTarget = v ? 1 : 0; },
  },
  mounted() {
    this.compass = new Compass(this.$refs.canvas);
    if (this.mode === 'print') this.applyPrint(); else this.compass.setMode(this.mode);
  },
  activated() { if (this.compass) this.compass.kick(); },
  beforeDestroy() { this.compass.destroy(); },
  methods: {
    applyPrint() { if (this.print) this.compass.setPrint(this.print); },
    setPlayhead(t) { this.compass.setPlayhead(t); },
    push(midi, rms) { this.compass.push(midi, rms); },
  },
};
</script>

<style scoped>
.compass { position: relative; aspect-ratio: 1; display: grid; place-items: center; }
canvas { position: absolute; inset: 0; width: 100%; height: 100%; }
.core { position: relative; width: 58%; text-align: center; display: grid; justify-items: center; }
</style>
