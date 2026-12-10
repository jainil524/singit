<template>
  <div class="page settings">
    <h1 class="page-title metal">Settings</h1>
    <p v-if="error" class="error-text" role="alert">{{ error }}</p>

    <section>
      <h2 class="heading">Look</h2>
      <div class="themes" role="radiogroup" aria-label="Theme">
        <button v-for="t in themes" :key="t.id" role="radio" :aria-checked="String(prefs.theme === t.id)" :style="swatch(t)" @click="set('theme', t.id)">
          <svg viewBox="0 0 200 110" aria-hidden="true" preserveAspectRatio="xMidYMid slice">
            <defs><linearGradient :id="'m-' + t.id" x1="0" y1="0" x2="1" y2="1"><stop :stop-color="t.deep" /><stop offset=".3" :stop-color="t.gold" /><stop offset=".5" :stop-color="t.light" /><stop offset=".7" :stop-color="t.gold" /><stop offset="1" :stop-color="t.deep" /></linearGradient></defs>
            <g fill="none" :stroke="`url(#m-${t.id})`"><circle cx="148" cy="55" r="40" stroke-width="2.4" /><circle cx="148" cy="55" r="34" stroke-width="1" stroke-dasharray="1 4" /><circle cx="148" cy="55" r="22" />
              <path d="M0 84C40 60 70 104 110 80S170 74 200 92M0 90C40 70 74 100 112 84S176 82 200 84" stroke-width="1" /></g>
            <path d="M148 48l5 7-5 7-5-7z" :fill="t.light" /><path d="M14 26h60" :stroke="t.gold" stroke-width="5" opacity=".8" /><path d="M18 26c10-5 16 5 26 0s16-3 26 1" :stroke="t.voice" stroke-width="1.6" fill="none" />
            <path d="M14 40h26" :stroke="t.off" stroke-width="5" />
          </svg>
          <span><strong>{{ t.name }}</strong><span class="small">{{ t.words }}</span></span>
        </button>
      </div>
      <div class="plate rows">
        <SettingRow name="Effects" about="The moving background, sparks and glints. Choose less if your computer struggles or you prefer it still.">
          <div class="choice" role="radiogroup" aria-label="Effects"><button v-for="o in effects" :key="o[0]" role="radio" :aria-checked="String(prefs.effects === o[0])" @click="set('effects', o[0])">{{ o[1] }}</button></div>
        </SettingRow>
        <SettingRow name="Key style" about="How notes, keys and your voice look while you sing. Change it on the stage too, with the Keys button.">
          <span class="quiet small">{{ styleName }}</span>
        </SettingRow>
        <KeyStylePicker class="picker" :value="prefs.key_style" @input="set('key_style', $event)" />
        <SettingRow name="Lyrics size" about="On the singing screen.">
          <div class="choice" role="radiogroup" aria-label="Lyrics size"><button v-for="o in sizes" :key="o[0]" role="radio" :aria-checked="String(prefs.lyrics_size === o[0])" @click="set('lyrics_size', o[0])">{{ o[1] }}</button></div>
        </SettingRow>
      </div>
    </section>

    <section>
      <h2 class="heading">Your voice</h2>
      <div class="plate rows">
        <SettingRow name="Your range" :about="voiceAbout">
          <button class="btn" :class="{ 'btn-main': !voice.profile || voice.profile.source !== 'test' }" @click="openVoiceTest"><Icon name="mic" :size="18" /> {{ voice.profile && voice.profile.source === 'test' ? 'Test again' : 'Find my range' }}</button>
          <button v-if="voice.profile && voice.profile.source === 'test'" class="btn" @click="forgetVoice">Forget it</button>
        </SettingRow>
        <RangeKeys v-if="voice.profile" class="range" :you="[voice.profile.low, voice.profile.high]" :song="[voice.profile.comfy_low, voice.profile.comfy_high]" />
      </div>
    </section>

    <section>
      <h2 class="heading">Singing</h2>
      <div class="plate rows">
        <SettingRow name="Microphone" :about="testing ? heard : 'Test it here. The bar should reach the gold part when you sing.'">
          <div class="mic">
            <select v-model="mic" @change="pickMic" aria-label="Microphone"><option value="">Whatever Windows uses</option><option v-for="m in mics" :key="m.deviceId" :value="m.deviceId">{{ m.label || 'Microphone' }}</option></select>
            <button class="btn" @click="testing ? stopTest() : startTest()">{{ testing ? 'Stop test' : 'Test' }}</button>
            <div class="meter" :class="{ live: testing }" role="meter" aria-label="Loudness" aria-valuemin="0" aria-valuemax="100" :aria-valuenow="Math.round(level * 100)"><i :style="{ transform: `scaleX(${level})` }"></i></div>
          </div>
        </SettingRow>
        <SettingRow name="How strict" about="How close to the singer's note counts as a hit. Applies to new takes.">
          <div class="choice" role="radiogroup" aria-label="How strict"><button v-for="o in strictness" :key="o[0]" role="radio" :aria-checked="String(prefs.strictness === o[0])" @click="set('strictness', o[0])">{{ o[1] }}</button></div>
        </SettingRow>
        <SettingRow name="Start songs with" about="You can still change it for each song.">
          <div class="choice" role="radiogroup" aria-label="Start songs with"><button v-for="o in backings" :key="o[0]" role="radio" :aria-checked="String(prefs.backing === o[0])" @click="set('backing', o[0])">{{ o[1] }}</button></div>
        </SettingRow>
        <SettingRow name="Daily goal" :about="`${goal} ${goal === 1 ? 'minute' : 'minutes'} of singing a day.`">
          <input type="range" min="0" :max="goals.length - 1" step="1" :value="goalIndex" :style="{ '--v': (goalIndex / (goals.length - 1)) * 100 + '%' }"
            @input="goal = goals[$event.target.value]" @change="saveGoal" aria-label="Daily goal in minutes" :aria-valuetext="`${goal} minutes`" />
        </SettingRow>
      </div>
    </section>

    <section>
      <h2 class="heading">Your data</h2>
      <div class="plate rows">
        <SettingRow name="Keep my recordings" about="So you can listen back. They stay on this computer and are never sent anywhere.">
          <div class="choice" role="radiogroup" aria-label="Keep my recordings"><button v-for="o in [[true, 'On'], [false, 'Off']]" :key="o[1]" role="radio" :aria-checked="String(prefs.keep_recordings === o[0])" @click="set('keep_recordings', o[0])">{{ o[1] }}</button></div>
        </SettingRow>
        <SettingRow v-if="storage" name="Space used" :about="`Everything is in ${storage.folder}`">
          <p class="quiet">{{ storage.songs }} songs, {{ size(storage.songs_bytes) }}<br />{{ storage.recordings }} recordings, {{ size(storage.recordings_bytes) }}</p>
        </SettingRow>
        <SettingRow name="Take your history with you" about="All your scores as a table for Excel or Google Sheets.">
          <a class="btn" href="/api/history.csv" download><Icon name="download" :size="18" /> Download history</a>
        </SettingRow>
        <SettingRow v-for="w in wipes" :key="w.id" :name="w.name" :about="done === w.id ? w.done : w.about">
          <template v-if="asking === w.id"><button class="btn btn-danger" @click="wipe(w)">{{ w.yes }}</button><button class="btn" @click="asking = null">Keep them</button></template>
          <button v-else class="btn btn-danger" :disabled="!w.count" @click="asking = w.id">{{ w.name }}</button>
        </SettingRow>
      </div>
    </section>
  </div>
