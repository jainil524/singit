<template>
  <div class="shell">
    <section v-if="state !== 'report'" class="free" :class="'is-' + state">
      <div class="words">
        <template v-if="state === 'idle'">
          <h1 class="metal">Sing anything</h1>
          <p class="lead quiet">
            The circle shows the note you're on, live. When you finish, Singit tells you what went well and what to practice.
          </p>
          <div class="actions">
            <button class="btn btn-main btn-lg" @click="start" @mouseenter="near = true" @mouseleave="near = false"
              @focus="near = true" @blur="near = false"><Icon name="mic" /> Start singing</button>
            <button class="text-btn" @click="$emit('page', 'song')">Sing along to a song instead</button>
          </div>
        </template>

        <template v-else-if="state === 'recording'">
          <p class="clock num metal" role="timer">{{ formatTime(elapsed) }}</p>
          <p class="lead quiet" aria-live="polite">{{ coachLine }}</p>
          <div class="actions">
            <button class="btn btn-main btn-lg" @click="stop">Finish and see report</button>
            <button class="btn" @click="reset">Cancel</button>
          </div>
        </template>

        <template v-else-if="state === 'analyzing'">
          <h1 class="metal">Reading your take</h1>
          <p class="lead quiet">Finding every note, then checking pitch, steadiness, vibrato and breath.</p>
        </template>

        <template v-else>
          <h1>That didn't work</h1>
          <p class="lead quiet" role="alert">{{ error }}</p>
          <div class="actions"><button class="btn btn-main" @click="reset">Try again</button></div>
        </template>
      </div>

      <PitchCompass ref="compass" class="dial" :mode="state === 'recording' ? 'live' : 'idle'" :excited="near || state === 'analyzing'">
        <button v-if="state === 'idle'" class="coin orb" @click="start" aria-label="Start singing"
          @mouseenter="near = true" @mouseleave="near = false"><Icon name="mic" :size="48" /></button>
        <div v-else-if="state === 'recording'" class="now" :class="{ on: centered, silent: liveMidi == null }">
          <span class="note">{{ liveMidi != null ? noteName : 'Sing' }}</span>
          <span class="small num">{{ centsText }}</span>
        </div>
      </PitchCompass>

      <canvas v-show="state === 'recording'" ref="roll" class="ribbon" aria-hidden="true"></canvas>
      <PracticeDeck v-if="state === 'idle'" class="deck" @page="$emit('page', $event)" @song="$emit('song', $event)" @take="$emit('take', $event)" />
    </section>

    <FreestyleReport v-else class="done" :report="report">
      <template #actions>
        <button class="btn btn-main" @click="again"><Icon name="mic" /> Sing again</button>
        <button class="btn" @click="reset">Done</button>
      </template>
    </FreestyleReport>
  </div>
</template>

<script>
import { openMic } from '../lib/recorder';
import { PianoRoll, rangeFor } from '../lib/pianoRoll';
import { api } from '../lib/api';
import { formatTime, midiToName, centsOff } from '../lib/music';
import Icon from './Icon.vue';
import PitchCompass from './PitchCompass.vue';
import FreestyleReport from './FreestyleReport.vue';
import PracticeDeck from './PracticeDeck.vue';
import { writeLocal } from '../lib/prefs';
import { refreshProgress } from '../lib/progress';

const WINDOW = 12; // seconds visible in the ribbon

