import { api } from './api';

/**
 * Plays a finished take: your recording, alone or together with the song, exactly in time.
 * All positions are song time (for a freestyle take, recording time).
 *
 * Both sounds are decoded up front and started on the same audio clock, so they can't drift apart.
 */
export class TakePlayer {
  /** shift: recording time = song time + shift */
  constructor({ takeId, songId = null, key = 0, shift = 0, from = 0, to = 0, onChange = () => {} }) {
    Object.assign(this, { takeId, songId, key, shift, from, to, onChange });
    this.volume = { you: 1, backing: 0.7 };
    this.backing = null;      // 'original' | 'instrumental' | null
    this.buffers = {};
    this.playing = false;
    this.at = from;
    this.nodes = [];
    this.job = 0;
  }

  context() {
    if (!this.ctx) {
      this.ctx = new (window.AudioContext || window.webkitAudioContext)();
      this.gain = {};
      for (const k of ['you', 'backing']) {
        this.gain[k] = this.ctx.createGain();
        this.gain[k].gain.value = this.volume[k];
        this.gain[k].connect(this.ctx.destination);
      }
    }
    return this.ctx;
  }

  load(name) {
    if (!this.buffers[name]) {
      const url = name === 'you' ? api.takeAudioUrl(this.takeId) : api.audioUrl(this.songId, name, this.key);
      this.buffers[name] = fetch(url)
        .then((r) => {
          if (!r.ok) throw new Error(name === 'you' ? "Your recording couldn't be loaded." : "The song couldn't be loaded.");
          return r.arrayBuffer();
        })
        .then((b) => this.context().decodeAudioData(b))
        .catch((e) => { delete this.buffers[name]; throw e; });
    }
    return this.buffers[name];
  }

  setVolume(who, v) {
    this.volume[who] = v;
    if (this.gain) this.gain[who].gain.setTargetAtTime(v, this.ctx.currentTime, 0.02);
  }

  async setBacking(name) {
    this.backing = name;
    if (this.playing && !this.solo) await this.play(this.position(), { until: this.until });
  }

  position() {
    if (!this.playing) return this.at;
    return Math.min(this.until, this.startAt + Math.max(0, this.ctx.currentTime - this.startClock));
  }

  /**
   * Play from a position. `only` limits it to one sound: 'you', or 'original' for the singer's version.
   */
  async play(at = this.position(), { until = this.to, only = null } = {}) {
    const job = ++this.job;
    this.silence();
    const ctx = this.context();
    const wanted = only ? [only] : ['you', this.backing].filter(Boolean);
    this.loading = true;
    this.onChange();
    let sounds;
    try {
      [, ...sounds] = await Promise.all([ctx.resume(), ...wanted.map((n) => this.load(n))]);
    } finally {
      if (job === this.job) this.loading = false;
    }
    if (job !== this.job) return; // something else was pressed meanwhile
    if (at >= until - 0.05) at = this.from;

    const clock = ctx.currentTime + 0.06;
    wanted.forEach((name, i) => {
      const node = ctx.createBufferSource();
      node.buffer = sounds[i];
      const mine = name === 'you';
      node.connect(mine ? this.gain.you : only ? ctx.destination : this.gain.backing);
      const pos = at + (mine ? this.shift : 0);  // where in this file
      const wait = Math.max(0, -pos);
      const length = until - at - wait;
      if (length > 0 && pos < sounds[i].duration) node.start(clock + wait, Math.max(0, pos), length);
      this.nodes.push(node);
    });
    Object.assign(this, { playing: true, startAt: at, startClock: clock, until, solo: only });
    clearTimeout(this.endTimer);
    this.endTimer = setTimeout(() => { if (job === this.job) this.stop(only ? at : this.from); }, (until - at) * 1000 + 120);
    this.onChange();
  }

  silence() {
    clearTimeout(this.endTimer);
    for (const n of this.nodes) { try { n.stop(); } catch (e) { /* never started */ } n.disconnect(); }
    this.nodes = [];
  }

  pause() { this.stop(this.position()); }

  stop(at) {
    this.job++;
    this.silence();
    Object.assign(this, { playing: false, loading: false, at, solo: null });
    this.onChange();
  }

  seek(at) {
    at = Math.max(this.from, Math.min(this.to, at));
    if (this.playing && !this.solo) return this.play(at);
    if (this.playing) this.stop(at);
    this.at = at;
    this.onChange();
    return null;
  }

  destroy() {
    this.job++;
    this.silence();
    this.playing = false;
    this.onChange = () => {};
    if (this.ctx) this.ctx.close();
    this.buffers = {};
  }
}
