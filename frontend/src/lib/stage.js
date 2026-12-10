import { midiToName, isSharpKey } from './music';
import { C } from './themes';
import { calm } from './prefs';
import { keyStyle, drawTrail, Bursts, glow } from './keys';

const FONT = '"Anek Latin Variable", sans-serif';
const AHEAD = 4.5;         // seconds of song visible after now
const MIN_SPAN = 13;       // semitones always visible
const MAX_SPAN = 30;       // wider songs pin their rare outer notes to the edge
const HOLD = 0.45;         // share of a note that must be on pitch to count as held

/** First index whose value is >= t in a sorted array. */
function lowerBound(arr, t, key = (x) => x) {
  let lo = 0, hi = arr.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (key(arr[mid]) < t) lo = mid + 1; else hi = mid;
  }
  return lo;
}

/** The rows to show for a set of notes. Chosen once: the field never moves while you sing. */
export function rangeOf(notes) {
  const ms = notes.map((n) => n.midi).sort((a, b) => a - b);
  if (!ms.length) return { low: 55, high: 67 };
  let low = Math.floor(ms[Math.floor(ms.length * 0.02)]) - 2;
  let high = Math.ceil(ms[Math.ceil(ms.length * 0.98) - 1]) + 2;
  if (high - low > MAX_SPAN) {
    const mid = Math.round(ms[ms.length >> 1]);
    low = Math.max(low, mid - MAX_SPAN / 2);
    high = low + MAX_SPAN;
  }
  while (high - low < MIN_SPAN) { low--; high++; }
  return { low, high };
}

/**
 * The sing-along view. A keyboard stands at the left. The singer's notes travel toward it along their rows; the line of
 * now stands a little in front of it, and your voice is the light on that line.
 */
export class Stage {
  /** notes: the singer's notes, already in the chosen key. tolerance: semitones that still count (as in the score). */
  constructor(canvas, notes, tolerance, { style = 'gilded', from = 0, to = Infinity } = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.notes = notes;
    this.tolerance = tolerance;
    this.range = rangeOf(notes.filter((n) => n.end > from && n.start < to));
    this.bursts = new Bursts();
    this.setStyle(style);
    this.reset(from);
  }

  setStyle(id) {
    this.style = keyStyle(id);
    this.styleId = id;
    this.reduced = calm() || !!this.style.calm;
  }

  reset(from = 0) {
    this.trail = [];            // {t, midi, on, free}
    this.lit = new Map();       // note index -> [[t0, t1], ...] parts sung on pitch
    this.done = new Set();      // notes held long enough
    this.missed = new Set();
    this.bursts.clear();
    this.streak = 0;
    this.cursor = lowerBound(this.notes, from, (n) => n.start);
    this.orbY = null;
    this.keyLight = new Map();  // midi -> brightness, fades out
    this.lastT = null;
    this.lastReal = performance.now();
    this.level = 0;
  }

  noteAt(t) {
    const i = lowerBound(this.notes, t, (n) => n.end);
    const n = this.notes[i];
    return n && n.start <= t ? i : -1;
  }

  /** Advance to song time t with your current pitch (already in the singer's octave and key), then draw. */
  frame(t, midi, level) {
    const real = performance.now();
    const dt = Math.min(0.1, (real - this.lastReal) / 1000);
    this.lastReal = real;
    this.level += ((midi == null ? 0 : Math.min(1, Math.sqrt(level || 0) * 2.2)) - this.level) * (midi == null ? 0.1 : 0.4);
    const i = this.noteAt(t);
    const note = i >= 0 ? this.notes[i] : null;
    const on = !!(note && midi != null && Math.abs(midi - note.midi) <= this.tolerance);

    this.trail.push({ t, midi, on, free: !note });
    if (on && this.lastT != null && t > this.lastT) {
      let parts = this.lit.get(i);
      if (!parts) this.lit.set(i, (parts = []));
      const last = parts[parts.length - 1];
      if (last && this.lastT - last[1] < 0.06) last[1] = t;
      else parts.push([Math.max(note.start, this.lastT), t]);
      if (!this.done.has(i) && sungShare(parts, note) >= HOLD) {
        this.done.add(i);
        this.events.push({ kind: 'done', i });
      }
    }
    this.settleNotes(t);
    this.lastT = t;
    this.draw(t, midi, note, i, on, dt);
  }

  /** When a note has passed, decide whether it was held on pitch. Drives the streak. */
  settleNotes(t) {
    while (this.cursor < this.notes.length && this.notes[this.cursor].end < t - 0.12) {
      if (this.done.has(this.cursor)) {
        this.streak++;
        if (this.streak % 10 === 0) this.events.push({ kind: 'big', i: this.cursor });
      } else {
        this.missed.add(this.cursor);
        this.streak = 0;
      }
      this.cursor++;
    }
  }

  get events() { return this._events || (this._events = []); }

