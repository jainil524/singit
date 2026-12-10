<template>
  <section class="deck" aria-label="Your practice">
    <button class="plate today" @click="$emit('page', 'progress')">
      <svg viewBox="0 0 100 100" aria-hidden="true">
        <circle class="track" cx="50" cy="50" r="43" /><circle class="got" cx="50" cy="50" r="43" pathLength="100" :stroke-dasharray="`${pct} 100`" />
      </svg>
      <span class="ring num"><b>{{ minutes }}</b><span class="tiny">of {{ goal }} min</span></span>
      <span class="text">
        <strong>{{ headline }}</strong>
        <span class="week" aria-hidden="true"><i v-for="d in week" :key="d.date" :class="{ on: d.takes, now: d.today }"><em>{{ d.letter }}</em></i></span>
      </span>
    </button>

    <button v-if="song" class="plate resume" @click="$emit('song', song.song_id)">
      <span class="art"><img v-if="song.thumbnail" :src="song.thumbnail" alt="" referrerpolicy="no-referrer" @error="$event.target.remove()" /></span>
      <span class="text"><span class="small quiet">Sing it again</span><strong>{{ song.song_name }}</strong>
        <span class="small quiet">Last time <b class="num">{{ song.overall }}</b></span></span>
    </button>
    <button v-else class="plate resume" @click="$emit('page', 'song')">
      <span class="art empty"><Icon name="plus" :size="26" /></span>
      <span class="text"><strong>Sing along to a song</strong><span class="small quiet">Add one from YouTube or your own files.</span></span>
    </button>

    <div class="plate last">
      <template v-if="last">
        <QuickPlay :take="last" />
        <button class="text open" @click="$emit('take', last.id)"><span class="small quiet">Your last take</span>
          <strong>{{ last.kind === 'song' ? last.song_name : 'Freestyle' }}</strong>
          <span class="small quiet">{{ day }}, score <b class="num">{{ last.overall }}</b></span></button>
      </template>
      <template v-else>
        <span class="coin dim"><Icon name="play" :size="20" /></span>
        <span class="text"><strong>Hear yourself back</strong><span class="small quiet">Every take is kept here, so you can listen and compare.</span></span>
      </template>
    </div>
  </section>
</template>

<script>
import Icon from './Icon.vue';
import QuickPlay from './QuickPlay.vue';
import { progress, dayName } from '../lib/progress';
import { prefs } from '../lib/prefs';

export default {
  name: 'PracticeDeck',
  components: { Icon, QuickPlay },
  data: () => ({ progress, prefs }),
  computed: {
    data() { return this.progress.data || { today_seconds: 0, streak: 0, days: [] }; },
    goal() { return this.prefs.goal_minutes; },
    minutes() { return Math.floor(this.data.today_seconds / 60); },
    pct() { return Math.min(100, (this.data.today_seconds / 60 / this.goal) * 100); },
    headline() {
      if (this.pct >= 100) return this.data.streak > 1 ? `Goal reached, ${this.data.streak} days in a row` : 'Goal reached today';
      if (this.data.streak > 1) return `${this.data.streak} days in a row`;
      return this.data.today_seconds ? 'Good start today' : "Today's practice";
    },
    week() {
      return this.data.days.slice(-7).map((d, i, a) => ({
        ...d, today: i === a.length - 1, letter: new Date(`${d.date}T12:00`).toLocaleDateString(undefined, { weekday: 'narrow' }),
      }));
    },
    song() { return this.progress.lastSong; },
    last() { return this.progress.last; },
    day() { const d = dayName(this.last.at); return d === 'Today' || d === 'Yesterday' ? d : new Date(this.last.at * 1000).toLocaleDateString(); },
  },
};
</script>

<style scoped>
.deck { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: clamp(0.8rem, 1.6vw, 1.4rem); }
.plate { display: grid; grid-template-columns: auto minmax(0, 1fr); align-items: center; gap: 1.1rem; text-align: left; padding: 0.95rem 1.2rem; min-height: 112px; transition: background-color 0.3s; }
button.plate:hover { background-color: rgba(var(--gold-rgb), 0.14); }
.text { display: grid; min-width: 0; text-align: left; line-height: 1.35; }
strong { font-weight: 600; font-size: 1.15rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
b { color: var(--gold); }
.today svg, .ring { grid-area: 1 / 1; width: 82px; height: 82px; }
.today svg { transform: rotate(-90deg); }
circle { fill: none; stroke-width: 5; }
.track { stroke: var(--bg-600); }
.got { stroke: var(--gold); transition: stroke-dasharray 1s var(--ease); filter: drop-shadow(0 0 5px rgba(var(--gold-rgb), 0.7)); }
.ring { display: grid; place-content: center; text-align: center; line-height: 1.05; color: var(--ink-3); }
.ring b { font-size: 1.6rem; color: var(--ink); }
.week { display: flex; gap: 0.75rem; margin-top: 0.7rem; padding-left: 3px; }
.week i { width: 11px; height: 11px; border: 1.3px solid var(--bg-500); transform: rotate(45deg); position: relative; margin-bottom: 1.1rem; }
.week i.on { background: linear-gradient(135deg, var(--light), var(--gold)); border-color: var(--light); box-shadow: 0 0 9px rgba(var(--gold-rgb), 0.6); }
.week i.now { outline: 1px solid var(--gold); outline-offset: 2px; }
.week em { position: absolute; font-style: normal; font-size: 0.72rem; color: var(--ink-3); transform: rotate(-45deg) translate(-50%, 0); left: 100%; top: 100%; line-height: 1; margin: 5px 0 0 5px; width: 1em; text-align: center; }
.art { width: 116px; height: 78px; overflow: hidden; background: var(--bg-600); clip-path: polygon(14px 0, 100% 0, calc(100% - 14px) 100%, 0 100%); display: grid; place-items: center; color: var(--gold); }
.art img { width: 100%; height: 100%; object-fit: cover; transition: transform 0.6s var(--ease); }
.plate:hover .art img { transform: scale(1.07); }
.open:hover strong { color: var(--gold); }
.coin.dim { width: 58px; height: 58px; opacity: 0.45; }
@media (max-width: 1080px) { .deck { grid-template-columns: 1fr 1fr; } .today { grid-column: 1 / -1; } }
@media (max-width: 640px) { .deck { grid-template-columns: 1fr; } }
</style>