</template>

<script>
import Icon from './Icon.vue';
import SettingRow from './SettingRow.vue';
import KeyStylePicker from './KeyStylePicker.vue';
import RangeKeys from './RangeKeys.vue';
import { KEY_STYLES } from '../lib/keys';
import { voice, setVoice, openVoiceTest, loadVoice } from '../lib/voice';
import { api } from '../lib/api';
import { THEMES } from '../lib/themes';
import { prefs, setPref } from '../lib/prefs';
import { micChoice, openMic } from '../lib/recorder';
import { midiToName } from '../lib/music';
import { refreshProgress } from '../lib/progress';

const GOALS = [5, 10, 15, 20, 30, 45, 60, 90];

export default {
  name: 'SettingsPage',
  components: { Icon, SettingRow, KeyStylePicker, RangeKeys },
  data() {
    return {
      prefs, themes: THEMES, goals: GOALS, goal: prefs.goal_minutes, error: null, storage: null, asking: null, done: null,
      mic: micChoice.get(), mics: [], testing: false, level: 0, note: null,
      effects: [['full', 'Full'], ['calm', 'Calm'], ['off', 'Off']],
      sizes: [['normal', 'Normal'], ['large', 'Large'], ['huge', 'Extra large']],
      strictness: [['gentle', 'Gentle'], ['normal', 'Normal'], ['strict', 'Strict']],
      backings: [['original', 'The singer'], ['instrumental', 'Music only'], ['silent', 'No music']], voice,
    };
  },
  computed: {
    styleName() { return (KEY_STYLES.find((s) => s.id === this.prefs.key_style) || KEY_STYLES[0]).name; },
    voiceAbout() {
      const p = this.voice.profile;
      if (!p) return 'A 1-minute test finds the lowest and highest notes that feel good to you. Then every song can suggest the key that suits you.';
      const what = `${p.low_name} to ${p.high_name}, closest to a ${p.voice_type.toLowerCase()} voice. The gold part is where you sing most easily.`;
      return p.source === 'test' ? what : `A first guess from what you sang: ${what} The test makes it exact.`;
    },
    goalIndex() { return GOALS.reduce((best, g, i) => (Math.abs(g - this.goal) < Math.abs(GOALS[best] - this.goal) ? i : best), 0); },
    heard() {
      if (this.note != null) return `I hear ${midiToName(this.note)}. Your microphone works.`;
      return this.level > 0.06 ? 'I hear sound, but no clear note yet. Hold a long “aah”.' : 'Sing a long “aah”.';
    },
    wipes() {
      const s = this.storage || {};
      return [
        { id: 'audio', name: 'Delete recordings', about: 'Frees the space. Scores, reports and starred recordings stay.', yes: `Delete ${s.recordings || 0} recordings`, done: 'Deleted. Your scores are still there.', count: s.recordings, run: api.deleteRecordings },
        { id: 'all', name: 'Delete my history', about: 'Removes every take, score and recording. Your songs stay. This cannot be undone.', yes: `Delete all ${s.takes || 0} takes`, done: 'Your history is empty now.', count: s.takes, run: api.deleteHistory },
      ];
    },
  },
  watch: { 'prefs.goal_minutes'(v) { this.goal = v; } },
  activated() {
    loadVoice(true);
    this.done = null;
    this.refresh();
    this.findMics();
  },
  deactivated() { this.stopTest(); },
  methods: {
    swatch: (t) => ({ background: `linear-gradient(140deg, ${t.bg[2]}, ${t.bg[0]} 60%)`, color: t.ink[0], '--edge': t.gold, '--sub': t.ink[1] }),
    size: (b) => (b > 1e9 ? `${(b / 1e9).toFixed(1)} GB` : `${Math.round(b / 1e6)} MB`),
    async set(key, value) {
      this.error = null;
      try { await setPref(key, value); } catch (e) { this.error = `That couldn't be saved. ${e.message}`; }
    },
    async saveGoal() {
      await this.set('goal_minutes', this.goal);
      refreshProgress();
    },
    openVoiceTest,
    async forgetVoice() {
      try { setVoice((await api.forgetVoice()).voice); } catch (e) { this.error = e.message; }
    },
    async refresh() { try { this.storage = await api.storage(); } catch (e) { this.error = e.message; } },
    async wipe(w) {
      this.asking = null;
      try {
        await w.run();
        this.done = w.id;
      } catch (e) { this.error = e.message; }
      this.refresh();
      refreshProgress();
    },
    // ----- microphone -----
    async findMics() {
      if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
      const all = await navigator.mediaDevices.enumerateDevices();
      this.mics = all.filter((m) => m.kind === 'audioinput' && m.deviceId && !['default', 'communications'].includes(m.deviceId));
      if (this.mic && !this.mics.some((m) => m.deviceId === this.mic) && this.mics.some((m) => m.label)) this.mic = '';
    },
    pickMic() {
      micChoice.set(this.mic);
      if (this.testing) { this.stopTest(); this.startTest(); }
    },
    async startTest() {
      this.error = null;
      const run = (this.testRun = {});
      try {
        const m = await openMic();
        if (this.testRun !== run) { m.close(); return; }
        this.session = m;
      } catch (e) { this.error = e.message; return; }
      this.testing = true;
      this.findMics(); // names are only visible once the microphone is allowed
      let held = 0;
      this.session.start(({ midi, rms }) => {
        // 0.001 is silence, 0.3 is very loud
        const v = Math.max(0, Math.min(1, (Math.log10(Math.max(rms, 1e-4)) + 3) / 2.5));
        this.level += (v - this.level) * (v > this.level ? 0.5 : 0.12);
        if (midi != null) { this.note = midi; held = 40; } else if (--held < 0) this.note = null;
      }, { record: false });
    },
    stopTest() {
      this.testRun = null;
      if (this.session) { this.session.close(); this.session = null; }
      Object.assign(this, { testing: false, level: 0, note: null });
    },
  },
};
</script>

