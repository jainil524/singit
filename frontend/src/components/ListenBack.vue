<template>
  <section class="listen">
    <h2 class="heading">{{ take.kind === 'song' ? 'What you sang' : 'Listen back' }}</h2>

    <div class="plate player">
      <p v-if="!take.has_audio" class="quiet">
        There is no recording of this take, so you can look but not listen. New takes are recorded while “Keep my recordings” is on in Settings.
      </p>
      <div v-else class="transport">
        <button class="coin" @click="toggle" :aria-label="playing ? 'Pause' : 'Play'"><Icon :name="playing ? 'pause' : 'play'" :size="26" /></button>
        <div class="where">
          <input type="range" :min="from" :max="to" step="0.1" :value="now" @input="seek(Number($event.target.value))"
            :style="{ '--v': ((now - from) / Math.max(0.1, to - from)) * 100 + '%' }" aria-label="Position" :aria-valuetext="formatTime(now)" />
          <p class="small num"><span>{{ formatTime(now) }}</span><span class="says">{{ status }}</span><span class="faint">{{ formatTime(to) }}</span></p>
        </div>
        <div class="mix">
          <label class="small quiet">You<input type="range" min="0" max="1.5" step="0.05" v-model.number="youVolume" :style="{ '--v': (youVolume / 1.5) * 100 + '%' }" /></label>
          <template v-if="withSong">
            <label class="small quiet" :class="{ off: !backing }">Song<input type="range" min="0" max="1.5" step="0.05" v-model.number="songVolume" :disabled="!backing" :style="{ '--v': (songVolume / 1.5) * 100 + '%' }" /></label>
            <div class="choice small" role="radiogroup" aria-label="Play together with">
              <button v-for="b in backings" :key="b.name" role="radio" :aria-checked="String(backing === b.id)" @click="setBacking(b.id)">{{ b.name }}</button>
            </div>
          </template>
        </div>
      </div>
      <canvas ref="chart" @pointerdown="grab" @pointermove="drag" @pointerup="dragging = false" @pointercancel="dragging = false" role="img"
        aria-label="Your voice over the notes. The same positions are available with the slider."></canvas>
      <ul class="legend small quiet"><li v-for="l in legend" :key="l.label"><i :class="l.kind"></i>{{ l.label }}</li></ul>
      <p v-if="error" class="error-text" role="alert">{{ error }}</p>
    </div>

    <ol class="lines" v-if="lines.length">
      <li v-for="(l, i) in lines" :key="i" :class="{ now: i === current }">
        <button class="start num" @click="playFrom(l)" :disabled="!take.has_audio" :aria-label="`Play from ${formatTime(l.start)}`">{{ formatTime(l.start) }}</button>
        <div class="body">
          <p>{{ l.text || `Phrase ${i + 1}` }}</p>
          <span class="ribbon" aria-hidden="true"><i v-for="(n, k) in l.notes" :key="k" :class="kind(n)" :style="{ flexGrow: n.end - n.start }"></i></span>
        </div>
        <span class="pct num" :class="{ low: l.pct < 50 }">{{ l.pct }}%</span>
        <span class="do">
          <button v-if="withSong" class="btn btn-sm" :class="{ on: solo === 'original' && i === soloLine }" @click="only(l, i, 'original')">Singer</button>
          <button v-if="take.has_audio" class="btn btn-sm" :class="{ on: solo === 'you' && i === soloLine }" @click="only(l, i, 'you')">You</button>
          <button v-if="canPractice" class="text-btn small" @click="$emit('practice', { start: l.start, end: l.end })">Practice</button>
        </span>
      </li>
    </ol>
  </section>
</template>

<script>
import Icon from './Icon.vue';
import { PianoRoll, rangeFor } from '../lib/pianoRoll';
import { TakePlayer } from '../lib/takePlayer';
import { formatTime } from '../lib/music';

const WINDOW = 11;

