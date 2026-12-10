<template>
  <div class="page">
    <TakeView v-if="viewing" :key="viewing" :id="viewing" @back="close" @song="(id, part) => $emit('song', id, part)" />
    <div v-else class="all">
      <h1 class="page-title metal">Your progress</h1>
      <p v-if="error" class="error-text" role="alert">{{ error }}</p>

      <div v-if="d && !d.total_takes" class="plate empty">
        <h2>Nothing here yet</h2>
        <p class="quiet">Sing once, and this page starts keeping your takes, your scores and the days you practiced.</p>
        <button class="btn btn-main" @click="$emit('page', 'freestyle')"><Icon name="mic" /> Sing something</button>
      </div>

      <template v-else-if="d">
        <dl class="facts">
          <div class="plate"><dt>In a row</dt><dd class="metal">{{ d.streak }} {{ d.streak === 1 ? 'day' : 'days' }}</dd><dd class="note">{{ d.longest_streak > d.streak ? `Your longest is ${d.longest_streak}` : 'Your longest so far' }}</dd></div>
          <div class="plate"><dt>This week</dt><dd class="metal">{{ duration(d.week_seconds) }}</dd><dd class="note">Goal {{ d.goal_minutes }} min a day</dd></div>
          <div class="plate"><dt>All time</dt><dd class="metal">{{ duration(d.total_seconds) }}</dd><dd class="note">in {{ d.total_takes }} {{ d.total_takes === 1 ? 'take' : 'takes' }}</dd></div>
          <div class="plate"><dt>Average score</dt><dd class="metal">{{ d.recent_average }}</dd><dd class="note">{{ averageNote }}</dd></div>
        </dl>

        <div class="charts">
          <section>
            <h2 class="heading">Days you sang</h2>
            <div class="plate calendar" @mouseleave="tip = null">
              <svg :viewBox="`0 0 ${weeks.length * 25 + 40} 212`" role="img" :aria-label="`Practice over the last 12 weeks. ${activeDays} days with singing.`">
                <text v-for="m in months" :key="m.x" :x="m.x" y="12">{{ m.name }}</text>
                <text v-for="r in [0, 2, 4, 6]" :key="'r' + r" x="0" :y="r * 25 + 41">{{ rowNames[r] }}</text>
                <g v-for="(w, x) in weeks" :key="x">
                  <g v-for="c in w" :key="c.date" @mouseenter="tip = c" @click="tip = c">
                    <rect :x="x * 25 + 38" :y="c.row * 25 + 22" width="25" height="25" fill="transparent" />
                    <path :d="`M${x * 25 + 50.5} ${c.row * 25 + 26}l8.5 8.5-8.5 8.5-8.5-8.5z`" :class="['s' + c.step, { on: tip === c }]" />
                  </g>
                </g>
              </svg>
              <p class="small quiet key"><span>{{ tip ? tipText : 'Point at a day to see it.' }}</span>
                <span class="steps">Less<i v-for="n in 4" :key="n" :class="'s' + (n - 1)"></i>Goal reached</span></p>
            </div>
          </section>

          <section>
            <h2 class="heading">Scores</h2>
            <div class="plate scores" @mousemove="point" @mouseleave="hover = null">
              <svg viewBox="0 0 560 212" ref="scores" role="img" :aria-label="`Your last ${dots.length} scores, from ${dots.length ? dots[0].t.overall : 0} to ${dots.length ? dots[dots.length - 1].t.overall : 0}. They are listed below.`">
                <g v-for="g in [0, 50, 100]" :key="g"><path :d="`M34 ${y(g)}H552`" class="grid" /><text x="0" :y="y(g) + 4">{{ g }}</text></g>
                <path v-if="hover" :d="`M${hover.x} ${y(100)}V${y(0)}`" class="cross" />
                <path :d="linePath" class="line" />
                <circle v-for="p in dots" :key="p.t.id" :cx="p.x" :cy="y(p.t.overall)" :r="hover === p ? 7 : 4.5" @click="viewing = p.t.id" />
              </svg>
              <p class="small quiet key"><span>{{ hover ? hoverText : `Your last ${dots.length} takes, oldest first.` }}</span></p>
            </div>
          </section>
        </div>

        <section class="takes">
          <h2 class="heading">Takes</h2>
          <div v-for="g in groups" :key="g.day">
            <h3 class="quiet">{{ g.day }}</h3>
            <ul class="plate">
              <li v-for="t in g.takes" :key="t.id">
                <QuickPlay :take="t" :size="46" />
                <button class="open" @click="viewing = t.id">
                  <strong>{{ t.kind === 'song' ? t.song_name : 'Freestyle' }}</strong>
                  <span class="small quiet">{{ clock(t.at) }}, {{ duration(t.seconds) }}{{ t.kind === 'song' && t.coverage < 0.5 ? ', part of the song' : '' }}</span>
                </button>
                <span class="grade num"><b>{{ grade(t.overall) }}</b>{{ t.overall }}</span>
                <template v-if="asking === t.id">
                  <button class="btn btn-sm btn-danger" @click="remove(t)">Delete</button><button class="btn btn-sm" @click="asking = null">Keep</button>
                </template>
                <template v-else>
                  <button class="icon-btn" :class="{ on: t.starred }" @click="star(t)" :aria-pressed="String(t.starred)" :aria-label="t.starred ? 'Remove star' : 'Star this take'"><Icon :name="t.starred ? 'starred' : 'star'" /></button>
                  <button class="icon-btn" @click="asking = t.id" aria-label="Delete this take"><Icon name="trash" /></button>
                </template>
              </li>
            </ul>
          </div>
          <button v-if="more" class="btn" @click="loadMore">Show older takes</button>
        </section>
      </template>
    </div>
  </div>
