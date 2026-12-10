<template>
  <div>
    <!-- The song page -->
    <article v-if="view === 'setup'" class="song">
      <header :class="{ bare: !song.thumbnail }">
        <div v-if="song.thumbnail" class="art"><img :src="song.thumbnail" alt="" referrerpolicy="no-referrer" /></div>
        <div class="title">
          <h1 class="metal" :class="{ long: name.length > 22 }">{{ name }}</h1>
          <p class="quiet">{{ song.by || song.artist }}</p>
          <div class="go">
            <button class="btn btn-main btn-lg" :disabled="!melody || waitingForKey" @click="begin"><Icon name="play" :size="18" /> {{ waitingForKey ? 'Moving the music…' : section ? 'Sing from here' : 'Sing this song' }}</button>
            <p class="small quiet phones"><Icon name="headphones" /> Wear headphones, so the mic hears only you.</p>
          </div>
        </div>
      </header>

      <p v-if="loadError || error" class="error-text" role="alert">{{ loadError || error }}</p>

      <section v-if="melody" class="melody plate">
        <MelodyMap :notes="melody.notes" :duration="song.duration" :start="section ? section.start : 0" :end="section && section.end < song.duration - 1 ? section.end : null"
          :lyrics="lyrics" @start="setStart" />
        <p class="small quiet under">
          <template v-if="section">
            <span>{{ section.end < song.duration - 1 ? `Practicing ${formatTime(section.start)} to ${formatTime(section.end)}.` : `Starting at ${formatTime(section.start)}.` }}</span>
            <button class="text-btn" @click="section = null">Sing the whole song</button>
          </template>
          <span v-else>The whole melody. Click anywhere on it to start from that point.</span>
          <span class="num end">{{ formatTime(song.duration) }}</span>
        </p>
      </section>

      <div class="settings">
        <section class="plate">
          <h3>Backing</h3>
          <div class="choice" role="radiogroup" aria-label="Backing">
            <button role="radio" :aria-checked="String(track === 'original')" @click="track = 'original'">With the singer</button>
            <button role="radio" :aria-checked="String(track === 'instrumental')" @click="track = 'instrumental'">Music only</button>
            <button role="radio" :aria-checked="String(track === 'silent')" @click="track = 'silent'">No music</button>
          </div>
          <label class="volume small quiet">Volume
            <input type="range" min="0" max="1" step="0.05" v-model.number="volume" :style="{ '--v': volume * 100 + '%' }" /></label>
        </section>

        <section class="plate">
          <h3>Lyrics</h3>
          <p v-if="lyricsLoading" class="quiet">Looking for lyrics…</p>
          <template v-else-if="hasLyrics">
            <p class="quiet">{{ lyrics.synced ? 'Ready, and timed to this recording.' : 'Ready, with rough timing.' }}
              <button class="text-btn" @click="showFinder = true">Change</button></p>
            <div class="nudge small quiet">
              <button class="btn btn-sm" @click="nudge(-0.5)">Earlier</button>
              <button class="btn btn-sm" @click="nudge(0.5)">Later</button>
              <span class="num" v-if="offsetDelta">{{ Math.abs(offsetDelta).toFixed(1) }} s {{ offsetDelta < 0 ? 'earlier' : 'later' }}</span>
            </div>
          </template>
          <p v-else class="quiet">None found for this song. <button class="text-btn" @click="showFinder = true">Find lyrics</button></p>
        </section>

        <section class="wide plate key">
          <div class="key-head">
            <h3>Key</h3>
            <p class="small quiet" aria-live="polite">{{ keyStatus }}</p>
          </div>
          <template v-if="freeKey">
            <p class="quiet">Without music, any key is right. Start on whatever note feels good, and Singit follows you.</p>
          </template>
          <template v-else>
            <div class="stepper">
              <button class="btn btn-sm" :disabled="keyShift <= -6" @click="chooseKey(keyShift - 1)" aria-label="One step lower"><Icon name="down" :size="18" /></button>
              <div class="key-name">
                <strong>{{ keyName(keyShift) }}</strong>
                <span class="small quiet">{{ keyAdvice }}</span>
              </div>
              <button class="btn btn-sm" :disabled="keyShift >= 6" @click="chooseKey(keyShift + 1)" aria-label="One step higher"><Icon name="up" :size="18" /></button>
            </div>
            <div v-if="keyInfo.fits" class="fits" role="radiogroup" aria-label="Key, with how much of the song is in your range">
              <button v-for="f in keyInfo.fits" :key="f.shift" role="radio" :aria-checked="String(f.shift === keyShift)" :class="{ best: f.shift === keyInfo.suggested }"
                :style="{ '--h': f.inside + '%' }" :aria-label="`${keyName(f.shift)}: ${f.inside}% in your range`" :title="`${keyName(f.shift)}: ${f.inside}% of the song is in your range`" @click="chooseKey(f.shift)">
                <i></i><span class="tiny num">{{ f.shift > 0 ? '+' + f.shift : f.shift }}</span>
              </button>
            </div>
            <p v-else class="small quiet">Take the 1-minute voice test, and Singit shows which key suits you. <button class="text-btn" @click="openVoiceTest">Find my range</button></p>
          </template>
          <RangeKeys v-if="songRange" :song="songRange" :you="myRange">{{ rangeText }}</RangeKeys>
        </section>

        <section class="wide plate" v-if="takes.length">
          <h3>Your takes</h3>
          <ol class="takes">
            <li v-for="t in takes" :key="t.at" :class="{ best: t.overall === song.best && t.coverage >= 0.5 }" :style="{ '--h': t.overall + '%' }"
              :title="`${t.overall} on ${new Date(t.at * 1000).toLocaleDateString()}${t.coverage < 0.5 ? ', part of the song' : ''}`"><span class="num tiny">{{ t.overall }}</span></li>
          </ol>
          <p class="small quiet">{{ takesText }}</p>
        </section>
      </div>

      <footer>
        <template v-if="confirming">
          <span>Remove this song and its scores?</span>
          <button class="btn btn-sm" @click="$emit('remove')">Remove</button>
          <button class="btn btn-sm" @click="confirming = false">Keep</button>
        </template>
        <button v-else class="text-btn small remove" @click="confirming = true">Remove song</button>
      </footer>
      <LyricsFinder v-if="showFinder" :song-id="song.id" :initial-query="lyricsQuery" :has-lyrics="hasLyrics" @saved="onLyricsSaved" @close="showFinder = false" />
    </article>

    <!-- The stage -->
    <div v-else-if="view === 'stage'" class="stage" role="dialog" aria-modal="true" :aria-label="`Singing ${name}`">
      <div class="backdrop" :style="song.thumbnail ? { backgroundImage: `url(${song.thumbnail})` } : null"></div>
      <HallBackground :level="level" :height="0.03" dim />
      <template v-if="state === 'singing'">
        <div class="top">
          <button class="btn btn-sm" @click="cancel">Cancel</button>
          <div class="progress">
            <span class="num">{{ formatTime(songTime) }}</span>
            <i><b :style="{ transform: `scaleX(${progress})` }"></b></i>
            <span class="num faint">{{ formatTime(endTime) }}</span>
          </div>
          <button class="btn btn-sm" @click="finish"><Icon name="stop" :size="14" /> Finish and score</button>
        </div>
        <LyricsDisplay v-if="hasLyrics" :lines="lyrics.lines" :offset="lyrics.offset" :time="songTime" />
        <div class="flow">
          <canvas ref="stage" aria-hidden="true"></canvas>
          <transition name="fade"><button v-if="canSkip" class="btn skip" @click="skip"><Icon name="skip" :size="18" /> Skip to the singing</button></transition>
        </div>
        <div class="hud">
          <div class="stat">
            <span class="big num" :class="{ hot: streak >= 5 }" :key="'s' + streak">{{ streak }}</span>
            <span class="small quiet">{{ streak === 1 ? 'note' : 'notes' }} in a row</span>
          </div>
          <TargetGuide :midi="displayMidi" :target-midi="targetMidi" :next-midi="nextMidi" :next-in="nextIn" />
          <div class="stat right">
            <span class="big num">{{ liveFrames > 20 ? liveAcc + '%' : '–' }}</span>
            <span class="small quiet">on pitch</span>
          </div>
        </div>
        <div class="tweaks small quiet">
          <span class="octave">{{ octaveNote }}</span>
          <span class="keyed">{{ freeKey ? freeKeyText : keyShift ? keyName(keyShift) : '' }}</span>
          <button class="btn btn-sm" @click="nextStyle" :aria-label="`Key style: ${styleName}. Choose the next one.`">Keys: {{ styleName }}</button>
          <span v-if="hasLyrics" class="nudge">Lyrics <button class="btn btn-sm" @click="nudge(-0.5)">Earlier</button><button class="btn btn-sm" @click="nudge(0.5)">Later</button></span>
          <label class="volume">Volume <input type="range" min="0" max="1" step="0.05" v-model.number="volume" :style="{ '--v': volume * 100 + '%' }" /></label>
        </div>
      </template>
      <div v-else class="scoring" role="status">
        <PitchCompass excited><span class="scoring-words">Comparing you<br />with the singer</span></PitchCompass>
        <button class="btn" @click="cancel">Cancel</button>
      </div>
    </div>

    <SongReport v-else class="done" :key="report.take.id" :report="report" :lyrics="lyrics" @again="begin" @practice="practice" @back="toSetup" @key="keyFromReport" />
  </div>