export default {
  name: 'FreestyleMode',
  components: { Icon, PitchCompass, FreestyleReport, PracticeDeck },
  data() {
    return { state: 'idle', near: false, liveMidi: null, elapsed: 0, report: null, error: null, tooQuiet: false };
  },
  computed: {
    noteName() { return midiToName(this.liveMidi); },
    cents() { return this.liveMidi == null ? 0 : Math.round(centsOff(this.liveMidi)); },
    centered() { return this.liveMidi != null && Math.abs(this.cents) <= 20; },
    centsText() {
      if (this.liveMidi == null) return '';
      if (this.centered) return 'centered';
      return this.cents < 0 ? `${-this.cents} cents flat` : `${this.cents} cents sharp`;
    },
    coachLine() {
      if (this.tooQuiet) return "I can't hear you. Sing louder, move closer, or check which microphone your browser uses.";
      if (this.elapsed < 8) return 'Hold a few long notes, or sing a verse you know.';
      return 'A straight ray is a steady note. Ripples are vibrato.';
    },
  },
  created() {
    // large arrays that change every frame stay out of Vue's reactivity
    this.mic = null;
    this.times = [];
    this.midis = [];
    this.lastHeard = 0;
  },
  activated() { refreshProgress(); },
  deactivated() { if (this.state === 'recording') this.reset(); },
  beforeDestroy() { this.cleanup(); },
  methods: {
    formatTime,
    async start() {
      if (this.state !== 'idle') return;
      this.error = null;
      this.near = false;
      try {
        this.mic = await openMic();
      } catch (e) {
        this.error = e.message;
        this.state = 'error';
        return;
      }
      this.times = [];
      this.midis = [];
      this.lastHeard = 0;
      this.elapsed = 0;
      this.state = 'recording';
      await this.$nextTick();
      this.roll = new PianoRoll(this.$refs.roll);
      this.mic.start(({ midi, rms, time }) => {
        const t = time - this.mic.startTime;
        this.elapsed = Math.max(0, t);
        this.times.push(t);
        this.midis.push(midi);
        this.liveMidi = midi;
        if (midi != null) this.lastHeard = t;
        this.tooQuiet = t - this.lastHeard > 4;
        this.$refs.compass.push(midi, rms);
        this.$emit('level', midi == null ? 0 : Math.min(1, Math.sqrt(rms) * 2));
        this.drawRibbon(t);
      });
    },
    drawRibbon(now) {
      const t0 = Math.max(0, now - WINDOW * 0.96);
      const recent = [];
      for (let i = this.times.length - 1; i >= 0 && this.times[i] > now - 20; i--) recent.push(this.midis[i]);
      this.roll.draw({ t0, t1: t0 + WINDOW, ...rangeFor(recent, 2, 12), series: [{ times: this.times, midis: this.midis, width: 2.5 }] });
    },
    async stop() {
      if (this.state !== 'recording') return;
      this.state = 'analyzing';
      this.$emit('level', 0);
      const { wav, seconds } = await this.mic.stop();
      this.cleanup();
      if (seconds < 2) {
        this.error = 'That was too short to read. Sing for at least a few seconds.';
        this.state = 'error';
        return;
      }
      try {
        this.report = Object.freeze(await api.freestyle(wav));
        refreshProgress();
        this.rememberRange(this.report.range);
        this.state = 'report';
        window.scrollTo(0, 0);
      } catch (e) {
        this.error = e.message;
        this.state = 'error';
      }
    },
    /** The Songs page compares each song with your range. */
    rememberRange(r) {
      if (r.semitones < 7) return;
      writeLocal('singit-range', [r.low_midi, r.high_midi]);
    },
    cleanup() {
      if (this.mic) { this.mic.close(); this.mic = null; }
      this.$emit('level', 0);
    },
    reset() {
      this.cleanup();
      this.state = 'idle';
      this.report = null;
      this.error = null;
      this.liveMidi = null;
    },
    again() {
      this.reset();
      window.scrollTo(0, 0);
      this.$nextTick(this.start);
    },
  },
};
</script>

<style scoped>
.shell { flex: 1; display: flex; flex-direction: column; padding: 0 var(--gutter) clamp(1rem, 3vh, 2.2rem); overflow-x: clip; }
.done { width: 100%; max-width: 1500px; margin: 0 auto; padding-bottom: 3rem; }
.free { flex: 1; display: grid; grid-template-columns: minmax(280px, 5fr) 7fr; grid-template-rows: 1fr auto; align-items: center; gap: 1rem clamp(1rem, 4vw, 4rem); width: 100%; max-width: 1640px; margin: 0 auto; }
.deck { grid-column: 1 / -1; }
.words { display: grid; gap: 1.4rem; justify-items: start; }
h1 { font-size: clamp(2.6rem, min(7vw, 11vh), 6rem); font-weight: 650; font-stretch: 116%; letter-spacing: -0.03em; line-height: 0.95; }
.lead { font-size: var(--t-lg); line-height: 1.45; max-width: 34ch; }
.actions { display: flex; flex-wrap: wrap; align-items: center; gap: 0.8rem 1.4rem; margin-top: 0.6rem; }
.clock { font-size: clamp(3rem, 7vw, 6rem); font-weight: 600; line-height: 0.95; letter-spacing: -0.02em; }
.dial { width: 100%; max-width: max(330px, min(760px, calc(100vh - 262px))); justify-self: center; transition: max-width 0.6s var(--ease); }
.is-recording .dial { max-width: max(330px, min(760px, calc(100vh - 248px))); }
.orb { width: 53%; aspect-ratio: 1; }
.now { display: grid; justify-items: center; color: var(--off); }
.now.on { color: var(--light); text-shadow: 0 0 34px rgba(var(--gold-rgb), 0.85); }
[data-daylight='yes'] .now.on { color: var(--deep); text-shadow: none; }
.now.silent { color: var(--ink-3); }
.note { font-size: clamp(2.6rem, 7vw, 5rem); font-weight: 650; line-height: 1; letter-spacing: -0.02em; }
.ribbon { background: rgba(var(--bg-rgb), 0.72); grid-column: 1 / -1; width: 100%; height: 130px; -webkit-mask: linear-gradient(90deg, transparent, #000 6%); mask: linear-gradient(90deg, transparent, #000 6%); }
@media (max-width: 860px) {
  .free { grid-template-columns: 1fr; grid-template-rows: auto auto auto; align-content: center; gap: 1.2rem; }
  .dial, .is-recording .dial { order: -1; max-width: min(440px, 52vh); }
  .words { justify-items: center; text-align: center; }
  .actions { justify-content: center; }
  .ribbon { height: 90px; }
}
</style>