export default {
  name: 'ListenBack',
  components: { Icon },
  props: {
    take: { type: Object, required: true },
    notes: { type: Array, required: true },     // [{start, end, midi, verdict}]
    curve: { type: Object, required: true },    // your voice, in the singer's octave
    from: { type: Number, required: true },
    to: { type: Number, required: true },
    lyrics: { type: Object, default: null },
    withSong: { type: Boolean, default: false }, // the song is still in the library
    canPractice: { type: Boolean, default: false },
    legend: { type: Array, default: () => [] },
    musicKey: { type: Number, default: 0 },      // the key the music was in
  },
  data() {
    return {
      now: this.from, playing: false, loading: false, solo: null, soloLine: -1, error: null, dragging: false,
      youVolume: 1, songVolume: 0.7, backing: this.withSong ? 'instrumental' : null,
    };
  },
  computed: {
    backings() { return [{ id: 'instrumental', name: 'Music' }, { id: 'original', name: 'Singer' }, { id: null, name: 'Only you' }]; },
    status() {
      if (this.loading) return this.musicKey && this.backing ? 'Moving the music to your key…' : 'Loading the sound…';
      if (this.solo === 'original') return 'The singer';
      if (this.solo === 'you') return 'You';
      return '';
    },
    /** The take cut into lyric lines, or into phrases when there are no lyrics. */
    lines() {
      let cuts;
      if (this.lyrics && this.lyrics.found) {
        const off = this.lyrics.offset || 0;
        cuts = this.lyrics.lines.map((l) => ({ start: l.start + off, text: l.text }));
      } else {
        cuts = this.notes.filter((n, i) => !i || n.start - this.notes[i - 1].end > 0.6).map((n) => ({ start: n.start }));
      }
      return cuts.map((c, i) => {
        const next = i + 1 < cuts.length ? cuts[i + 1].start : Infinity;
        const notes = this.notes.filter((n) => n.start >= c.start - 0.15 && n.start < next - 0.15);
        if (!notes.length) return null;
        const hit = notes.filter((n) => n.verdict === 'hit').length;
        return { start: Math.max(this.from, Math.min(c.start, notes[0].start) - 0.1), end: Math.min(this.to, notes[notes.length - 1].end + 0.15), text: c.text, notes, pct: Math.round((100 * hit) / notes.length) };
      }).filter(Boolean);
    },
    current() {
      let at = -1;
      for (let i = 0; i < this.lines.length && this.lines[i].start <= this.now + 0.05; i++) at = i;
      return at >= 0 && this.now <= this.lines[at].end + 0.4 && (this.playing || this.now > this.from) ? at : -1;
    },
  },
  watch: {
    youVolume(v) { this.player.setVolume('you', v); },
    songVolume(v) { this.player.setVolume('backing', v); },
  },
  created() {
    this.player = new TakePlayer({
      takeId: this.take.id, songId: this.take.song_id, key: this.musicKey, shift: this.take.audio_shift, from: this.from, to: this.to, onChange: () => this.sync(),
    });
    this.player.backing = this.backing;
    this.times = this.curve.midi.map((_, i) => i / this.curve.fps);
    this.range = rangeFor(this.notes.map((n) => n.midi), 2, 12);
  },
  mounted() {
    this.roll = new PianoRoll(this.$refs.chart);
    this.redraw = () => this.draw();
    window.addEventListener('resize', this.redraw);
    window.addEventListener('singit-theme', this.redraw);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(this.redraw);
    this.draw();
  },
  deactivated() { this.player.pause(); },
  beforeDestroy() {
    cancelAnimationFrame(this.raf);
    window.removeEventListener('resize', this.redraw);
    window.removeEventListener('singit-theme', this.redraw);
    this.player.destroy();
    this.$emit('time', null);
  },
  methods: {
    formatTime,
    kind(n) { return n.verdict === 'hit' ? 'hit' : n.verdict === 'missed' ? 'missed' : 'off'; },
    sync() {
      const p = this.player;
      this.playing = p.playing;
      this.loading = p.loading;
      this.solo = p.playing ? p.solo : null;
      this.now = p.position();
      this.$emit('time', this.now);
      this.draw();
      cancelAnimationFrame(this.raf);
      if (p.playing) this.raf = requestAnimationFrame(this.follow);
    },
    follow() {
      const at = this.player.position();
      this.draw(at);
      this.$emit('time', at);
      if (Math.abs(at - this.now) > 0.08) this.now = at; // the list and slider don't need 60 updates a second
      if (this.player.playing) this.raf = requestAnimationFrame(this.follow);
    },
    async run(work) {
      this.error = null;
      try { await work(); } catch (e) {
        this.error = e.message;
        this.player.stop(this.now);
      }
    },
    toggle() { if (this.playing) this.player.pause(); else this.run(() => this.player.play()); },
    seek(t) { this.run(() => this.player.seek(t)); },
    playFrom(l) { this.run(() => this.player.play(l.start)); },
    only(l, i, who) {
      if (this.solo === who && this.soloLine === i) { this.player.pause(); return; }
      this.soloLine = i;
      this.run(() => this.player.play(l.start, { until: l.end, only: who }));
    },
    setBacking(id) {
      this.backing = id;
      this.run(() => this.player.setBacking(id));
    },
    view(at) {
      const span = Math.min(WINDOW, Math.max(4, this.to - this.from));
      const t0 = Math.max(this.from - 0.3, Math.min(this.to + 0.3 - span, at - span * 0.35));
      return { t0, t1: t0 + span };
    },
    draw(at = this.now) {
      if (!this.$refs.chart) return;
      this.roll.draw({ ...this.view(at), ...this.range, notes: this.notes, now: at, series: [{ times: this.times, midis: this.curve.midi, width: 2.4 }] });
    },
    // dragging the picture moves through the take
    grab(e) {
      this.dragging = true;
      e.target.setPointerCapture(e.pointerId);
      const { t0, t1 } = this.view(this.now);
      const r = e.target.getBoundingClientRect();
      const t = t0 + ((e.clientX - r.left - 34) / (r.width - 34)) * (t1 - t0);
      this.held = { x: e.clientX, per: (t1 - t0) / (r.width - 34), at: t };
      this.seek(t);
    },
    drag(e) {
      if (!this.dragging || Math.abs(e.clientX - this.held.x) < 4) return;
      this.seek(this.held.at + (e.clientX - this.held.x) * this.held.per);
    },
  },
};
</script>

