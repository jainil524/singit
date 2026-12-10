<template>
  <div class="app">
    <HallBackground class="behind" :paused="stage" :level="level" :dim="page !== 'freestyle'" />
    <svg v-for="c in ['tl', 'tr', 'bl', 'br']" :key="c" class="corner" :class="c" viewBox="0 0 120 120" fill="none" aria-hidden="true">
      <path d="M2 104V16L16 2h88" stroke-width="1.6" /><path d="M9 74V19L19 9h55" stroke-width=".8" />
      <path d="M2 118v-8M118 2h-8" stroke-width="1.6" /><path d="M24 17l7 7-7 7-7-7z" class="gem" />
      <path d="M40 24a16 16 0 0 1-16 16M49 24a25 25 0 0 1-25 25" stroke-width=".9" />
    </svg>

    <header class="bar">
      <a class="brand" href="/" @click.prevent="go('freestyle')" aria-label="Singit, home">
        <img src="/mark.svg" alt="" width="40" height="40" /><span class="metal">Singit</span>
      </a>
      <nav aria-label="Main">
        <button v-for="p in pages" :key="p.id" :aria-current="page === p.id ? 'page' : null" @click="go(p.id)">{{ p.name }}</button>
      </nav>
      <button v-if="progress.data && progress.data.total_takes" class="today" @click="go('progress')" :aria-label="todayLabel">
        <svg viewBox="0 0 36 36" width="36" height="36" aria-hidden="true"><circle cx="18" cy="18" r="15" /><circle class="got" cx="18" cy="18" r="15" pathLength="100" :stroke-dasharray="`${goalPct} 100`" />
          <path d="M18 11l5 7-5 7-5-7z" :class="{ lit: goalPct >= 100 }" /></svg>
        <span class="small"><b class="num">{{ progress.data.streak }}</b> {{ progress.data.streak === 1 ? 'day' : 'days' }}</span>
      </button>
    </header>

    <p v-if="engineOld" class="engine-down" role="alert">
      Singit was updated, but its engine is still running the old version. Go to the engine's window, press Ctrl+C, and start it again. This page reconnects by itself.
    </p>
    <p v-else-if="engineDown" class="engine-down" role="alert">
      The Singit engine isn't running, so nothing can be analyzed or saved. Start it with start.ps1; this page reconnects by itself.
    </p>

    <main>
      <keep-alive>
        <FreestyleMode v-if="page === 'freestyle'" key="f" @level="level = $event" @page="go" @song="openSong" @take="openTake" />
        <SongMode v-else-if="page === 'song'" key="s" :open="songId" :part="songPart" @stage="setStage" @page="go" />
        <ProgressPage v-else-if="page === 'progress'" key="p" :open="takeId" @song="openSong" @page="go" />
        <SettingsPage v-else key="x" />
      </keep-alive>
    </main>
    <VoiceTest v-if="voice.testing" />
  </div>
</template>

<script>
import HallBackground from './components/HallBackground.vue';
import FreestyleMode from './components/FreestyleMode.vue';
import SongMode from './components/SongMode.vue';
import ProgressPage from './components/ProgressPage.vue';
import SettingsPage from './components/SettingsPage.vue';
import { loadPrefs, readLocal, setStage, writeLocal } from './lib/prefs';
import { voice, loadVoice } from './lib/voice';
import VoiceTest from './components/VoiceTest.vue';
import { progress, refreshProgress } from './lib/progress';

const PAGES = [{ id: 'freestyle', name: 'Freestyle' }, { id: 'song', name: 'Songs' }, { id: 'progress', name: 'Progress' }, { id: 'settings', name: 'Settings' }];

const ENGINE = 4; // the engine version this page needs

export default {
  name: 'App',
  components: { HallBackground, FreestyleMode, SongMode, ProgressPage, SettingsPage, VoiceTest },
  data() {
    const saved = readLocal('singit-page');
    return {
      pages: PAGES, page: PAGES.some((p) => p.id === saved) ? saved : 'freestyle',
      engineDown: false, engineOld: false, stage: false, level: 0, songId: null, songPart: null, takeId: null, progress, voice,
    };
  },
  computed: {
    goalPct() {
      const d = this.progress.data;
      return Math.min(100, Math.round((d.today_seconds / 60 / d.goal_minutes) * 100));
    },
    todayLabel() { return `${this.progress.data.streak} days in a row, today's goal ${this.goalPct}% done. Open progress`; },
  },
  watch: {
    page(v) {
      writeLocal('singit-page', v);
      window.scrollTo(0, 0);
    },
  },
  mounted() {
    refreshProgress();
    loadVoice();
    this.checkEngine();
    this.healthTimer = setInterval(this.checkEngine, 8000);
  },
  beforeDestroy() { clearInterval(this.healthTimer); },
  methods: {
    go(page) {
      this.songId = null;
      this.songPart = null;
      this.takeId = null;
      this.page = page;
    },
    openSong(id, part = null) {
      this.songPart = part;
      this.songId = id;
      this.page = 'song';
    },
    openTake(id) {
      this.takeId = id;
      this.page = 'progress';
    },
    setStage(on) {
      this.stage = on;
      setStage(on);
    },
    async checkEngine() {
      const was = this.engineDown || this.engineOld;
      try {
        const r = await fetch('/api/health');
        this.engineDown = !r.ok;
        this.engineOld = r.ok && !((await r.json()).version >= ENGINE);
      } catch (e) {
        this.engineDown = true;
      }
      if (was && !this.engineDown && !this.engineOld) {
        loadPrefs();
        loadVoice(true);
        refreshProgress();
      }
    },
  },
};
</script>

