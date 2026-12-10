<template>
  <div class="report">
    <ResultTabs v-model="tab" :tabs="tabs"><div class="side"><slot name="side" /></div></ResultTabs>

    <div v-show="tab === 'overview'" class="pane">
      <ResultHero ref="hero" :score="report.scores.overall" :measures="measures" :print="print" :detail="detail"
        caption="Your voice, start to finish, clockwise from the top. Gold arcs are notes in tune, colored ones drifted.">
        <template #actions><slot name="actions" /></template>
      </ResultHero>
      <ListenBack :take="report.take" :notes="chartNotes" :curve="report.pitch_curve" :from="0" :to="Math.max(1, report.duration_s)" :legend="legend"
        @time="$refs.hero && $refs.hero.setPlayhead($event)" />
    </div>

    <div v-if="tab === 'advice'" class="pane"><TipsList :tips="report.tips" /></div>

    <div v-if="tab === 'voice'" class="pane">
      <section class="report-section">
        <h2 class="heading">Your voice in this take</h2>
        <div class="plate voice">
          <RangeKeys :you="[report.range.low_midi, report.range.high_midi]">
            You sang from {{ report.range.low }} to {{ report.range.high }}, {{ report.range.semitones }} semitones.
            That sits closest to a {{ report.voice_type.toLowerCase() }} voice, going by this take alone.
          </RangeKeys>
          <dl class="facts">
            <div><dt>Key</dt><dd>{{ report.key.name || 'Not clear' }}</dd><dd class="note">{{ keyNote }}</dd></div>
            <div><dt>Tendency</dt><dd>{{ tendency }}</dd><dd class="note">{{ report.intonation.avg_cents_off }} cents off center on average</dd></div>
            <div><dt>Vibrato</dt><dd>{{ report.vibrato.rate_hz ? `${report.vibrato.rate_hz} per second` : 'None heard' }}</dd>
              <dd class="note">{{ report.vibrato.rate_hz ? `on ${report.vibrato.present_pct}% of long notes` : 'you sang with a straight tone' }}</dd></div>
            <div><dt>Longest breath</dt><dd>{{ report.phrases.longest_s }} s</dd><dd class="note">{{ report.phrases.average_s }} s on average</dd></div>
          </dl>
        </div>
      </section>
    </div>
  </div>
</template>

<script>
import ResultHero from './ResultHero.vue';
import ResultTabs from './ResultTabs.vue';
import ListenBack from './ListenBack.vue';
import RangeKeys from './RangeKeys.vue';
import TipsList from './TipsList.vue';
import { formatTime } from '../lib/music';

export default {
  name: 'FreestyleReport',
  components: { ResultHero, ResultTabs, ListenBack, RangeKeys, TipsList },
  props: { report: { type: Object, required: true } }, // includes the saved take
  data: () => ({ tab: 'overview', tabs: [{ id: 'overview', name: 'Overview' }, { id: 'advice', name: 'Advice' }, { id: 'voice', name: 'Your voice' }] }),
  computed: {
    measures() {
      const s = this.report.scores;
      return [{ label: 'Pitch accuracy', value: s.accuracy }, { label: 'Steadiness', value: s.stability }, { label: 'Notes in tune', value: s.in_tune_pct }];
    },
    detail() {
      const n = this.report.notes.length;
      return `${n} ${n === 1 ? 'note' : 'notes'} in ${formatTime(this.report.duration_s)}.`;
    },
    tendency() {
      const t = this.report.intonation.tendency_cents;
      return t <= -12 ? 'A little flat' : t >= 12 ? 'A little sharp' : 'Centered';
    },
    keyNote() {
      const c = this.report.key.confidence;
      return c >= 0.75 ? 'a clear match' : c >= 0.5 ? 'the likely one' : 'a rough guess';
    },
    chartNotes() {
      return this.report.notes.map((n) => ({ start: n.start, end: n.end, midi: n.midi, verdict: n.verdict === 'in tune' ? 'hit' : n.verdict }));
    },
    print() {
      const ns = this.report.notes;
      return { notes: this.chartNotes, curve: this.report.pitch_curve, from: Math.max(0, ns[0].start - 0.2), to: ns[ns.length - 1].end + 0.2 };
    },
    legend() { return [{ label: 'In tune', kind: 'hit' }, { label: 'Drifted', kind: 'off' }, { label: 'Your voice', kind: 'you' }]; },
  },
};
</script>

<style scoped>
.pane { display: grid; gap: 3rem; padding-top: 1.6rem; }
.voice { display: grid; gap: 2rem; }
.facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 1.5rem; }
dt { color: var(--ink-3); font-size: var(--t-sm); }
dd { font-size: var(--t-lg); font-weight: 600; line-height: 1.3; }
dd.note { font-size: var(--t-sm); font-weight: 400; color: var(--ink-2); }
</style>
