import { NOTE_NAMES, isSharpKey } from './music';
import { C } from './themes';
import { calm } from './prefs';

const TAU = Math.PI * 2;
const TRAIL_SECONDS = 3.2;
const FONT = '"Anek Latin Variable", sans-serif';

const pitchAngle = (midi) => (midi / 12) * TAU - Math.PI / 2; // C at the top, clockwise

/**
 * The pitch compass: the 12 notes as a circle, built like a golden instrument.
 *
 *  idle   wave packets travel around the rings
 *  live   every moment of your voice leaves the core and travels outward. The angle is the note, so a held
 *         note is a straight ray, vibrato is a ripple and a slide is a spiral.
 *  print  a finished take wrapped around the circle: time runs clockwise, height is pitch.
 */
export class Compass {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.mode = 'idle';
    this.trail = [];
    this.level = 0;
    this.levelTarget = 0;
    this.excite = 0;
    this.exciteTarget = 0;
    this.midi = null;
    this.print = null;
    this.printStart = 0;
    this.playhead = null;
    this.raf = null;
    this.onChange = () => this.kick();
    window.addEventListener('resize', this.onChange);
    window.addEventListener('singit-theme', this.onChange);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(this.onChange);
  }

  destroy() {
    cancelAnimationFrame(this.raf);
    this.raf = null;
    this.dead = true;
    window.removeEventListener('resize', this.onChange);
    window.removeEventListener('singit-theme', this.onChange);
  }

  setMode(mode) {
    this.mode = mode;
    if (mode !== 'live') { this.midi = null; this.levelTarget = 0; }
    if (mode === 'live') this.trail = [];
    this.kick();
  }

  /** Live voice. midi is null when silent. */
  push(midi, rms) {
    this.midi = midi;
    this.levelTarget = Math.min(1, Math.sqrt(Math.max(0, rms || 0)) * 2.2);
    this.trail.push({ midi, born: performance.now() / 1000, level: this.levelTarget });
    if (this.trail.length > 900) this.trail.splice(0, 300);
  }

  /** notes: [{start, end, midi, verdict}], curve: {fps, midi[]}, from/to in seconds */
  setPrint({ notes, curve, from, to }) {
    const span = Math.max(1, to - from);
    const inside = notes.filter((n) => n.end > from && n.start < to);
    const pitches = inside.map((n) => n.midi).sort((a, b) => a - b);
    const lo = (pitches[Math.floor(pitches.length * 0.02)] || 55) - 2;
    const hi = (pitches[Math.floor(pitches.length * 0.98)] || 67) + 2;
    const turn = (t) => (t - from) / span;
    const height = (m) => Math.max(-0.12, Math.min(1.12, (m - lo) / Math.max(6, hi - lo)));
    const points = [];
    if (curve) {
      const i0 = Math.max(0, Math.floor(from * curve.fps));
      const i1 = Math.min(curve.midi.length, Math.ceil(to * curve.fps));
      const step = Math.max(1, Math.floor((i1 - i0) / 1800));
      for (let i = i0; i < i1; i += step) {
        const m = curve.midi[i];
        points.push(m == null ? null : { a: turn(i / curve.fps), h: height(m) });
      }
    }
    this.print = {
      points, turn,
      arcs: inside.map((n) => ({ a0: Math.max(0, turn(n.start)), a1: Math.min(1, turn(n.end)), h: height(n.midi), verdict: n.verdict })),
    };
    this.printStart = performance.now();
    this.setMode('print');
  }

  /** Show where playback is on a finished take (song time), or null. */
  setPlayhead(t) {
    this.playhead = t;
    this.kick();
  }

  kick() {
    if (!this.raf && !this.dead) this.raf = requestAnimationFrame(() => this.frame());
  }

  frame() {
    this.raf = null;
    if (this.dead) return;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const w = this.canvas.clientWidth, h = this.canvas.clientHeight;
    if (w && h) {
      const pw = Math.round(w * dpr), ph = Math.round(h * dpr);
      if (this.canvas.width !== pw || this.canvas.height !== ph) { this.canvas.width = pw; this.canvas.height = ph; }
      const ctx = this.ctx;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);
      ctx.translate(w / 2, h / 2);
      this.half = Math.min(w, h) / 2;
      this.t = calm() ? 2 : performance.now() / 1000;
      this.level += (this.levelTarget - this.level) * 0.18;
      this.excite += (this.exciteTarget - this.excite) * 0.08;
      this.drawBezel();
      if (this.mode === 'print') this.drawPrint();
      else {
        this.drawDial();
        this.drawRings();
        this.drawCorona();
        if (this.mode === 'live') this.drawVoice();
      }
    }
    if (this.mode === 'live' || !calm() || (this.mode === 'print' && performance.now() - this.printStart < 2000)) this.kick();
  }

  /** Brushed gold that catches the light from a slowly moving direction. */
  metal(alpha = 1, turn = 0) {
    const g = this.ctx.createConicGradient(this.t * 0.12 + turn, 0, 0);
    const stops = [['deep', 0], ['gold', 0.1], ['light', 0.17], ['gold', 0.25], ['deep', 0.4], ['gold', 0.55], ['light', 0.66], ['gold', 0.76], ['deep', 0.9], ['deep', 1]];
    for (const [c, at] of stops) g.addColorStop(at, `rgba(${C[c]},${alpha})`);
    return g;
  }

  circle(r, width, style) {
    const { ctx } = this;
    ctx.beginPath();
    ctx.arc(0, 0, r, 0, TAU);
    ctx.lineWidth = width;
    ctx.strokeStyle = style;
    ctx.stroke();
  }

  gem(r, a, size, fill) {
    const { ctx } = this;
    const x = Math.cos(a) * r, y = Math.sin(a) * r;
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(a);
    ctx.beginPath();
    ctx.moveTo(size * 1.5, 0); ctx.lineTo(0, size); ctx.lineTo(-size * 1.5, 0); ctx.lineTo(0, -size);
    ctx.closePath();
    ctx.fillStyle = fill;
    ctx.fill();
    ctx.restore();
  }

  // ----- the case: rims, an engraved band that turns very slowly, and glow behind it all -----
  drawBezel() {
    const { ctx, half, t } = this;
    const print = this.mode === 'print';
    const glow = ctx.createRadialGradient(0, 0, half * 0.1, 0, 0, half);
    const strength = (C.daylight ? 0.5 : 1) * (0.2 + this.excite * 0.14 + this.level * 0.25);
    glow.addColorStop(0, `rgba(${C.gold},${strength})`);
    glow.addColorStop(0.55, `rgba(${C.gold},${strength * 0.28})`);
    glow.addColorStop(1, `rgba(${C.gold},0)`);
    ctx.fillStyle = glow;
    ctx.beginPath();
    ctx.arc(0, 0, half, 0, TAU);
    ctx.fill();
    ctx.beginPath();
    ctx.arc(0, 0, half * 0.97, 0, TAU);
    ctx.fillStyle = `rgba(${C.bg},0.35)`;
    ctx.fill();

    this.circle(half * 0.988, Math.max(1.5, half * 0.0065), this.metal(1));
    this.circle(half * 0.972, 0.8, this.metal(0.7, 1.5));
    const band = print ? 0.945 : 0.8;
    this.circle(half * (band + 0.018), 1, this.metal(0.85, 2.5));
    this.circle(half * (band - 0.018), 1, this.metal(0.85, 0.6));
    // engraving: a braid of two fine waves
    ctx.save();
    ctx.rotate(t * 0.014);
    ctx.lineWidth = 0.8;
    ctx.strokeStyle = this.metal(0.75, 4 - t * 0.014);
    for (const side of [0, Math.PI]) {
      ctx.beginPath();
      for (let k = 0; k <= 720; k++) {
        const a = (k / 720) * TAU;
        const r = half * (band + 0.013 * Math.sin(a * 72 + side));
        if (k) ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r); else ctx.moveTo(Math.cos(a) * r, Math.sin(a) * r);
      }
      ctx.stroke();
    }
    for (let i = 0; i < 4; i++) this.gem(half * band, (i / 4) * TAU, half * 0.014, this.metal(1, 1));
    ctx.restore();
  }

  // ----- the scale: ticks every 20 cents, note names outside -----
  drawDial() {
    const { ctx, half } = this;
    const rTick = half * 0.862, rName = half * 0.915;
    const active = this.mode === 'live' && this.midi != null ? ((Math.round(this.midi) % 12) + 12) % 12 : -1;
    const cents = this.midi != null ? (this.midi - Math.round(this.midi)) * 100 : 0;
    const centered = Math.abs(cents) <= 20;

    const tick = this.metal(1);
    for (let i = 0; i < 60; i++) {
      const a = (i / 60) * TAU - Math.PI / 2;
      const major = i % 5 === 0;
      const len = half * (major ? 0.034 : 0.015);
      ctx.strokeStyle = tick;
      ctx.globalAlpha = major ? 1 : 0.55;
      ctx.lineWidth = major ? 1.6 : 0.9;
      ctx.beginPath();
      ctx.moveTo(Math.cos(a) * rTick, Math.sin(a) * rTick);
      ctx.lineTo(Math.cos(a) * (rTick - len), Math.sin(a) * (rTick - len));
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    for (let pc = 0; pc < 12; pc++) {
      const a = pitchAngle(pc);
      const on = pc === active;
      const sharp = isSharpKey(pc);
      const size = Math.max(11, half * (sharp ? 0.042 : 0.058));
      ctx.font = `${on ? 750 : 600} ${on ? size * 1.3 : size}px ${FONT}`;
      ctx.fillStyle = on ? `rgb(${centered ? C.voice : C.off})` : `rgba(${sharp ? C.ink : C.light},${sharp ? 0.55 : 0.95})`;
      if (C.daylight && !on) ctx.fillStyle = `rgba(${sharp ? C.ink : C.deep},${sharp ? 0.6 : 1})`;
      ctx.fillText(NOTE_NAMES[pc], Math.cos(a) * rName, Math.sin(a) * rName + size * 0.08);
    }
    if (active >= 0) {
      // the half-semitone window around the note you're on
      const a = pitchAngle(active), w = (0.5 / 12) * TAU;
      ctx.strokeStyle = `rgba(${centered ? C.voice : C.off},0.95)`;
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.arc(0, 0, half * 0.972, a - w, a + w);
      ctx.stroke();
    }
  }

  // ----- resonance rings: a wave packet travels around each one, like a note ringing in metal -----
  drawRings() {
    const { ctx, half, t } = this;
    const live = this.mode === 'live';
    const energy = live ? 0.15 + this.level * 1.6 : 0.75 + this.excite * 1.1;
    const count = live ? 3 : 5;
    const STEPS = 360;
    ctx.globalCompositeOperation = C.blend;
    for (let i = 0; i < count; i++) {
      const f = i / (count - 1);
      const base = half * (0.43 + f * 0.3);
      const dir = i % 2 ? -1 : 1;
      const head = dir * t * (0.42 - f * 0.2) + i * 2.1;   // where the packet is
      const waves = 34 + i * 7;
      const amp = half * 0.05 * energy * (1 - f * 0.3);
      const glow = (live ? 0.5 - f * 0.2 : 0.9 - f * 0.42) * (0.9 + this.excite * 0.4);
      // two mirrored strands form the lens shape of a standing wave
      for (const side of [1, -1]) {
        ctx.beginPath();
        for (let k = 0; k <= STEPS; k++) {
          const a = (k / STEPS) * TAU;
          const d = Math.abs((((a - head) % TAU) + TAU * 1.5) % TAU - Math.PI); // angle from the packet, 0..pi
          const env = Math.exp(-(d * d) / 0.34);
          const r = base + side * Math.sin(a * waves * 0.5 - dir * t * 3.2) * amp * env;
          if (k) ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r); else ctx.moveTo(Math.cos(a) * r, Math.sin(a) * r);
        }
        ctx.strokeStyle = this.metal(side === 1 ? glow : glow * 0.5, i * 1.3);
        ctx.lineWidth = side === 1 ? 1.4 : 0.9;
        ctx.stroke();
      }
      if (!live) this.gem(base, head + dir * 0.95, half * 0.0085 + 0.6, `rgba(${C.daylight ? C.deep : C.light},${1 - f * 0.35})`);
    }
    ctx.globalCompositeOperation = 'source-over';
  }

  // ----- fine rays around the core: a circular waveform -----
  drawCorona() {
    const { ctx, half, t } = this;
    const r0 = half * 0.325, n = 180;
    const live = this.mode === 'live';
    const power = live ? 0.12 + this.level * 1.25 : 0.42 + this.excite * 0.45;
    ctx.globalCompositeOperation = C.blend;
    ctx.strokeStyle = this.metal(0.9, 3);
    ctx.lineWidth = Math.max(0.9, half * 0.0034);
    ctx.beginPath();
    for (let i = 0; i < n; i++) {
      const a = (i / n) * TAU;
      const v = Math.abs(Math.sin(a * 5 + t * 0.7) * Math.sin(a * 13 - t * 1.1) + 0.5 * Math.sin(a * 29 + t * 1.9));
      const len = half * (0.008 + 0.062 * power * v);
      ctx.moveTo(Math.cos(a) * r0, Math.sin(a) * r0);
      ctx.lineTo(Math.cos(a) * (r0 + len), Math.sin(a) * (r0 + len));
    }
    ctx.stroke();
    ctx.globalCompositeOperation = 'source-over';
    this.circle(half * 0.315, 1, this.metal(0.9));
  }

  // ----- your voice, leaving the core -----
  drawVoice() {
    const { ctx, half } = this;
    const now = performance.now() / 1000;
    while (this.trail.length && now - this.trail[0].born > TRAIL_SECONDS) this.trail.shift();
    const r0 = half * 0.34, r1 = half * 0.78;
    const at = (p) => {
      const age = (now - p.born) / TRAIL_SECONDS;
      const a = pitchAngle(p.midi), r = r0 + (r1 - r0) * age;
      return { x: Math.cos(a) * r, y: Math.sin(a) * r, age };
    };
    ctx.globalCompositeOperation = C.blend;
    ctx.lineCap = 'butt';
    let prev = null;
    for (const p of this.trail) {
      if (p.midi == null) { prev = null; continue; }
      const q = at(p);
      if (prev && Math.abs(prev.midi - p.midi) < 2.5 && p.born - prev.born < 0.15) {
        const ok = Math.abs(p.midi - Math.round(p.midi)) * 100 <= 25;
        const fade = Math.pow(1 - q.age, 1.2);
        const body = half * (0.009 + 0.013 * p.level);
        for (const [width, alpha, rgb] of [[body * 6, 0.05, ok ? C.gold : C.off], [body, 0.9, ok ? C.voice : C.off]]) {
          ctx.strokeStyle = `rgba(${rgb},${alpha * fade})`;
          ctx.lineWidth = width * (0.45 + 0.55 * fade);
          ctx.beginPath();
          ctx.moveTo(prev.x, prev.y);
          ctx.lineTo(q.x, q.y);
          ctx.stroke();
        }
      }
      prev = { ...q, midi: p.midi, born: p.born };
    }
    if (this.midi != null) {
      const a = pitchAngle(this.midi), rd = half * 0.862;
      const x = Math.cos(a), y = Math.sin(a);
      // the needle: a thread of light from the core to the note
      const thread = ctx.createLinearGradient(x * r0, y * r0, x * rd, y * rd);
      thread.addColorStop(0, `rgba(${C.voice},0.9)`);
      thread.addColorStop(1, `rgba(${C.gold},0.35)`);
      ctx.strokeStyle = thread;
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.moveTo(x * r0, y * r0);
      ctx.lineTo(x * rd, y * rd);
      ctx.stroke();
      const g = ctx.createRadialGradient(x * rd, y * rd, 0, x * rd, y * rd, half * 0.11);
      g.addColorStop(0, `rgba(${C.voice},1)`);
      g.addColorStop(0.2, `rgba(${C.light},0.55)`);
      g.addColorStop(1, `rgba(${C.gold},0)`);
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.arc(x * rd, y * rd, half * 0.11, 0, TAU);
      ctx.fill();
    }
    ctx.globalCompositeOperation = 'source-over';
  }

  // ----- a finished take -----
  drawPrint() {
    const { ctx, half, print } = this;
    if (!print) return;
    const raw = calm() ? 1 : Math.min(1, (performance.now() - this.printStart) / 1700);
    const reveal = 1 - Math.pow(1 - raw, 3);
    const gap = 0.02; // small opening at the top where the take starts and ends
    const angle = (a) => (gap / 2 + a * (1 - gap)) * TAU - Math.PI / 2;
    const radius = (h) => half * (0.5 + h * 0.34);

    this.circle(half * 0.44, 1, this.metal(0.9));
    ctx.lineCap = 'butt';
    const gold = this.metal(1);
    for (const n of print.arcs) {
      if (n.a0 > reveal) continue;
      const a0 = angle(n.a0), a1 = Math.max(a0 + 0.006, angle(Math.min(n.a1, reveal)));
      const missed = n.verdict === 'missed';
      const hit = n.verdict === 'hit';
      ctx.strokeStyle = missed ? `rgba(${C.ink},0.4)` : hit ? gold : `rgba(${C.off},0.95)`;
      ctx.lineWidth = missed ? 1 : Math.max(2.5, half * 0.024);
      ctx.beginPath();
      ctx.arc(0, 0, radius(n.h), a0, a1);
      ctx.stroke();
    }
    ctx.globalCompositeOperation = C.blend;
    ctx.lineJoin = 'round';
    ctx.strokeStyle = `rgba(${C.voice},0.8)`;
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    let pen = false, last = 0;
    for (const p of print.points) {
      if (!p || p.a > reveal) { pen = false; continue; }
      const a = angle(p.a), r = radius(p.h);
      if (pen && Math.abs(p.h - last) < 0.35) ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r);
      else ctx.moveTo(Math.cos(a) * r, Math.sin(a) * r);
      pen = true;
      last = p.h;
    }
    ctx.stroke();
    if (this.playhead != null) {
      const a = angle(Math.max(0, Math.min(1, print.turn(this.playhead))));
      const g = ctx.createLinearGradient(Math.cos(a) * half * 0.44, Math.sin(a) * half * 0.44, Math.cos(a) * half * 0.92, Math.sin(a) * half * 0.92);
      g.addColorStop(0, `rgba(${C.voice},0.2)`);
      g.addColorStop(1, `rgba(${C.voice},1)`);
      ctx.strokeStyle = g;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(Math.cos(a) * half * 0.44, Math.sin(a) * half * 0.44);
      ctx.lineTo(Math.cos(a) * half * 0.92, Math.sin(a) * half * 0.92);
      ctx.stroke();
      this.gem(half * 0.92, a, half * 0.016, `rgb(${C.voice})`);
    }
    ctx.globalCompositeOperation = 'source-over';
  }
}