</template>

<script>
import Icon from './Icon.vue';
import QuickPlay from './QuickPlay.vue';
import TakeView from './TakeView.vue';
import { api } from '../lib/api';
import { gradeOf } from '../lib/music';
import { clock, dayName, duration, progress, refreshProgress } from '../lib/progress';

const PAGE = 40;

export default {
  name: 'ProgressPage',
  components: { Icon, QuickPlay, TakeView },
  props: { open: { type: Number, default: null } }, // a take to show right away
  data: () => ({ progress, takes: [], more: false, viewing: null, asking: null, tip: null, hover: null, error: null }),
  computed: {
    d() { return this.progress.data; },
    averageNote() {
      if (this.d.earlier_average == null) return this.d.total_takes < 10 ? 'over all your takes' : 'over your last 10 takes';
      const diff = this.d.recent_average - this.d.earlier_average;
      return diff === 0 ? 'the same as the 10 takes before' : `${Math.abs(diff)} ${diff > 0 ? 'higher' : 'lower'} than the 10 takes before`;
    },
    /** Columns are weeks, rows are weekdays starting on Monday. */
    weeks() {
      const out = [];
      for (const day of this.d.days) {
        const date = new Date(`${day.date}T12:00`);
        const row = (date.getDay() + 6) % 7;
        if (!out.length || row === 0) out.push([]);
        const share = day.seconds / 60 / this.d.goal_minutes;
        out[out.length - 1].push({ ...day, row, when: date, step: !day.takes ? 0 : share < 0.5 ? 1 : share < 1 ? 2 : 3 });
      }
      return out;
    },
    months() {
      const out = [];
      this.weeks.forEach((w, i) => {
        const first = w.find((c) => c.when.getDate() <= 7 && c.row === 0) || (i === 0 && w[0]);
        const name = first && first.when.toLocaleDateString(undefined, { month: 'short' });
        if (first && (!out.length || i * 25 + 38 - out[out.length - 1].x > 40)) out.push({ x: i * 25 + 38, name });
      });
      return out;
    },
    rowNames() { return [...Array(7)].map((_, i) => new Date(2024, 0, 1 + i).toLocaleDateString(undefined, { weekday: 'short' })); },
    activeDays() { return this.d.days.filter((x) => x.takes).length; },
    tipText() {
      const t = this.tip, when = t.when.toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' });
      return t.takes ? `${when}: ${duration(t.seconds)} in ${t.takes} ${t.takes === 1 ? 'take' : 'takes'}, best ${t.best}` : `${when}: no singing`;
    },
    dots() {
      const last = this.takes.slice(0, 30).reverse();
      const step = last.length > 1 ? 510 / (last.length - 1) : 0;
      return last.map((t, i) => ({ t, x: last.length > 1 ? 40 + i * step : 295 }));
    },
    linePath() { return this.dots.map((p, i) => `${i ? 'L' : 'M'}${p.x} ${this.y(p.t.overall)}`).join(''); },
    hoverText() { const t = this.hover.t; return `${t.overall}, ${t.kind === 'song' ? t.song_name : 'Freestyle'}, ${dayName(t.at).toLowerCase()}`; },
    groups() {
      const out = [];
      for (const t of this.takes) {
        const day = dayName(t.at);
        if (!out.length || out[out.length - 1].day !== day) out.push({ day, takes: [] });
        out[out.length - 1].takes.push(t);
      }
      return out;
    },
  },
  watch: {
    open(v) { if (v) this.viewing = v; },
    viewing() { window.scrollTo(0, 0); },
  },
  activated() {
    this.viewing = this.open;
    this.load();
  },
  methods: {
    clock, duration,
    y: (v) => 186 - v * 1.66,
    grade: (s) => gradeOf(s).letter,
    async load() {
      try {
        const [list] = await Promise.all([api.takes(), refreshProgress()]);
        this.takes = list;
        this.more = list.length === PAGE;
        this.error = null;
      } catch (e) { this.error = e.message; }
    },
    async loadMore() {
      try {
        const list = await api.takes(this.takes[this.takes.length - 1].at);
        this.takes = this.takes.concat(list);
        this.more = list.length === PAGE;
      } catch (e) { this.error = e.message; }
    },
    close() {
      this.viewing = null;
      if (!this.takes.length) this.load();
    },
    point(e) {
      const r = this.$refs.scores.getBoundingClientRect();
      const x = ((e.clientX - r.left) / r.width) * 560;
      this.hover = this.dots.reduce((a, b) => (!a || Math.abs(b.x - x) < Math.abs(a.x - x) ? b : a), null);
    },
    async star(t) {
      try { t.starred = (await api.starTake(t.id, !t.starred)).starred; } catch (e) { this.error = e.message; }
    },
    async remove(t) {
      this.asking = null;
      try {
        await api.deleteTake(t.id);
        this.takes = this.takes.filter((x) => x !== t);
        refreshProgress();
      } catch (e) { this.error = e.message; }
    },
  },
};
</script>

