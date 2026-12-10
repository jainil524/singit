<template>
  <div class="test" role="dialog" aria-modal="true" aria-labelledby="voice-test-title" @keydown.esc="close">
    <HallBackground :level="level" :height="0.05" dim />
    <header>
      <ol class="steps" aria-label="Steps">
        <li v-for="(s, i) in STEPS" :key="s.id" :class="{ done: i < at, now: i === at && singing }"><i></i>{{ s.short }}</li>
      </ol>
      <button class="icon-btn" @click="close" aria-label="Close the voice test"><Icon name="close" /></button>
    </header>

    <section class="words" aria-live="polite">
      <template v-if="phase === 'intro'">
        <h1 id="voice-test-title" class="metal">Find your range</h1>
        <p class="lead quiet">Three short parts, about a minute. Sing on “ah”, or hum. No need to push: Singit wants the notes that feel good to you.</p>
        <button class="btn btn-main btn-lg" @click="start"><Icon name="mic" /> Start the test</button>
      </template>
      <template v-else-if="phase === 'sing'">
        <h1 id="voice-test-title">{{ step.title }}</h1>
        <p class="lead quiet">{{ step.text }}</p>
        <div class="go">
          <div class="clock" :style="{ '--p': left / step.seconds }" role="timer" :aria-label="`${Math.ceil(left)} seconds left`"><span class="num">{{ Math.ceil(left) }}</span></div>
          <button class="btn" @click="next">{{ at < STEPS.length - 1 ? 'Next part' : 'Finish' }}</button>
        </div>
      </template>
      <template v-else-if="phase === 'reading'">
        <h1 id="voice-test-title" class="metal">Reading your voice</h1>
        <p class="lead quiet">Finding the lowest and highest notes you held, and where you sing most easily.</p>
      </template>
      <template v-else-if="phase === 'result'">
        <h1 id="voice-test-title" class="metal">{{ profile.low_name }} to {{ profile.high_name }}</h1>
        <p class="lead quiet">{{ profile.semitones }} steps. You sing most easily from {{ name(profile.comfy_low) }} to {{ name(profile.comfy_high) }}, the brighter band. That's closest to a {{ profile.voice_type.toLowerCase() }} voice.</p>
        <p class="quiet">Every song now shows which key suits you. Your range also grows as you sing: notes you reach again and again are added.</p>
        <div class="go">
          <button class="btn btn-main" @click="close">Done</button>
          <button class="btn" @click="again">Test again</button>
        </div>
      </template>
      <template v-else>
        <h1 id="voice-test-title">That didn't work</h1>
        <p class="lead quiet" role="alert">{{ error }}</p>
        <div class="go"><button class="btn btn-main" @click="again">Try again</button><button class="btn" @click="close">Close</button></div>
      </template>
    </section>

    <div class="keys" :class="{ live: phase === 'sing' }">
      <canvas ref="keys" aria-hidden="true"></canvas>
      <p class="reach small" aria-live="polite">{{ reachText }}</p>
    </div>
  </div>
</template>

<script>
import Icon from './Icon.vue';
import HallBackground from './HallBackground.vue';
import { openMic } from '../lib/recorder';
import { VoiceKeys } from '../lib/voiceKeys';
import { api } from '../lib/api';
import { prefs } from '../lib/prefs';
import { midiToName } from '../lib/music';
import { setVoice, voice } from '../lib/voice';

const STEPS = [
  { id: 'low', short: 'Low', seconds: 12, title: 'Slide down, then hold', text: 'Start on an easy note and slide slowly down to the lowest note that still feels comfortable. Hold it for a moment.' },
  { id: 'high', short: 'High', seconds: 12, title: 'Now slide up, then hold', text: 'From the middle, slide slowly up to the highest note that still feels comfortable. Hold it. Light and easy is fine.' },
  { id: 'easy', short: 'Easy', seconds: 14, title: 'Sing something you like', text: 'A few relaxed lines of any song, at the height that feels natural. This shows where your voice likes to be.' },
];