<style scoped>
.listen { display: grid; gap: 1.1rem; }
.player { display: grid; gap: 1rem; }
.transport { display: grid; grid-template-columns: auto minmax(180px, 1fr) auto; gap: 1rem clamp(1.2rem, 3vw, 2.6rem); align-items: center; }
.transport > .coin { width: 74px; height: 74px; }
.where p { display: flex; justify-content: space-between; max-width: none; }
.says { color: var(--gold); }
.mix { display: flex; align-items: center; flex-wrap: wrap; gap: 0.4rem 1.4rem; }
.mix label { display: flex; align-items: center; gap: 0.7rem; }
.mix label input { width: 96px; }
.mix label.off { opacity: 0.4; }
canvas { width: 100%; height: clamp(190px, 30vh, 290px); display: block; cursor: grab; touch-action: pan-y; border-block: 1px solid var(--line); }
canvas:active { cursor: grabbing; }
.legend { display: flex; flex-wrap: wrap; gap: 0.2rem 1.4rem; }
.legend li { display: flex; align-items: center; gap: 0.5rem; }
.legend i { width: 18px; height: 9px; border: 1px solid var(--ink-3); }
.legend i.hit { background: rgba(var(--gold-rgb), 0.5); border-color: var(--gold); }
.legend i.off { background: rgba(var(--off-rgb), 0.5); border-color: var(--off); }
.legend i.you { height: 2px; border: 0; background: var(--voice); }

.lines { display: grid; }
.lines li { position: relative; display: grid; grid-template-columns: 4rem minmax(0, 1fr) 3.4rem auto; gap: 0.4rem 1.1rem; align-items: center; padding: 0.75rem 0.9rem; border-bottom: 1px solid var(--line); transition: background 0.3s; }
.lines li.now { background: linear-gradient(90deg, rgba(var(--gold-rgb), 0.24), rgba(var(--gold-rgb), 0.04)); }
.lines li::before { content: ''; position: absolute; left: -4px; top: calc(50% - 4px); width: 8px; height: 8px; background: var(--metal); transform: rotate(45deg) scale(0); transition: transform 0.25s var(--ease); }
.lines li.now::before { transform: rotate(45deg); }
.start { color: var(--gold); font-weight: 600; text-align: left; min-height: 40px; }
.start:hover:not(:disabled) { text-decoration: underline; text-underline-offset: 0.2em; }
.body { display: grid; gap: 0.35rem; }
.body p { font-size: 1.15rem; font-weight: 500; line-height: 1.35; overflow-wrap: anywhere; }
.ribbon { display: flex; gap: 2px; height: 5px; max-width: 520px; }
.ribbon i { flex: 1 1 0; min-width: 2px; }
.ribbon .hit { background: var(--gold); }
.ribbon .off { background: var(--off); }
.ribbon .missed { box-shadow: inset 0 0 0 1px var(--ink-3); }
.pct { font-weight: 600; text-align: right; }
.pct.low { color: var(--off); }
.do { display: flex; align-items: center; gap: 0.5rem; }
.do .text-btn { margin-left: 0.5rem; }
.btn.on { --edge: var(--gold); --fill: rgba(var(--gold-rgb), 0.35); }
@media (max-width: 1100px) { .transport { grid-template-columns: auto minmax(0, 1fr); } .mix { grid-column: 1 / -1; } }
@media (max-width: 640px) {
  .lines li { grid-template-columns: 3.2rem minmax(0, 1fr) auto; padding-inline: 0; }
  .do { grid-column: 2 / -1; }
}
</style>