  layout(w, h) {
    const keyW = Math.round(Math.max(48, Math.min(86, w * 0.058)));
    const nowX = keyW + Math.round((w - keyW) * 0.2);
    const pps = (w - nowX) / AHEAD;
    const { low, high } = this.range;
    const rowH = h / (high - low + 1);
    return { keyW, nowX, pps, rowH, low, high };
  }

  draw(t, midi, note, noteIndex, on, dt) {
    const { ctx, canvas, style } = this;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    const L = this.layout(w, h);
    const { keyW, nowX, pps, rowH, low, high } = L;
    const clock = performance.now() / 1000;
    const x = (s) => nowX + (s - t) * pps;
    const row = (m) => Math.max(low, Math.min(high, Math.round(m)));
    const y = (m) => h - (Math.max(low - 0.45, Math.min(high + 0.45, m)) - low + 0.5) * rowH;

    // the field: rows like the keys they belong to, octave lines, and the lane of the note to sing
    for (let m = low; m <= high; m++) {
      const top = y(m) - rowH / 2;
      if (isSharpKey(m)) { ctx.fillStyle = 'rgba(0,0,0,0.16)'; ctx.fillRect(keyW, top, w - keyW, rowH); }
      if (m % 12 === 0) { ctx.fillStyle = `rgba(${C.gold},0.16)`; ctx.fillRect(keyW, top + rowH - 1, w - keyW, 1); }
    }
    if (note) {
      const lane = ctx.createLinearGradient(keyW, 0, w, 0);
      lane.addColorStop(0, `rgba(${C.gold},0.2)`);
      lane.addColorStop(0.35, `rgba(${C.gold},0.07)`);
      lane.addColorStop(1, `rgba(${C.gold},0)`);
      ctx.fillStyle = lane;
      ctx.fillRect(keyW, y(note.midi) - rowH / 2, w - keyW, rowH);
    }

    // the singer's notes
    const barH = Math.max(8, Math.min(28, rowH * 0.8));
    const t0 = t - (nowX - keyW) / pps, t1 = t + AHEAD;
    const first = lowerBound(this.notes, t0, (n) => n.end);
    ctx.save();
    ctx.beginPath();
    ctx.rect(keyW, 0, w - keyW, h);
    ctx.clip();
    for (let i = first; i < this.notes.length && this.notes[i].start < t1; i++) {
      const n = this.notes[i];
      const nx = x(n.start), nw = Math.max(5, x(n.end) - nx - 2);
      const parts = this.lit.get(i) || [];
      const state = n.end < t ? 'past' : i === noteIndex ? 'now' : 'coming';
      const lit = parts.map(([a, b]) => [x(a), x(b)]);
      style.note(ctx, {
        x: nx, y: y(n.midi) - barH / 2, w: nw, h: barH, state, lit, seed: i,
        filling: i === noteIndex && on && parts.length > 0, done: this.done.has(i), missed: this.missed.has(i),
        level: i === noteIndex ? this.level : 0, name: midiToName(n.midi),
      }, clock);
      if (n.midi < low - 0.5 || n.midi > high + 0.5) edgeMark(ctx, nx, y(n.midi), n.midi > high);
    }

    // the line of now
    const line = ctx.createLinearGradient(0, 0, 0, h);
    line.addColorStop(0, `rgba(${C.ink},0)`);
    line.addColorStop(0.5, `rgba(${C.ink},0.6)`);
    line.addColorStop(1, `rgba(${C.ink},0)`);
    ctx.fillStyle = line;
    ctx.fillRect(nowX - 0.5, 0, 1, h);

    // your voice so far
    ctx.globalCompositeOperation = C.blend;
    const segs = [];
    const start = lowerBound(this.trail, t0, (p) => p.t);
    let prev = null;
    for (let i = start; i < this.trail.length; i++) {
      const p = this.trail[i];
      if (p.midi == null) { prev = null; continue; }
      if (prev && p.t - prev.t < 0.12 && Math.abs(p.midi - prev.midi) < 3) {
        const age = (t - p.t) / Math.max(0.1, t - t0);
        segs.push({ x0: x(prev.t), y0: y(prev.midi), x1: x(p.t), y1: y(p.midi), good: p.on || p.free, alpha: (1 - age * 0.8) * (p.free ? 0.5 : 1) });
      }
      prev = p;
    }
    drawTrail(ctx, style, segs, this.reduced);
    if (start > 2000) this.trail.splice(0, start);

    // moments: a held note, a finished note, a milestone
    if (!this.reduced) {
      for (const e of this.events) {
        const n = this.notes[e.i];
        const at = [Math.min(nowX, x(n.end)), y(n.midi)];
        if (e.kind === 'done') this.bursts.add(style.bursts.done, ...at, { size: 1 });
        if (e.kind === 'big') {
          this.bursts.add(style.bursts.big, ...at, { size: 2.6 });
          this.flash = 1;
        }
      }
      if (on && style.bursts.hold && Math.random() < 0.7) this.bursts.add(style.bursts.hold, nowX, this.orbY == null ? y(midi) : this.orbY);
    }
    this.events.length = 0;
    this.bursts.draw(ctx, dt);

    // you
    if (midi != null) {
      const ty = y(midi);
      this.orbY = this.orbY == null ? ty : this.orbY + (ty - this.orbY) * 0.45;
      const oy = this.orbY;
      if (note && !on) {
        // how far, and which way, to the note
        ctx.setLineDash([3, 5]);
        ctx.strokeStyle = `rgba(${C.off},0.9)`;
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(nowX, oy);
        ctx.lineTo(nowX, y(note.midi));
        ctx.stroke();
        ctx.setLineDash([]);
      }
      style.orb(ctx, nowX, oy, 18 + this.level * 20 + (on ? 6 : 0), on || !note ? C.light : C.off, clock);
    } else this.orbY = null;
    ctx.globalCompositeOperation = 'source-over';
    ctx.restore();

    // the keyboard
    this.drawKeys(L, h, note, midi, on, dt, clock, y);
  }