export default {
  name: 'VoiceTest',
  components: { Icon, HallBackground },
  data: () => ({ STEPS, phase: 'intro', at: 0, left: 0, level: 0, profile: null, error: null, span: null }),
  computed: {
    step() { return STEPS[this.at]; },
    singing() { return this.phase === 'sing'; },
    reachText() {
      if (this.phase === 'result' || !this.span) return '';
      const [a, b] = this.span;
      return a === b ? `You held ${midiToName(a)}` : `You reached ${midiToName(a)} to ${midiToName(b)}`;
    },
  },
  mounted() {
    this.keys = new VoiceKeys(this.$refs.keys, { low: 36, high: 84, style: prefs.key_style, paint: true, profile: voice.profile });
    this.idle();
    this.$el.focus && this.$el.querySelector('button').focus();
    document.documentElement.style.overflow = 'hidden';
  },
  beforeDestroy() {
    this.stopMic();
    cancelAnimationFrame(this.raf);
    document.documentElement.style.overflow = '';
  },
  methods: {
    name: midiToName,
    idle() {
      // the keys stay drawn between steps
      cancelAnimationFrame(this.raf);
      const draw = () => { this.keys.draw(performance.now() / 1000, null); };
      draw();
      this.onResize = draw;
      window.addEventListener('resize', draw, { once: true });
    },
    async start() {
      this.error = null;
      try {
        this.mic = await openMic();
      } catch (e) {
        this.fail(e.message);
        return;
      }
      this.keys.reset();
      this.marks = [];
      this.at = 0;
      this.phase = 'sing';
      this.stepStart = null;
      this.mic.start(({ midi, rms, time }) => {
        const t = time - this.mic.startTime;
        if (this.stepStart == null) this.stepStart = t;
        this.left = Math.max(0, this.step.seconds - (t - this.stepStart));
        this.level = midi == null ? 0 : Math.min(1, Math.sqrt(rms) * 2);
        this.keys.frame(t, midi, rms);
        const span = this.keys.span();
        if (span && (!this.span || span[0] !== this.span[0] || span[1] !== this.span[1])) this.span = span;
        if (this.left <= 0) this.next(t);
      });
    },
    next(t) {
      if (this.phase !== 'sing') return;
      const now = typeof t === 'number' ? t : this.mic.ctx.currentTime - this.mic.startTime;
      if (this.at < STEPS.length - 1) {
        this.marks.push(Math.max(0, now));
        this.at++;
        this.stepStart = now;
        return;
      }
      this.finish();
    },
    async finish() {
      this.phase = 'reading';
      this.level = 0;
      const { wav } = await this.mic.stop();
      this.stopMic();
      this.idle();
      try {
        const { voice: profile } = await api.testVoice(wav, this.marks);
        this.profile = profile;
        setVoice(profile);
        Object.assign(this.keys, { profile, paint: false, showRange: true });
        this.phase = 'result';
        this.keys.draw(performance.now() / 1000, null);
      } catch (e) {
        this.fail(e.message);
      }
    },
    fail(message) {
      this.stopMic();
      this.error = message;
      this.phase = 'error';
    },
    again() {
      this.span = null;
      Object.assign(this.keys, { paint: true, showRange: false });
      this.keys.reset();
      this.idle();
      this.start();
    },
    stopMic() {
      if (this.mic) { this.mic.close(); this.mic = null; }
    },
    close() {
      this.stopMic();
      voice.testing = false;
    },
  },
};
</script>

<style scoped>
.test { position: fixed; inset: 0; z-index: 40; display: grid; grid-template-rows: auto 1fr auto; background: var(--bg-900); animation: curtain 0.45s var(--ease); }
@keyframes curtain { from { opacity: 0; } }
.test > * { position: relative; }
.test > .hall { position: absolute; }
header { display: flex; justify-content: space-between; align-items: center; padding: 1rem var(--gutter) 0; }
.steps { display: flex; gap: 1.6rem; color: var(--ink-3); }
.steps li { display: flex; align-items: center; gap: 0.55rem; }
.steps i { width: 10px; height: 10px; transform: rotate(45deg); border: 1.5px solid var(--line-strong); }
.steps .now { color: var(--ink); }
.steps .now i { border-color: var(--light); box-shadow: 0 0 12px rgba(var(--gold-rgb), 0.8); }
.steps .done i { background: var(--metal); border-color: var(--light); }
.words { align-self: center; justify-self: center; display: grid; justify-items: center; text-align: center; gap: 1.1rem; width: min(760px, 100%); padding: 1rem var(--gutter); min-height: 300px; align-content: center; }
h1 { font-size: clamp(2.2rem, 5vw, 4.2rem); font-weight: 650; font-stretch: 112%; letter-spacing: -0.02em; line-height: 1; }
.lead { font-size: var(--t-lg); line-height: 1.45; max-width: 44ch; min-height: 3em; }
.go { display: flex; flex-wrap: wrap; justify-content: center; align-items: center; gap: 1rem 1.4rem; }
/* time left, as a gold ring that empties */
.clock { --p: 1; width: 64px; height: 64px; display: grid; place-items: center; border-radius: 50%; font-size: var(--t-lg); font-weight: 600;
  background: radial-gradient(closest-side, var(--bg-900) 86%, transparent 88%), conic-gradient(var(--gold) calc(var(--p) * 360deg), rgba(var(--gold-rgb), 0.14) 0); }
.keys { height: clamp(200px, 32vh, 300px); padding: 0 var(--gutter) 1.4rem; display: grid; grid-template-rows: minmax(0, 1fr) auto; }
.keys canvas { width: 100%; height: 100%; min-height: 0; display: block; }
.reach { text-align: center; color: var(--light); min-height: 1.5em; margin: 0.4rem auto 0; }
@media (max-width: 640px) { .steps { gap: 0.9rem; } }
</style>
