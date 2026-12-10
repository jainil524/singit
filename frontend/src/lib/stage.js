import { midiToName } from './music';
import { C } from './themes';
import { calm } from './prefs';

const FONT = '"Anek Latin Variable", sans-serif';

const SECONDS = 7;         // visible song time
const MIN_SPAN = 15;       // semitones always visible
const LEAD = 0.28;         // where "now" sits, as a fraction of the width

/** First index whose value is >= t in a sorted array. */
function lowerBound(arr, t, key = (x) => x) {
  let lo = 0, hi = arr.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (key(arr[mid]) < t) lo = mid + 1; else hi = mid;
  }
  return lo;
}

/** The sing-along view: the singer's notes flow toward you, your voice is the light at the line. */
export class Stage {
  /** tolerance: semitones from the singer that still count, the same limit the final score uses */
  constructor(canvas, notes, tolerance) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.notes = notes;
    this.tolerance = tolerance;
    this.reduced = calm();
    this.reset();
  }

  reset(from = 0) {
    this.trail = [];            // {t, midi, on}
    this.lit = new Map();       // note index -> [[t0, t1], ...] parts sung on pitch
    this.sparks = [];
    this.pulses = [];
    this.streak = 0;
    this.cursor = lowerBound(this.notes, from, (n) => n.start);
    this.orbY = null;
    this.range = null;
    this.lastT = null;
    this.lastReal = performance.now();
  }

  noteAt(t) {
    const i = lowerBound(this.notes, t, (n) => n.end);
    const n = this.notes[i];
    return n && n.start <= t ? i : -1;
  }

  /** The visible pitch range glides with the melody, so notes stay large even in songs with a wide range. */
  follow(t, dt) {
    let lo = Infinity, hi = -Infinity;
    for (let i = lowerBound(this.notes, t - 1.5, (n) => n.end); i < this.notes.length; i++) {
      const n = this.notes[i];
      if (n.start > t + SECONDS && lo < Infinity) break;
      lo = Math.min(lo, n.midi);
      hi = Math.max(hi, n.midi);
      if (n.start > t + SECONDS) break; // nothing on screen: aim for the next note
    }
    if (lo === Infinity) { if (this.range) return; lo = 55; hi = 67; }
    const grow = Math.max(0, MIN_SPAN - (hi - lo + 5)) / 2;
    const want = { low: lo - 2.5 - grow, high: hi + 2.5 + grow };
    if (!this.range) { this.range = want; return; }
    const k = 1 - Math.exp(-dt * 1.6);
    this.range.low += (want.low - this.range.low) * k;
    this.range.high += (want.high - this.range.high) * k;
  }

  /** Advance to song time t with your current pitch (already in the singer's octave), then draw. */
  frame(t, midi, level) {
    const real = performance.now();
    const dt = Math.min(0.1, (real - this.lastReal) / 1000);
    this.lastReal = real;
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
    }
    this.settleNotes(t);
    this.follow(t, dt);
    this.lastT = t;
    this.draw(t, midi, level, note, on, dt);
  }

  /** When a note has passed, decide whether it was held on pitch. Drives the streak. */
  settleNotes(t) {
    while (this.cursor < this.notes.length && this.notes[this.cursor].end < t - 0.12) {
      const n = this.notes[this.cursor];
      const sung = (this.lit.get(this.cursor) || []).reduce((s, [a, b]) => s + (b - a), 0);
      if (sung >= (n.end - n.start) * 0.45) {
        this.streak++;
        if (!this.reduced) this.pulses.push({ midi: n.midi, t: n.end, life: 1 });
      } else this.streak = 0;
      this.cursor++;
    }
  }

  draw(t, midi, level, note, on, dt) {
    const { ctx, canvas } = this;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    const t0 = t - SECONDS * LEAD, t1 = t0 + SECONDS;
    const { low, high } = this.range;
    const rowH = h / (high - low + 1);
    const x = (s) => ((s - t0) / SECONDS) * w;
    const y = (m) => h - (Math.max(low - 0.3, Math.min(high + 0.3, m)) - low + 0.5) * rowH;
    const nowX = w * LEAD;

    // octave lines, for orientation only
    ctx.font = `500 13px ${FONT}`;
    ctx.textBaseline = 'middle';
    ctx.textAlign = 'left';
    for (let m = Math.ceil(low / 12) * 12; m <= high; m += 12) {
      ctx.fillStyle = `rgba(${C.ink},0.12)`;
      ctx.fillRect(0, y(m), w, 1);
      ctx.fillStyle = `rgba(${C.ink},0.55)`;
      ctx.fillText(midiToName(m), 10, y(m) - 9);
    }

    // the singer's notes
    const barH = Math.max(9, Math.min(26, rowH * 0.82));
    const first = lowerBound(this.notes, t0, (n) => n.end);
    for (let i = first; i < this.notes.length && this.notes[i].start < t1; i++) {
      const n = this.notes[i];
      const nx = x(n.start), nw = Math.max(4, x(n.end) - nx - 1.5), ny = y(n.midi) - barH / 2;
      const past = n.end < t, current = note === n;
      bar(ctx, nx, ny, nw, barH);
      ctx.fillStyle = `rgba(${C.bg},0.8)`; // solid, whatever is behind
      ctx.fill();
      const body = ctx.createLinearGradient(0, ny, 0, ny + barH);
      const a = past ? 0.12 : current ? 0.62 : 0.4;
      body.addColorStop(0, `rgba(${C.light},${a})`);
      body.addColorStop(0.35, `rgba(${C.gold},${a * 0.75})`);
      body.addColorStop(1, `rgba(${C.deep},${a})`);
      ctx.fillStyle = body;
      ctx.fill();
      ctx.lineWidth = 1;
      ctx.strokeStyle = `rgba(${C.gold},${past ? 0.3 : current ? 1 : 0.7})`;
      ctx.stroke();
      const parts = this.lit.get(i);
      if (parts) {
        ctx.save();
        bar(ctx, nx, ny, nw, barH);
        ctx.clip();
        const lit = ctx.createLinearGradient(0, ny, 0, ny + barH);
        lit.addColorStop(0, '#fffdf4');
        lit.addColorStop(0.45, `rgb(${C.light})`);
        lit.addColorStop(1, `rgb(${C.gold})`);
        ctx.fillStyle = lit;
        for (const [a, b] of parts) ctx.fillRect(x(a), ny, x(b) - x(a), barH);
        ctx.restore();
      }
      if (nw > 34 && barH >= 13 && !parts && !past) {
        ctx.fillStyle = `rgba(${C.ink},0.95)`;
        ctx.font = `600 ${Math.min(14, barH * 0.8)}px ${FONT}`;
        ctx.fillText(midiToName(n.midi), nx + 8, ny + barH / 2 + 1.5);
      }
    }

    // the line of now
    const line = ctx.createLinearGradient(0, 0, 0, h);
    line.addColorStop(0, `rgba(${C.ink},0)`);
    line.addColorStop(0.5, `rgba(${C.ink},0.55)`);
    line.addColorStop(1, `rgba(${C.ink},0)`);
    ctx.fillStyle = line;
    ctx.fillRect(nowX - 0.5, 0, 1, h);

    // your voice so far
    ctx.globalCompositeOperation = 'lighter';
    ctx.lineCap = 'round';
    const start = lowerBound(this.trail, t0, (p) => p.t);
    let prev = null;
    for (let i = start; i < this.trail.length; i++) {
      const p = this.trail[i];
      if (p.midi == null) { prev = null; continue; }
      if (prev && p.t - prev.t < 0.12 && Math.abs(p.midi - prev.midi) < 3) {
        const age = (t - p.t) / (SECONDS * LEAD);
        const good = p.on || p.free;
        for (const [width, alpha, rgb] of [[13, 0.13, good ? C.gold : C.off], [3.4, 0.95, good ? C.voice : C.off]]) {
          ctx.strokeStyle = `rgba(${rgb},${alpha * (1 - age * 0.75) * (p.free ? 0.5 : 1)})`;
          ctx.lineWidth = width;
          ctx.beginPath();
          ctx.moveTo(x(prev.t), y(prev.midi));
          ctx.lineTo(x(p.t), y(p.midi));
          ctx.stroke();
        }
      }
      prev = p;
    }
    if (start > 2000) this.trail.splice(0, start);

    // a ring opens where a note was held
    for (const p of this.pulses) {
      p.life -= dt * 1.8;
      if (p.life <= 0) continue;
      ctx.strokeStyle = `rgba(${C.gold},${p.life * 0.8})`;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.arc(x(p.t), y(p.midi), 6 + (1 - p.life) * 34, 0, Math.PI * 2);
      ctx.stroke();
    }
    this.pulses = this.pulses.filter((p) => p.life > 0);

    // you
    if (midi != null) {
      const ty = y(midi);
      this.orbY = this.orbY == null ? ty : this.orbY + (ty - this.orbY) * 0.45;
      const oy = this.orbY;
      const rgb = on || !note ? C.light : C.off;
      if (note && !on) {
        // how far, and which way, to the note
        const ny = y(note.midi);
        ctx.setLineDash([3, 5]);
        ctx.strokeStyle = `rgba(${C.off},0.9)`;
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(nowX, oy);
        ctx.lineTo(nowX, ny);
        ctx.stroke();
        ctx.setLineDash([]);
      }
      const size = 20 + Math.min(1, level * 4) * 22 + (on ? 8 : 0);
      const g = ctx.createRadialGradient(nowX, oy, 0, nowX, oy, size);
      g.addColorStop(0, `rgba(${C.ink},1)`);
      g.addColorStop(0.16, `rgba(${rgb},0.95)`);
      g.addColorStop(0.4, `rgba(${rgb},0.28)`);
      g.addColorStop(1, `rgba(${rgb},0)`);
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.arc(nowX, oy, size, 0, Math.PI * 2);
      ctx.fill();
      if (on && !this.reduced && this.sparks.length < 140) {
        for (let k = 0; k < 2; k++) {
          this.sparks.push({
            x: nowX, y: oy, vx: -60 - Math.random() * 190, vy: (Math.random() - 0.5) * 150,
            life: 1, rate: 1.1 + Math.random() * 1.4, rgb: Math.random() < 0.6 ? C.gold : C.light, size: 1 + Math.random() * 1.8,
          });
        }
      }
    } else this.orbY = null;

    for (const s of this.sparks) {
      s.life -= dt * s.rate;
      s.x += s.vx * dt;
      s.y += s.vy * dt;
      s.vy *= 0.97;
      if (s.life <= 0) continue;
      ctx.fillStyle = `rgba(${s.rgb},${s.life})`;
      ctx.fillRect(s.x, s.y, s.size, s.size);
    }
    this.sparks = this.sparks.filter((s) => s.life > 0);
    ctx.globalCompositeOperation = 'source-over';
  }
}

/** A note bar with its leading and trailing corners cut. */
function bar(ctx, x, y, w, h) {
  const c = Math.min(5, w / 3, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + c, y);
  ctx.lineTo(x + w, y);
  ctx.lineTo(x + w, y + h - c);
  ctx.lineTo(x + w - c, y + h);
  ctx.lineTo(x, y + h);
  ctx.lineTo(x, y + c);
  ctx.closePath();
}