<style scoped>
.app { position: relative; min-height: 100vh; min-height: 100dvh; display: flex; flex-direction: column; isolation: isolate; }
.behind { position: fixed; z-index: -1; }
.corner { position: fixed; z-index: 3; width: 104px; height: 104px; pointer-events: none; stroke: var(--gold); opacity: 0.8; }
.corner .gem { fill: var(--light); stroke: none; }
.tl { top: 12px; left: 12px; }
.tr { top: 12px; right: 12px; transform: scaleX(-1); }
.bl { bottom: 12px; left: 12px; transform: scaleY(-1); }
.br { bottom: 12px; right: 12px; transform: scale(-1); }
@media (max-width: 1180px), (max-height: 620px) { .corner { display: none; } }

.bar { position: relative; z-index: 4; pointer-events: none; display: flex; align-items: stretch; gap: clamp(1rem, 4vw, 3.5rem); padding: 0 var(--gutter); height: var(--bar); flex-shrink: 0; }
.bar > * { pointer-events: auto; }
.bar::after { content: ''; position: absolute; left: var(--gutter); right: var(--gutter); bottom: 0; height: 1px; background: linear-gradient(90deg, var(--line-strong), var(--line) 60%, transparent); }
.brand { display: flex; align-items: center; gap: 0.65rem; text-decoration: none; font-size: 1.65rem; font-weight: 680; font-stretch: 120%; letter-spacing: -0.01em; }
.brand span { padding-top: 0.15em; }
nav { display: flex; gap: clamp(0rem, 1.2vw, 1rem); }
nav button { position: relative; padding: 0.5rem 0.75rem 0; color: var(--ink-3); font-size: var(--t-md); font-weight: 500; transition: color 0.2s; }
nav button:hover, nav button[aria-current] { color: var(--ink); }
/* the current page hangs from the top edge like a plumb line */
nav button::before { content: ''; position: absolute; top: 0; left: 50%; width: 1px; height: 22px; background: linear-gradient(transparent, var(--gold)); transform: scaleY(0); transform-origin: top; transition: transform 0.35s var(--ease); }
nav button::after { content: ''; position: absolute; top: 18px; left: calc(50% - 4px); width: 8px; height: 8px; background: linear-gradient(135deg, #fff, var(--gold)); transform: rotate(45deg) scale(0); transition: transform 0.25s var(--ease) 0.1s; box-shadow: 0 0 14px var(--gold); }
nav button[aria-current]::before { transform: scaleY(1); }
nav button[aria-current]::after { transform: rotate(45deg) scale(1); }
.today { display: flex; align-items: center; gap: 0.6rem; margin-left: auto; padding-top: 0.2rem; color: var(--ink-2); }
@media (min-width: 1181px) and (min-height: 621px) { .today { margin-right: 2.6rem; } }
.today:hover { color: var(--ink); }
.today b { color: var(--gold); font-size: 1.15em; }
.today svg { transform: rotate(-90deg); }
.today circle { fill: none; stroke: var(--bg-500); stroke-width: 2.5; }
.today .got { stroke: var(--gold); transition: stroke-dasharray 0.8s var(--ease); }
.today path { fill: none; stroke: var(--gold); stroke-width: 1.2; transform: rotate(90deg); transform-origin: 18px 18px; }
.today .lit { fill: var(--light); }
.engine-down { margin: 0.8rem var(--gutter) 0; padding: 0.8rem 1rem; border: 1px solid var(--off); background: rgba(var(--off-rgb), 0.1); color: var(--off); max-width: none; }
main { flex: 1; display: flex; flex-direction: column; min-width: 0; }
@media (max-width: 700px) {
  .bar { height: auto; flex-wrap: wrap; padding-top: 0.6rem; gap: 0 1rem; }
  nav { order: 3; width: 100%; justify-content: space-between; height: 52px; }
  nav button { padding-inline: 0.3rem; }
  nav button::before { display: none; }
  nav button::after { top: 4px; }
}
</style>
