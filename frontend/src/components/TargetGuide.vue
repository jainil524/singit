<template>
  <div class="guide" :class="state">
    <div class="side target">
      <span class="small quiet">Sing this</span>
      <span class="note" :class="{ none: targetMidi == null }">{{ targetMidi != null ? name(targetMidi) : '–' }}</span>
      <span class="small faint num">{{ nextText }}</span>
    </div>
    <div class="middle">
      <p class="hint"><Icon :name="icon || 'check'" :size="22" :style="{ visibility: icon ? 'visible' : 'hidden' }" /> {{ hint }}</p>
      <div class="gauge" aria-hidden="true">
        <i class="zone"></i>
        <i v-show="diff != null" class="needle" :style="{ left: needle + '%' }"></i>
      </div>
      <p class="scale tiny faint" aria-hidden="true"><span>too low</span><span>too high</span></p>
    </div>
    <div class="side you">
      <span class="small quiet">You</span>
      <span class="note" :class="{ none: midi == null }">{{ midi != null ? name(midi) : '–' }}</span>
      <span class="small faint num">{{ distance }}</span>
    </div>
  </div>
</template>

<script>
import Icon from './Icon.vue';
import { midiToName } from '../lib/music';

export default {
  name: 'TargetGuide',
  components: { Icon },
  props: {
    midi: { type: Number, default: null },       // your pitch, already in the singer's octave
    targetMidi: { type: Number, default: null }, // the singer's pitch right now
    nextMidi: { type: Number, default: null },
    nextIn: { type: Number, default: null },
  },
  computed: {
    diff() { return this.midi != null && this.targetMidi != null ? this.midi - this.targetMidi : null; },
    state() { return this.diff == null ? 'rest' : Math.abs(this.diff) <= 0.5 ? 'on' : 'off'; },
    icon() { return this.diff == null ? null : this.state === 'on' ? 'check' : this.diff < 0 ? 'up' : 'down'; },
    hint() {
      if (this.targetMidi == null) return 'Listen';
      if (this.diff == null) return 'Sing';
      if (this.state === 'on') return 'On the note';
      const dir = this.diff < 0 ? 'higher' : 'lower', a = Math.abs(this.diff);
      return a < 1.5 ? `A little ${dir}` : a < 3 ? `Go ${dir}` : `Much ${dir}`;
    },
    distance() {
      if (this.diff == null) return '';
      const a = Math.abs(this.diff);
      return a <= 0.5 ? '' : `${a.toFixed(1)} semitones ${this.diff < 0 ? 'low' : 'high'}`;
    },
    nextText() {
      if (this.nextMidi == null || this.nextIn == null || this.nextIn > 9.9) return '';
      return this.nextIn > 1 ? `then ${this.name(this.nextMidi)} in ${this.nextIn.toFixed(0)} s` : `then ${this.name(this.nextMidi)}`;
    },
    needle() { return 50 + Math.max(-3, Math.min(3, this.diff || 0)) * (50 / 3); },
  },
  methods: { name: midiToName },
};
</script>

<style scoped>
.guide { display: grid; grid-template-columns: minmax(0, 1fr) minmax(200px, 1.5fr) minmax(0, 1fr); align-items: center; gap: clamp(0.75rem, 3vw, 2.5rem); width: 100%; max-width: 820px; }
.side { display: grid; line-height: 1.2; }
.target { justify-items: end; text-align: right; }
.side > :last-child { min-height: 1.25em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.note { font-variant-numeric: tabular-nums; }
.note { font-size: clamp(2.4rem, 5vw, 3.9rem); font-weight: 650; line-height: 1.05; letter-spacing: -0.02em; }
.target .note { color: var(--gold); }
.you .note { color: var(--ink-3); }
.on .you .note { color: var(--light); text-shadow: 0 0 30px rgba(var(--gold-rgb), 0.8); }
.off .you .note { color: var(--off); }
.guide .note.none { font-weight: 200; color: var(--bg-500); }
.middle { display: grid; gap: 0.35rem; }
.hint { display: flex; justify-content: center; align-items: center; gap: 0.4rem; font-size: var(--t-lg); font-weight: 600; color: var(--ink-3); height: 1.6em; white-space: nowrap; }
.hint .icon { width: 22px; }
.on .hint { color: var(--light); }
.off .hint { color: var(--off); }
.gauge { position: relative; height: 16px; background: repeating-linear-gradient(90deg, var(--bg-500) 0 1px, transparent 1px calc(100% / 12)) 0 100% / calc(100% + 1px) 6px no-repeat, linear-gradient(var(--bg-500), var(--bg-500)) 0 50% / 100% 1px no-repeat; }
.zone { position: absolute; top: 4px; bottom: 4px; left: calc(50% - 100% / 12); width: calc(100% / 6); border-inline: 1px solid var(--gold); background: rgba(var(--gold-rgb), 0.22); }
.on .zone { background: var(--gold); }
.needle { position: absolute; top: 1px; width: 14px; height: 14px; margin-left: -7px; background: var(--off); transform: rotate(45deg); transition: left 0.09s linear; box-shadow: 0 0 0 3px var(--bg-900); }
.on .needle { background: #fffdf4; box-shadow: 0 0 0 3px var(--bg-900), 0 0 18px 5px var(--gold); }
.scale { display: flex; justify-content: space-between; max-width: none; }
@media (max-width: 560px) {
  .guide { grid-template-columns: 1fr 1fr; }
  .middle { grid-column: 1 / -1; order: -1; }
}
</style>