</template>

<script>
import { openMic } from '../lib/recorder';
import { Stage } from '../lib/stage';
import { prefs, readLocal, TOLERANCE, writeLocal } from '../lib/prefs';
import { api } from '../lib/api';
import { formatTime, nameToMidi, midiToName } from '../lib/music';
import Icon from './Icon.vue';
import MelodyMap from './MelodyMap.vue';
import RangeKeys from './RangeKeys.vue';
import TargetGuide from './TargetGuide.vue';
import LyricsDisplay from './LyricsDisplay.vue';
import LyricsFinder from './LyricsFinder.vue';
import PitchCompass from './PitchCompass.vue';
import SongReport from './SongReport.vue';
import HallBackground from './HallBackground.vue';
import { KEY_STYLES } from '../lib/keys';
import { voice, keyName, openVoiceTest } from '../lib/voice';
import { setPref } from '../lib/prefs';

const VIEW = { setup: 'setup', singing: 'stage', scoring: 'stage', report: 'report' };

export default {
  name: 'SingAlong',
  components: { Icon, MelodyMap, RangeKeys, TargetGuide, LyricsDisplay, LyricsFinder, PitchCompass, SongReport, HallBackground },
  props: { song: { type: Object, required: true } },
  data() {
    return {
      state: 'setup', melody: null, loadError: null, error: null, report: null, confirming: false,
      track: prefs.backing, volume: readLocal('singit-volume', 0.8), lastRange: readLocal('singit-range'), section: null, level: 0, prefs,
      lyrics: null, lyricsLoading: true, showFinder: false,
      songTime: 0, displayMidi: null, targetMidi: null, nextMidi: null, nextIn: null,
      liveHits: 0, liveFrames: 0, streak: 0, octaveNote: '', voice, freeOffset: null,
      keyInfo: { shift: this.song.key_shift || 0, ready: true, suggested: null, fits: null }, preparing: null, keyError: null,
    };
  },
  computed: {
    view() { return VIEW[this.state]; },
    freeKey() { return this.track === 'silent'; },
    keyShift() { return this.keyInfo.shift; },
    waitingForKey() { return !this.freeKey && !!this.keyShift && !this.keyInfo.ready; },
    keyStatus() {
      if (this.freeKey) return '';
      if (this.keyError) return this.keyError;
      if (this.waitingForKey) return 'Moving the music to this key. This takes about 20 seconds, once.';
      return this.keyShift ? 'The music, the notes and your score all move together.' : '';
    },
    keyAdvice() {
      const best = this.keyInfo.suggested;
      if (best == null) return '';
      if (best === this.keyShift) return best ? 'Best for your voice' : 'This key suits your voice';
      return `Best for you: ${keyName(best).toLowerCase()}`;
    },
    /** The singer's notes in the chosen key. */
    notes() {
      if (!this.melody) return [];
      const k = this.freeKey ? 0 : this.keyShift;
      return Object.freeze(k ? this.melody.notes.map((n) => ({ ...n, midi: n.midi + k })) : this.melody.notes);
    },
    bestOctave() {
      const f = this.keyInfo.fits && this.keyInfo.fits.find((x) => x.shift === (this.freeKey ? 0 : this.keyShift));
      return f ? f.octave : 0;
    },
    styleName() { return (KEY_STYLES.find((s) => s.id === prefs.key_style) || KEY_STYLES[0]).name; },
    freeKeyText() {
      if (this.freeOffset == null) return 'Your own key';
      const k = Math.round(this.freeOffset);
      return k ? `Your key: ${keyName(k).toLowerCase()}` : 'Your key: the original';
    },
    name() { return this.song.name || this.song.title; },
    hasLyrics() { return !!(this.lyrics && this.lyrics.found); },
    endTime() { return this.section ? this.section.end : this.song.duration; },
    progress() {
      const from = this.section ? this.section.start : 0;
      return Math.min(1, Math.max(0, (this.songTime - from) / Math.max(1, this.endTime - from)));
    },
    /** Where the singing really begins. Timed lyrics know best; the melody can contain a stray intro note. */
    firstSung() {
      if (this.hasLyrics && this.lyrics.synced && this.lyrics.lines.length) return this.lyrics.lines[0].start + (this.lyrics.offset || 0);
      return this.melody && this.melody.notes.length ? this.melody.notes[0].start : 0;
    },
    canSkip() { return !this.section && this.songTime > 0 && this.songTime < this.firstSung - 7; },
    songRange() {
      const r = this.song.melody_range;
      if (!r) return null;
      const k = (this.freeKey ? 0 : this.keyShift) + 12 * this.bestOctave;
      return [nameToMidi(r.low) + k, nameToMidi(r.high) + k];
    },
    myRange() {
      const p = this.voice.profile;
      return p ? [p.low, p.high] : this.lastRange;
    },
    rangeText() {
      const [lo, hi] = this.songRange;
      const f = this.keyInfo.fits && this.keyInfo.fits.find((x) => x.shift === this.keyShift);
      if (f && !this.freeKey) {
        const where = this.bestOctave ? `, sung an octave ${this.bestOctave < 0 ? 'lower' : 'higher'} than the singer,` : '';
        return `In this key${where} the song runs from ${midiToName(lo)} to ${midiToName(hi)} (gold). ${f.inside}% of it is in your range (light).`;
      }
      const base = `This song runs from ${midiToName(lo)} to ${midiToName(hi)} (gold).`;
      if (!this.myRange) return `${base} Do a freestyle take first and you'll see your own range here too.`;
      const fits = (k) => lo + k >= this.myRange[0] - 1 && hi + k <= this.myRange[1] + 1;
      if (fits(0)) return `${base} It sits inside the range you showed in freestyle (the light bar).`;
      if (fits(-12)) return `${base} It will suit you an octave lower, and you're scored the same.`;
      if (fits(12)) return `${base} It will suit you an octave higher, and you're scored the same.`;
      return `${base} It stretches past the range you showed in freestyle (the light bar), so expect a few hard notes.`;
    },
    takes() { return this.song.takes || []; },
    takesText() {
      if (this.song.best == null) return 'Sing at least half of the song to set a best score.';
      const n = this.song.take_count || this.takes.length;
      return `Best ${this.song.best}, from ${n} ${n === 1 ? 'take' : 'takes'}.`;
    },
    lyricsQuery() {
      if (this.lyrics && this.lyrics.query) return this.lyrics.query;
      const src = this.lyrics && this.lyrics.source;
      return src && src.track ? `${src.artist || ''} ${src.track}`.trim() : `${this.song.by || ''} ${this.name}`.trim();
    },
    offsetDelta() { return this.hasLyrics ? (this.lyrics.offset || 0) - (this.lyrics.auto_offset || 0) : 0; },
    liveAcc() { return this.liveFrames ? Math.round((100 * this.liveHits) / this.liveFrames) : 0; },
  },
  watch: {
    'prefs.backing'(v) { this.track = v; },
    'prefs.key_style'(v) { if (this.stage) this.stage.setStyle(v); },
    'voice.profile'() { if (this.melody) this.loadKey(); },
    view(v) {
      this.$emit('view', v);
      document.documentElement.style.overflow = v === 'stage' ? 'hidden' : '';
      if (v !== 'stage') window.scrollTo(0, 0);
    },
    volume(v) {
      if (this.audio) this.audio.volume = v;
      writeLocal('singit-volume', v);
    },
  },
  created() {
    this.mic = null;
    this.audio = null;
    this.ready = this.load();
  },
  activated() {
    this.lastRange = readLocal('singit-range');
  },
  beforeDestroy() {
    this.gone = true;
    this.teardown();
    document.documentElement.style.overflow = '';
    if (this.view !== 'setup') this.$emit('view', 'setup');
  },
  methods: {
    formatTime,
    async load() {
      try {
        const m = await api.melody(this.song.id);
        this.melody = Object.freeze(m);
      } catch (e) {
        this.loadError = e.message;
        return;
      }
      this.loadKey();
      // not awaited: a first-time lyrics lookup can take a few seconds
      api.lyrics(this.song.id)
        .then((l) => { this.lyrics = l; }, (e) => { this.lyrics = { found: false, error: e.message }; })
        .finally(() => { this.lyricsLoading = false; });
    },
    async beginWhenReady() {
      await this.ready;
      if (this.melody && this.state === 'setup') this.begin();
    },
    async practiceWhenReady(part) {
      await this.ready;
      if (this.melody) this.practice(part);
    },
    setStart(t) { this.section = t > 0 ? { start: t, end: this.song.duration } : null; },
    practice(sec) {
      this.section = { start: Math.max(0, sec.start - 2), end: Math.min(this.song.duration, sec.end + 1) };
      this.begin();
    },
    toSetup() {
      this.state = 'setup';
      this.section = null;
    },
    onLyricsSaved(doc) {
      this.lyrics = doc;
      this.showFinder = false;
    },
    keyName,
    openVoiceTest,
    async loadKey() {
      try {
        const info = await api.songKey(this.song.id);
        // a key chosen meanwhile wins over the saved one
        if (this.keyShift === info.shift || !this.keyTimer) this.keyInfo = info;
        else this.keyInfo = { ...this.keyInfo, fits: info.fits, suggested: info.suggested };
        if (info.shift && !info.ready && this.keyShift === info.shift) this.prepareKey(info.shift);
      } catch (e) { /* the page works in the original key */ }
    },
    chooseKey(shift) {
      shift = Math.max(-6, Math.min(6, shift));
      if (shift === this.keyShift) return;
      this.keyError = null;
      this.keyInfo = { ...this.keyInfo, shift, ready: shift === 0 };
      clearTimeout(this.keyTimer);
      // stepping through keys quickly only prepares the one you stop at
      this.keyTimer = setTimeout(async () => {
        try {
          const info = await api.setSongKey(this.song.id, shift);
          if (this.keyShift !== shift) return;
          this.keyInfo = info;
          this.$emit('changed');
          if (!info.ready) this.prepareKey(shift);
        } catch (e) { this.keyError = e.message; }
      }, 450);
    },
    async prepareKey(shift) {
      if (this.preparing === shift) return;
      this.preparing = shift;
      try {
        await api.prepareKey(this.song.id, shift);
        if (this.keyShift === shift) this.keyInfo = { ...this.keyInfo, ready: true };
      } catch (e) {
        if (this.keyShift === shift) this.keyError = e.message;
      } finally {
        if (this.preparing === shift) this.preparing = null;
      }
    },
    keyFromReport(shift) {
      this.toSetup();
      if (this.track === 'silent') this.track = prefs.backing === 'silent' ? 'original' : prefs.backing;
      this.chooseKey(shift);
    },
    nextStyle() {
      const i = KEY_STYLES.findIndex((s) => s.id === prefs.key_style);
      setPref('key_style', KEY_STYLES[(i + 1) % KEY_STYLES.length].id).catch(() => {});
    },
    nudge(delta) {
      if (!this.hasLyrics) return;
      this.lyrics.offset = Math.round(((this.lyrics.offset || 0) + delta) * 100) / 100;
      clearTimeout(this.nudgeTimer);
      const id = this.song.id, value = this.lyrics.offset;
      this.nudgeTimer = setTimeout(() => api.setLyricsOffset(id, value).catch(() => {}), 600);
    },

    // ----- singing -----
    fail(message) {
      this.teardown();
      this.error = message;
      this.state = 'setup';
    },
    async begin() {
      if (this.opening || this.state === 'singing' || this.waitingForKey) return;
      this.opening = true;
      this.error = null;
      try {
        this.mic = await openMic();
      } catch (e) {
        this.fail(e.message);
        return;
      } finally {
        this.opening = false;
      }
      const ctx = this.mic.ctx;
      if (this.gone) { this.teardown(); return; } // left the page while the browser was asking for the microphone
      // without music the song still runs, silently: it keeps the time for the notes
      const audio = new Audio(api.audioUrl(this.song.id, this.freeKey ? 'instrumental' : this.track, this.freeKey ? 0 : this.keyShift));
      audio.preload = 'auto';
      audio.volume = this.volume;
      this.audio = audio;
      // play through the same AudioContext so mic and song share a clock
      const out = ctx.createGain();
      out.gain.value = this.freeKey ? 0 : 1;
      ctx.createMediaElementSource(audio).connect(out);
      out.connect(ctx.destination);

      const from = this.section ? this.section.start : 0;
      Object.assign(this, { liveHits: 0, liveFrames: 0, streak: 0, octaveNote: '', songTime: from, displayMidi: null, targetMidi: null, nextMidi: null, nextIn: null });
      this.octaveVotes = [];
      this.octaveShift = this.bestOctave; // with a voice profile we know your octave before you sing
      this.keyVotes = [];
      this.freeOffset = null;
      this.songZero = null;
      this.clock = { since: null, samples: [] };
      this.sungFrom = from;
      this.state = 'singing';
      await this.$nextTick();
      this.stage = new Stage(this.$refs.stage, this.notes, TOLERANCE[prefs.strictness], { style: prefs.key_style, from, to: this.endTime });
      this.mic.start((frame) => this.onFrame(frame));

      const restart = () => { if (this.audio === audio) this.clock = { since: performance.now(), samples: [] }; };
      audio.addEventListener('playing', restart);
      audio.addEventListener('seeked', restart);
      audio.addEventListener('ended', () => { if (this.audio === audio) this.finish(); });
      try {
        await new Promise((resolve, reject) => {
          audio.addEventListener('loadedmetadata', resolve, { once: true });
          audio.addEventListener('error', () => reject(new Error('the audio file could not be read')), { once: true });
        });
        if (this.audio !== audio) return; // cancelled while loading
        if (from) audio.currentTime = from;
        await audio.play();
      } catch (e) {
        if (this.audio === audio) this.fail(`The song couldn't be played: ${e.message}. Try the other backing, or remove the song and add it again.`);
      }
    },
    skip() {
      const to = Math.max(0, this.firstSung - 3);
      this.songZero = null; // measured again once the player has landed
      this.clock.since = null;
      this.audio.currentTime = to;
      this.sungFrom = to;
      this.songTime = to;
      this.stage.reset(to);
      Object.assign(this, { liveHits: 0, liveFrames: 0, streak: 0 });
      this.octaveVotes = [];
    },
    /**
     * Find songZero: the audio-clock time at which song time was 0, as you hear it. The clock and the player
     * start moving at slightly different moments, so measure while both run, then keep the value.
     */
    readClock() {
      const { clock, audio, mic } = this;
      if (!clock.since || audio.paused || audio.seeking) return;
      const age = performance.now() - clock.since;
      if (age < 200 || age > 1600) return;
      clock.samples.push(mic.ctx.currentTime - audio.currentTime);
      const recent = clock.samples.slice(-25).sort((a, b) => a - b);
      this.songZero = recent[recent.length >> 1] + (mic.ctx.outputLatency || 0) + (mic.ctx.baseLatency || 0);
    },
    onFrame({ midi, rms, time }) {
      if (this.state !== 'singing') return;
      this.readClock();
      if (this.songZero == null) return;
      const t = time - this.songZero;
      this.songTime = Math.max(0, t);
      if (this.section && t >= this.section.end) { this.finish(); return; }

      const notes = this.notes;
      const i = this.stage.noteAt(t);
      const note = i >= 0 ? notes[i] : null;
      this.targetMidi = note ? note.midi : null;
      let k = note ? i + 1 : this.stage.cursor;
      while (k < notes.length && notes[k].start <= t) k++;
      this.nextMidi = notes[k] ? notes[k].midi : null;
      this.nextIn = notes[k] ? notes[k].start - t : null;

      let sung = midi;
      if (this.freeKey && midi != null) {
        if (note) this.learnKey(midi - note.midi);
        if (this.freeOffset != null) sung = midi - this.freeOffset;
      }
      if (sung != null && note) this.learnOctave(Math.round((sung - note.midi) / 12));
      const shown = sung == null ? null : sung - 12 * this.octaveShift;
      if (midi != null && note) {
        this.liveFrames++;
        if (Math.abs(shown - note.midi) <= TOLERANCE[prefs.strictness]) this.liveHits++;
      }
      this.displayMidi = shown;
      this.level = midi == null ? 0 : Math.min(1, Math.sqrt(rms) * 2);
      this.stage.frame(t, shown, rms);
      if (this.streak !== this.stage.streak) this.streak = this.stage.streak;
    },
    /** Without music any key is right: find the one you sing in, and show you on the singer's notes. */
    learnKey(diff) {
      const fold = (d) => (((d % 12) + 18) % 12) - 6; // -6 to 6: octaves don't matter
      this.keyVotes.push(fold(diff));
      if (this.keyVotes.length > 150) this.keyVotes.shift();
      if (this.keyVotes.length < 25 || this.keyVotes.length % 5) return;
      let best = 0, bestCount = -1;
      for (let s = -6; s < 6; s += 0.25) {
        const count = this.keyVotes.filter((v) => Math.abs(fold(v - s)) < 0.5).length;
        if (count > bestCount) { best = s; bestCount = count; }
      }
      const near = this.keyVotes.map((v) => fold(v - best)).filter((v) => Math.abs(v) < 0.5);
      const exact = fold(best + near.reduce((a, b) => a + b, 0) / Math.max(1, near.length));
      if (this.freeOffset == null || Math.abs(fold(exact - this.freeOffset)) > 0.3) this.freeOffset = exact;
    },
    /** Singing in another octave is fine: notice it and show the voice in the singer's octave. */
    learnOctave(vote) {
      this.octaveVotes.push(vote);
      if (this.octaveVotes.length > 60) this.octaveVotes.shift();
      if (this.octaveVotes.length < 20) return;
      const shift = [...this.octaveVotes].sort((a, b) => a - b)[this.octaveVotes.length >> 1];
      if (shift !== this.octaveShift) this.octaveShift = shift;
      const n = Math.abs(shift);
      const text = shift ? `You're singing ${n === 1 ? 'an octave' : `${n} octaves`} ${shift < 0 ? 'lower' : 'higher'}. That's fine.` : '';
      if (text !== this.octaveNote) this.octaveNote = text;
    },
    async finish() {
      if (this.state !== 'singing') return;
      this.state = 'scoring';
      const songZero = this.songZero;
      // not the last drawn position: drawing stops while the tab is hidden, the song does not
      const sungUntil = songZero == null ? this.songTime : Math.min(this.endTime, Math.max(this.songTime, this.mic.ctx.currentTime - songZero));
      const request = {};
      this.scoreRequest = request;
      if (this.audio) this.audio.pause();
      const { wav, startTime, seconds } = await this.mic.stop();
      if (this.scoreRequest !== request) return; // cancelled
      this.teardown();
      if (songZero == null || seconds < 2) {
        this.fail('That was too short to score. Sing along for a little longer.');
        return;
      }
      try {
        const report = await api.score(this.song.id, wav, { offset: songZero - startTime, sungUntil, sungFrom: this.sungFrom, key: this.freeKey ? 0 : this.keyShift, freeKey: this.freeKey });
        if (this.scoreRequest !== request) return;
        this.report = Object.freeze(report);
        this.state = 'report';
        this.$emit('scored');
      } catch (e) {
        if (this.scoreRequest === request) this.fail(e.message);
      }
    },
    cancel() {
      this.scoreRequest = null; // a pending score is ignored
      this.teardown();
      this.state = 'setup';
    },
    teardown() {
      const { audio, mic } = this;
      this.audio = null;
      this.mic = null;
      if (audio) { audio.pause(); audio.removeAttribute('src'); audio.load(); }
      if (mic) mic.close();
    },
  },
};
</script>