<style scoped>
.all { display: grid; gap: 2.4rem; padding-top: 1.6rem; }
.page-title { justify-self: start; }
.empty { display: grid; gap: 0.9rem; justify-items: start; max-width: 640px; }
.facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 1.1rem; }
dt { color: var(--ink-2); }
dd { font-size: 2.3rem; font-weight: 650; line-height: 1.2; width: fit-content; }
dd.note { font-size: var(--t-sm); font-weight: 400; color: var(--ink-3); }
.charts { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: 2rem; }
.charts section, .takes { display: grid; gap: 1rem; align-content: start; }
svg { width: 100%; height: auto; display: block; overflow: visible; }
svg text { fill: var(--ink-3); font-size: 12px; font-family: var(--font); }
.calendar path { stroke-width: 1; stroke: var(--bg-500); fill: none; }
.calendar path.s1, .steps .s1 { fill: rgba(var(--gold-rgb), 0.34); background: rgba(var(--gold-rgb), 0.34); }
.calendar path.s2, .steps .s2 { fill: rgba(var(--gold-rgb), 0.68); background: rgba(var(--gold-rgb), 0.68); }
.calendar path.s3, .steps .s3 { fill: var(--light); background: var(--light); stroke: var(--light); }
.calendar path.on { stroke: var(--ink); stroke-width: 2; }
.key { display: flex; justify-content: space-between; flex-wrap: wrap; gap: 0.3rem 1rem; max-width: none; margin-top: 0.9rem; min-height: 1.5em; }
.steps { display: flex; align-items: center; gap: 0.6rem; }
.steps i { width: 9px; height: 9px; transform: rotate(45deg); border: 1px solid var(--bg-500); }
.grid { stroke: var(--line); fill: none; }
.cross { stroke: var(--line-strong); }
.line { stroke: var(--gold); stroke-width: 2; fill: none; stroke-linejoin: round; }
.scores circle { fill: var(--light); stroke: var(--bg-900); stroke-width: 2; cursor: pointer; transition: r 0.15s; }
[data-daylight='yes'] .scores circle { fill: var(--gold); }
h3 { margin: 0.8rem 0 0.2rem; font-size: var(--t-md); font-weight: 500; }
.takes ul { padding-block: 0.3rem; }
.takes li:last-child { border-bottom: 0; }
.takes li { display: flex; align-items: center; gap: 1rem; padding: 0.6rem 0.4rem; border-bottom: 1px solid var(--line); min-height: 70px; }
.takes li > .coin { flex-shrink: 0; }
.open { flex: 1; min-width: 0; display: grid; text-align: left; line-height: 1.35; min-height: 44px; align-content: center; }
.open strong { font-weight: 550; font-size: 1.15rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.open:hover strong { color: var(--gold); }
.grade { display: flex; align-items: baseline; gap: 0.6rem; min-width: 4.6rem; justify-content: flex-end; font-size: var(--t-lg); font-weight: 600; }
.grade b { color: var(--gold); font-stretch: 110%; }
.takes > .btn { justify-self: start; }
@media (max-width: 980px) { .charts { grid-template-columns: 1fr; } }
@media (max-width: 560px) { .takes li { gap: 0.5rem; } .grade { min-width: 3rem; } .grade b { display: none; } }
</style>