<style scoped>
.settings { display: grid; gap: 2.4rem; padding-top: 2.1rem; max-width: calc(1180px + 2 * var(--gutter)); }
.page-title { justify-self: start; }
section { display: grid; gap: 1.1rem; }
.picker { padding: 0.3rem 0 1.3rem; border-bottom: 1px solid var(--line); }
.range { padding: 0.6rem 0 1.9rem; }
.themes { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 1rem; }
.themes button { position: relative; display: grid; text-align: left; border: 1px solid transparent; outline: 1px solid color-mix(in srgb, var(--edge) 45%, transparent); transition: outline-color 0.2s, transform 0.3s var(--ease); }
.themes button:hover { transform: translateY(-3px); outline-color: var(--edge); }
.themes button:focus-visible { outline: 3px solid var(--edge); }
.themes button[aria-checked='true'] { outline: 2px solid var(--edge); box-shadow: 0 0 34px color-mix(in srgb, var(--edge) 35%, transparent); }
.themes button[aria-checked='true']::after { content: ''; position: absolute; top: -6px; left: calc(50% - 6px); width: 12px; height: 12px; background: var(--edge); transform: rotate(45deg); }
.themes svg { width: 100%; height: 112px; display: block; }
.themes button > span { display: grid; padding: 0.4rem 0.9rem 0.8rem; line-height: 1.3; }
.themes strong { font-size: 1.2rem; font-weight: 600; }
.themes .small { color: var(--sub); }
.rows { padding-block: 0.4rem; }
.mic { display: grid; grid-template-columns: minmax(0, 260px) auto; gap: 0.7rem; }
.meter { grid-column: 1 / -1; position: relative; height: 10px; background: linear-gradient(90deg, var(--bg-600) 42%, rgba(var(--gold-rgb), 0.42) 42% 88%, rgba(var(--off-rgb), 0.45) 88%); opacity: 0.5; overflow: hidden; }
.meter.live { opacity: 1; }
.meter i { position: absolute; inset: 2px 0; background: var(--light); transform-origin: left; }
[data-daylight='yes'] .meter i { background: var(--deep); }
input[type='range'] { width: min(300px, 70vw); }
</style>