<style scoped>
/* ----- song page ----- */
.song { padding: 0 var(--gutter) 2rem clamp(1.5rem, 4vw, 4rem); display: grid; gap: 1.8rem; }
.done { max-width: calc(1500px + 2 * var(--gutter)); margin: 0 auto; padding: 0 var(--gutter) 4rem; }
header { position: relative; display: grid; align-items: end; min-height: clamp(300px, 46vh, 460px); }
header.bare { min-height: 0; padding-top: 2rem; }
.art { position: absolute; inset: calc(var(--bar) * -1) calc(var(--gutter) * -1) 0 12%; -webkit-mask: linear-gradient(90deg, transparent, #000 45%), linear-gradient(#000 45%, transparent); mask: linear-gradient(90deg, transparent, #000 45%), linear-gradient(#000 45%, transparent); -webkit-mask-composite: source-in; mask-composite: intersect; }
.art img { width: 100%; height: 100%; object-fit: cover; object-position: 50% 30%; filter: sepia(0.28) saturate(0.85) brightness(0.78); animation: arrive 0.9s var(--ease); }
@keyframes arrive { from { opacity: 0; transform: scale(1.04); } }
.title { position: relative; display: grid; gap: 0.35rem; justify-items: start; }
h1 { font-size: clamp(2.6rem, 5.6vw, 5rem); font-weight: 650; font-stretch: 114%; letter-spacing: -0.025em; line-height: 1; overflow-wrap: anywhere; filter: drop-shadow(0 2px 18px rgba(var(--bg-rgb), 0.85)); }
h1.long { font-size: clamp(2.1rem, 4vw, 3.6rem); }
.title > p { font-size: var(--t-lg); text-shadow: 0 1px 12px var(--bg-900); }
.go { display: flex; flex-wrap: wrap; align-items: center; gap: 0.9rem 1.5rem; margin-top: 1.1rem; }
.phones { display: flex; align-items: center; gap: 0.5rem; }
.melody { display: grid; gap: 0.4rem; }
.under { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0 0.9rem; max-width: none; min-height: 2.2rem; }
.under .end { margin-left: auto; }
.settings { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1.2rem; }
.settings section { display: grid; gap: 0.7rem; align-content: start; justify-items: start; }
.wide > .range { width: 100%; }
.volume { display: flex; align-items: center; gap: 0.9rem; }
.volume input { width: 160px; }
.nudge { display: inline-flex; align-items: center; gap: 0.5rem; }
/* each take is a column on the same 0-100 scale */
.takes { list-style: none; display: flex; align-items: end; gap: 6px; height: 84px; border-bottom: 1px solid var(--line-strong); padding-right: 1rem; }
.takes li { position: relative; width: 30px; height: calc(var(--h) * 0.72); background: linear-gradient(rgba(var(--gold-rgb), 0.42), rgba(var(--gold-rgb), 0.05)); border-top: 2px solid var(--gold); }
.takes li.best { background: linear-gradient(rgba(var(--light-rgb), 0.9), rgba(var(--gold-rgb), 0.2)); border-color: var(--light); box-shadow: 0 0 20px rgba(var(--gold-rgb), 0.4); }
.takes span { position: absolute; bottom: 100%; left: 0; right: 0; text-align: center; color: var(--ink-2); padding-bottom: 1px; }
footer { display: flex; flex-wrap: wrap; align-items: center; gap: 0.7rem; border-top: 1px solid var(--line); padding-top: 0.9rem; min-height: 60px; }
.remove { color: var(--ink-3); text-decoration-color: var(--bg-500); }

/* ----- stage ----- */
.stage { position: fixed; inset: 0; z-index: 30; display: flex; flex-direction: column; background: var(--bg-900); overflow: hidden; animation: curtain 0.5s var(--ease); }
@keyframes curtain { from { opacity: 0; } }
.stage > * { position: relative; }
.stage > .hall { position: absolute; }
.stage > .backdrop { position: absolute; inset: -80px; background: center / cover; filter: blur(48px) sepia(0.55) saturate(1.1) brightness(0.32); }
.stage > .backdrop::after { content: ''; position: absolute; inset: 0; background: linear-gradient(rgba(var(--bg-rgb), 0.25), rgba(var(--bg-rgb), 0.82)); }
.top { display: grid; grid-template-columns: auto minmax(0, 560px) auto; justify-content: space-between; align-items: center; gap: 1rem; padding: 1rem var(--gutter) 0.4rem; }
.progress { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 0.8rem; font-size: var(--t-sm); }
.progress i { position: relative; height: 2px; background: rgba(var(--ink-rgb), 0.2); }
.progress b { position: absolute; inset: 0; background: linear-gradient(90deg, var(--deep), var(--gold) 60%, var(--light)); box-shadow: 0 0 12px var(--gold); transform-origin: left; }
.flow { flex: 1; min-height: 170px; position: relative; }
.flow canvas { position: absolute; inset: 0; width: 100%; height: 100%; -webkit-mask: linear-gradient(90deg, rgba(0, 0, 0, 0.3), #000 12%, #000 82%, transparent); mask: linear-gradient(90deg, rgba(0, 0, 0, 0.3), #000 12%, #000 82%, transparent); }
.skip { position: absolute; right: var(--gutter); bottom: 1rem; }
.hud { background: linear-gradient(rgba(var(--gold-rgb), 0.1), transparent 70%); display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 820px) minmax(0, 1fr); align-items: center; gap: 1.5rem; padding: 0.8rem var(--gutter); border-top: 1px solid var(--line); }
.stat { display: grid; line-height: 1.15; }
.stat.right { justify-items: end; }
.big { font-size: clamp(1.7rem, 3vw, 2.6rem); font-weight: 650; }
.hot { color: var(--light); text-shadow: 0 0 26px var(--gold); animation: bump 0.3s var(--ease); transform-origin: left; }
@keyframes bump { from { transform: scale(1.28); } }
.tweaks { display: grid; grid-template-columns: minmax(0, 1fr) 14.5rem auto auto auto; align-items: center; gap: 0.2rem 1.6rem; min-height: 46px; padding: 0 var(--gutter) 0.8rem; }
.tweaks .octave { min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tweaks .keyed { color: var(--gold); white-space: nowrap; text-align: right; overflow: hidden; text-overflow: ellipsis; }
.key { display: grid; gap: 1rem; }
.key-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0.2rem 1rem; justify-content: space-between; width: 100%; }
.key-head p { min-height: 1.5em; }
.stepper { display: grid; grid-template-columns: auto minmax(0, 15rem) auto; align-items: center; gap: 0.9rem; }
.key-name { display: grid; text-align: center; line-height: 1.25; }
.key-name strong { font-size: var(--t-lg); font-weight: 600; }
.key-name span { min-height: 1.3em; }
/* how much of the song is in your range, for each key */
.fits { display: grid; grid-template-columns: repeat(13, minmax(0, 1fr)); gap: 4px; width: 100%; max-width: 620px; padding-top: 10px; }
.fits button { position: relative; display: grid; grid-template-rows: 54px auto; gap: 4px; padding: 0; color: var(--ink-3); }
.fits i { align-self: end; height: max(3px, calc(var(--h) * 0.54)); background: linear-gradient(rgba(var(--gold-rgb), 0.5), rgba(var(--gold-rgb), 0.12)); border-top: 2px solid rgba(var(--gold-rgb), 0.7); transition: background 0.2s; }
.fits button:hover i { background: linear-gradient(rgba(var(--light-rgb), 0.6), rgba(var(--gold-rgb), 0.2)); }
.fits button[aria-checked='true'] { color: var(--ink); font-weight: 600; }
.fits button[aria-checked='true'] i { background: linear-gradient(var(--light), rgba(var(--gold-rgb), 0.35)); border-color: var(--light); box-shadow: 0 0 16px rgba(var(--gold-rgb), 0.5); }
.fits button.best::before { content: ''; position: absolute; top: -9px; left: 50%; width: 7px; height: 7px; margin-left: -3.5px; transform: rotate(45deg); background: var(--metal); box-shadow: 0 0 10px rgba(var(--gold-rgb), 0.8); }
.tweaks .volume input { width: 120px; }
.scoring { margin: auto; display: grid; justify-items: center; gap: 1rem; }
.scoring .compass { width: min(480px, 78vw, 66vh); }
.scoring-words { font-size: var(--t-lg); font-weight: 600; line-height: 1.25; }
.fade-enter-active, .fade-leave-active { transition: opacity 0.3s; }
.fade-enter, .fade-leave-to { opacity: 0; }

@media (max-width: 960px) {
  .song { padding-left: var(--gutter); }
  .art { left: calc(var(--gutter) * -1); -webkit-mask: linear-gradient(#000 30%, transparent); mask: linear-gradient(#000 30%, transparent); -webkit-mask-composite: initial; mask-composite: initial; }
  header { min-height: 320px; }
}
@media (max-width: 700px) {
  .settings { grid-template-columns: 1fr; }
  .top { grid-template-columns: auto auto; }
  .progress { grid-column: 1 / -1; order: 3; }
  .hud { grid-template-columns: 1fr 1fr; }
  .hud .guide { grid-column: 1 / -1; order: -1; }
  .stat.right { justify-items: end; }
  .tweaks .volume { display: none; }
  .tweaks { grid-template-columns: minmax(0, 1fr) auto; }
  .tweaks .keyed, .tweaks .octave { display: none; }
}
@media (max-height: 720px) {
  .top { padding-top: 0.6rem; }
  .flow { min-height: 130px; }
  .hud { padding-block: 0.4rem; }
  .tweaks { padding-bottom: 0.4rem; }
  .tweaks .btn-sm { min-height: 30px; padding-block: 0.15rem 0.08rem; }
}
</style>
