<template>
  <div class="report">
    <ResultTabs v-model="tab" :tabs="tabs"><div class="side"><slot name="side" /></div></ResultTabs>

    <div v-show="tab === 'overview'" class="pane">
      <ResultHero ref="hero" :score="report.scores.overall" :measures="measures" :print="print" :detail="detail" :headline="headline"
        caption="The song, clockwise from the top. Gold notes you hit, colored ones were off pitch, thin ones you didn't sing. The bright line is your voice.">
        <template #actions>
          <button v-if="ownKey && canSing" class="btn btn-main" @click="$emit('key', ownKey.key_shift)">{{ ownKey.key_shift ? `Move the song ${keyName(ownKey.key_shift).toLowerCase()}` : 'Go back to the original key' }}</button>
          <button v-if="worstPart && canSing && !ownKey" class="btn btn-main" @click="$emit('practice', worstPart)">Practice your weakest part</button>
          <button v-if="canSing" class="btn" :class="{ 'btn-main': !worstPart && !ownKey }" @click="$emit('again')">Sing it again</button>
          <button class="btn" @click="$emit('back')">{{ backText }}</button>
        </template>
      </ResultHero>
      <ListenBack :take="report.take" :music-key="musicKey" :notes="chartNotes" :curve="curve" :from="from" :to="to" :lyrics="lyrics" :with-song="canSing"
        :can-practice="canSing" :legend="legend" @time="$refs.hero && $refs.hero.setPlayhead($event)" @practice="$emit('practice', $event)" />
    </div>

    <div v-if="tab === 'advice'" class="pane">
      <TipsList :tips="report.tips" />
      <section v-if="report.practice_sections.length" class="report-section">
        <h2 class="heading">Parts to practice</h2>
        <ul class="parts plate">
          <li v-for="sec in report.practice_sections" :key="sec.start">
            <span class="num time">{{ formatTime(sec.start) }}</span>
            <span class="words"><strong>{{ sectionLyric(sec) || `${formatTime(sec.start)} to ${formatTime(sec.end)}` }}</strong>
              <span class="small quiet">{{ sec.hit_pct }}% of the notes hit</span></span>
            <button v-if="canSing" class="btn btn-sm" @click="$emit('practice', sec)">Practice</button>
          </li>
        </ul>
      </section>
    </div>

    <div v-if="tab === 'notes'" class="pane">
      <section class="report-section" ref="chart">
        <h2 class="heading">Note by note</h2>
        <div class="plate"><TimelineChart :notes="chartNotes" :curve="curve" :window-size="12" :initial-start="chartStart" :legend="legend" /></div>
        <div v-if="worst.length" class="table plate">
          <table>
            <caption class="quiet small">The notes that cost you most. Choose one to see it above.</caption>
            <thead><tr><th>Time</th><th v-if="hasLyrics">Lyrics</th><th>Singer</th><th>You</th><th>What happened</th></tr></thead>
            <tbody>
              <tr v-for="n in worst" :key="n.i" @click="show(n)">
                <td><button class="num" @click.stop="show(n)">{{ formatTime(n.start) }}</button></td>
                <td v-if="hasLyrics" class="lyric">{{ lyricFor(n.start) }}</td>
                <td>{{ n.note }}</td>
                <td>{{ n.verdict === 'missed' ? '–' : n.sung_note }}</td>
                <td :class="{ off: n.verdict !== 'missed' }">{{ describe(n) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </div>
  </div>
</template>

<script>
import ResultHero from './ResultHero.vue';
import ResultTabs from './ResultTabs.vue';
import ListenBack from './ListenBack.vue';
import TipsList from './TipsList.vue';
import TimelineChart from './TimelineChart.vue';
import { formatTime } from '../lib/music';
import { lyricAt } from '../lib/lyrics';
import { keyName } from '../lib/voice';

export default {
  name: 'SongReport',
  components: { ResultHero, ResultTabs, ListenBack, TipsList, TimelineChart },
  props: {
    report: { type: Object, required: true },      // includes the saved take
    lyrics: { type: Object, default: null },
    canSing: { type: Boolean, default: true },      // the song is still in the library
    backText: { type: String, default: 'All songs' },
  },
  data() {
    return { tab: 'overview', tabs: [{ id: 'overview', name: 'Overview' }, { id: 'advice', name: 'Advice' }, { id: 'notes', name: 'Every note' }], chartStart: Math.max(0, this.report.notes[0].start - 1) };
  },
  computed: {
    hasLyrics() { return !!(this.lyrics && this.lyrics.found); },
    ownKey() { return this.report.own_key || null; },
    /** Play the music back in the key you sang in. */
    musicKey() {
      const free = this.report.free_key;
      return free != null ? (((Math.round(free) % 12) + 18) % 12) - 6 : this.report.key_shift || 0;
    },
    headline() {
      if (this.ownKey) return 'Right tune, other key';
      const t = this.report.take;
      return t.is_best && t.previous_best != null ? 'New best take' : '';
    },
    measures() {
      const s = this.report.scores;
      return [
        { label: 'Pitch', value: s.pitch }, { label: 'Notes hit', value: s.notes_hit }, { label: 'Timing', value: s.timing },
        { label: 'Steadiness', value: s.stability }, { label: 'Completion', value: s.completion },
      ];
    },
    detail() {
      const c = this.report.counts, parts = [];
      if (c.flat) parts.push(`${c.flat} too low`);
      if (c.sharp) parts.push(`${c.sharp} too high`);
      if (c.missed) parts.push(`${c.missed} not sung`);
      if (this.ownKey) return `You followed the tune, ${keyName(this.ownKey.steps).toLowerCase()} than the music. In your own key this take is worth ${this.ownKey.overall}.`;
      return `You hit ${c.hit} of ${c.total} notes${parts.length ? `, with ${parts.join(', ')}` : ''}.`;
    },
    worstPart() { return [...this.report.practice_sections].sort((a, b) => a.hit_pct - b.hit_pct)[0] || null; },
    chartNotes() { return this.report.notes.map((n) => ({ start: n.start, end: n.end, midi: n.target_midi, verdict: n.verdict })); },
    /** Your voice, moved into the singer's octave. */
    curve() {
      const k = this.report.octave_shift || 0, c = this.report.user_curve;
      return { fps: c.fps, midi: c.midi.map((m) => (m == null ? null : m - k)) };
    },
    from() { return Math.max(0, this.report.sung_from, this.report.notes[0].start - 1.5); },
    to() { return Math.max(this.from + 1, this.report.sung_until, this.report.notes[this.report.notes.length - 1].end); },
    print() {
      const ns = this.report.notes;
      return { notes: this.chartNotes, curve: this.curve, from: ns[0].start, to: ns[ns.length - 1].end };
    },
    legend() {
      return [{ label: 'Hit', kind: 'hit' }, { label: 'Off pitch', kind: 'off' }, { label: 'Not sung', kind: 'missed' }, { label: 'Your voice', kind: 'you' }];
    },
    worst() {
      const cost = (n) => (n.verdict === 'missed' ? 150 * n.duration + 50 : Math.abs(n.cents) * Math.min(1, n.duration + 0.3));
      return this.report.notes.filter((n) => n.verdict !== 'hit' && n.duration >= 0.15)
        .sort((a, b) => cost(b) - cost(a)).slice(0, 12).sort((a, b) => a.start - b.start);
    },
  },
  methods: {
    formatTime,
    keyName,
    lyricFor(t) { return lyricAt(this.lyrics, t + 0.05); },
    sectionLyric(sec) {
      if (!this.hasLyrics) return '';
      const off = this.lyrics.offset || 0;
      const ln = this.lyrics.lines.find((l) => l.start + off >= sec.start - 0.5 && l.start + off < sec.end);
      return ln ? ln.text : '';
    },
    show(n) {
      this.chartStart = Math.max(0, n.start - 3);
      this.$refs.chart.scrollIntoView({ behavior: 'smooth', block: 'start' });
    },
    describe(n) {
      if (n.verdict === 'missed') return 'Not sung';
      const st = Math.abs(n.cents) / 100;
      const word = n.verdict === 'flat' ? 'too low' : 'too high';
      return st < 1 ? `${Math.round(st * 100)} cents ${word}` : `${st.toFixed(1)} semitones ${word}`;
    },
  },
};
</script>

<style scoped>
.pane { display: grid; gap: 3rem; padding-top: 1.6rem; }
.parts li { display: grid; grid-template-columns: 3.5rem minmax(0, 1fr) auto; gap: 1rem; align-items: center; padding: 0.8rem 0; border-top: 1px solid var(--line); }
.parts li:first-child { border-top: 0; }
.time { color: var(--gold); font-size: var(--t-lg); font-weight: 600; }
.words { display: grid; min-width: 0; }
.words strong { font-weight: 550; overflow-wrap: anywhere; }
.table { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; }
caption { text-align: left; padding-bottom: 0.6rem; }
th { text-align: left; font-weight: 450; font-size: var(--t-sm); color: var(--ink-3); padding: 0.4rem 1rem 0.4rem 0; white-space: nowrap; }
td { padding: 0.5rem 1rem 0.45rem 0; border-top: 1px solid var(--line); white-space: nowrap; }
td.lyric { color: var(--ink-2); white-space: normal; min-width: 12rem; }
td.off { color: var(--off); }
tbody tr { cursor: pointer; }
tbody tr:hover td { background: rgba(var(--gold-rgb), 0.09); }
td button { color: var(--gold); font-weight: 600; min-height: 32px; }
</style>