  drawKeys({ keyW, rowH, low, high }, h, note, midi, on, dt, clock, y) {
    const { ctx, style } = this;
    const next = this.notes[note ? this.notes.indexOf(note) + 1 : this.cursor];
    const target = note ? row(note.midi) : null;
    const sungRow = midi == null ? null : Math.max(low, Math.min(high, Math.round(midi)));
    function row(m) { return Math.max(low, Math.min(high, Math.round(m))); }
    // keys light at once and fade gently
    for (const [m, v] of this.keyLight) this.keyLight.set(m, Math.max(0, v - dt * 4));
    if (target != null) this.keyLight.set(target, 1);
    ctx.fillStyle = `rgba(${C.bg},0.92)`;
    ctx.fillRect(0, 0, keyW, h);
    for (let m = low; m <= high; m++) {
      const top = y(m) - rowH / 2;
      // as on a piano, the white key runs on under the shorter black one
      if (isSharpKey(m)) style.key(ctx, { x: 0, y: top, w: keyW - 2, h: rowH, black: false, target: 0, next: false, sung: 0 }, clock);
      style.key(ctx, {
        x: 0, y: top, w: keyW - 2, h: rowH, black: isSharpKey(m), target: this.keyLight.get(m) || 0,
        next: !!(next && row(next.midi) === m && m !== target), sung: m === sungRow ? Math.max(0.35, this.level) : 0, on,
      }, clock);
    }
    // names on every C and on the key to sing
    ctx.textBaseline = 'middle';
    ctx.textAlign = 'right';
    for (let m = low; m <= high; m++) {
      if (m % 12 !== 0 && m !== target) continue;
      const size = Math.max(10, Math.min(14, rowH * 0.75));
      ctx.font = `${m === target ? 700 : 500} ${size}px ${FONT}`;
      ctx.fillStyle = m === target ? `rgb(${C.daylight ? C.voice : '30,20,6'})` : `rgba(${C.ink},0.7)`;
      if (rowH >= 9) ctx.fillText(midiToName(m), keyW - 7, y(m) + 1);
    }
    // where your voice sits on the keys, to the cent
    if (midi != null) {
      const yy = y(midi);
      ctx.fillStyle = `rgb(${on || !note ? C.voice : C.off})`;
      ctx.beginPath();
      ctx.moveTo(keyW + 1, yy); ctx.lineTo(keyW - 7, yy - 5); ctx.lineTo(keyW - 7, yy + 5); ctx.closePath();
      ctx.fill();
    }
    // the rail the keys sit in
    const rail = ctx.createLinearGradient(0, 0, 0, h);
    rail.addColorStop(0, `rgba(${C.light},0.2)`);
    rail.addColorStop(0.5, `rgba(${C.gold},0.85)`);
    rail.addColorStop(1, `rgba(${C.light},0.2)`);
    ctx.fillStyle = rail;
    ctx.fillRect(keyW - 2, 0, 2, h);
    if (this.flash > 0) {
      glow(ctx, keyW, target != null ? y(target) : h / 2, 140, C.gold, this.flash * 0.6);
      this.flash = Math.max(0, this.flash - dt * 1.5);
    }
  }
}

function sungShare(parts, n) {
  return parts.reduce((s, [a, b]) => s + (b - a), 0) / Math.max(0.05, n.end - n.start);
}

function edgeMark(ctx, x, y, up) {
  ctx.fillStyle = `rgba(${C.light},0.9)`;
  ctx.beginPath();
  ctx.moveTo(x + 4, y + (up ? -6 : 6));
  ctx.lineTo(x + 10, y);
  ctx.lineTo(x - 2, y);
  ctx.closePath();
  ctx.fill();
}
