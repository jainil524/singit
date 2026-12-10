import { midiToName, isSharpKey } from './music';
import { C } from './themes';
import { calm } from './prefs';
import { keyStyle, drawTrail, Bursts, glow } from './keys';

const RISE = 70; // pixels per second your voice climbs away from the keys

/**
 * A row of keys with your voice rising from them. Used in freestyle and in the voice test.
 * The range is fixed when it starts, so a key never moves while you sing.
 */
export class VoiceKeys {
  constructor(canvas, { low, high, style = 'gilded', profile = null, paint = false }) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    Object.assign(this, { low, high, profile, paint });
    this.setStyle(style);
    this.bursts = new Bursts();
    this.reset();
  }

  setStyle(id) {
    this.style = keyStyle(id);
    this.reduced = calm() || !!this.style.calm;
  }

  reset() {
    this.trail = [];             // {t, midi}
    this.reached = new Map();    // semitone -> seconds held there
    this.light = new Map();
    this.level = 0;
    this.lastReal = performance.now();
    this.heldSince = null;
    this.heldNote = null;
  }

  /** The lowest and highest notes held for a moment, or null. */
  span() {
    const held = [...this.reached].filter(([, s]) => s >= 0.25).map(([m]) => m);
    return held.length ? [Math.min(...held), Math.max(...held)] : null;
  }

  frame(t, midi, rms) {
    const real = performance.now();
    const dt = Math.min(0.1, (real - this.lastReal) / 1000);
    this.lastReal = real;
    this.level += ((midi == null ? 0 : Math.min(1, Math.sqrt(rms || 0) * 2.2)) - this.level) * (midi == null ? 0.1 : 0.4);
    this.trail.push({ t, midi });
    if (this.trail.length > 1500) this.trail.splice(0, 500);
    if (midi != null) {
      const m = Math.round(midi);
      this.reached.set(m, (this.reached.get(m) || 0) + dt);
      if (this.reached.get(m) - dt < 0.25 && this.reached.get(m) >= 0.25) this.fresh = m; // a new key in your range
      if (m !== this.heldNote) { this.heldNote = m; this.heldSince = t; }
    } else this.heldNote = null;
    this.draw(t, midi, dt);
  }

  draw(t, midi, dt = 0) {
    const { ctx, canvas, style, low, high } = this;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    const clock = performance.now() / 1000;
    const keyH = Math.round(Math.min(78, Math.max(46, h * 0.42)));
    const top = h - keyH;
    const colW = w / (high - low + 1);
    const x = (m) => (Math.max(low - 0.45, Math.min(high + 0.45, m)) - low + 0.5) * colW;
    const on = midi != null && Math.abs(midi - Math.round(midi)) <= 0.25;

    // the columns above the keys, and your range
    for (let m = low; m <= high; m++) {
      if (isSharpKey(m)) { ctx.fillStyle = 'rgba(0,0,0,0.12)'; ctx.fillRect(x(m) - colW / 2, 0, colW, top); }
      if (m % 12 === 0) { ctx.fillStyle = `rgba(${C.gold},0.14)`; ctx.fillRect(x(m) - colW / 2, 0, 1, top); }
    }
    if (this.profile) {
      const p = this.profile;
      const band = (a, b, alpha) => {
        const g = ctx.createLinearGradient(0, 0, 0, top);
        g.addColorStop(0, `rgba(${C.gold},0)`);
        g.addColorStop(1, `rgba(${C.gold},${alpha})`);
        ctx.fillStyle = g;
        ctx.fillRect(x(a) - colW / 2, 0, x(b) - x(a) + colW, top);
      };
      band(p.low, p.high, 0.06);
      band(p.comfy_low, p.comfy_high, 0.1);
    }

    // your voice rising from the keys
    ctx.globalCompositeOperation = C.blend;
    const segs = [];
    let prev = null;
    for (const p of this.trail) {
      const yy = top - (t - p.t) * RISE;
      if (yy < -10 || p.midi == null) { prev = null; continue; }
      if (prev && Math.abs(p.midi - prev.midi) < 3 && p.t - prev.t < 0.15) {
        const near = Math.abs(p.midi - Math.round(p.midi)) <= 0.25;
        segs.push({ x0: x(prev.midi), y0: prev.y, x1: x(p.midi), y1: yy, good: near, alpha: Math.max(0, yy / top) * 0.95 + 0.05 });
      }
      prev = { midi: p.midi, y: yy, t: p.t };
    }
    drawTrail(ctx, style, segs, this.reduced);
    if (!this.reduced && this.fresh != null && this.paint) {
      this.bursts.add(style.bursts.done || 'ring', x(this.fresh), top, { size: 1.2 });
    }
    this.fresh = null;
    if (!this.reduced && midi != null && on && style.bursts.hold && Math.random() < 0.5) this.bursts.add(style.bursts.hold, x(midi), top, { toward: 0 });
    this.bursts.draw(ctx, dt);
    if (midi != null) style.orb(ctx, x(midi), top - 2, 14 + this.level * 16, on ? C.light : C.off, clock);
    ctx.globalCompositeOperation = 'source-over';

    // the keys
    for (const [m, v] of this.light) this.light.set(m, Math.max(0, v - dt * 3.5));
    const sung = midi == null ? null : Math.round(midi);
    if (sung != null) this.light.set(sung, 1);
    ctx.fillStyle = `rgba(${C.bg},0.94)`;
    ctx.fillRect(0, top, w, keyH);
    ctx.save();
    ctx.translate(0, top);
    for (let m = low; m <= high; m++) {
      // keys are drawn standing: the style draws rows, so turn each one on its side
      ctx.save();
      ctx.translate(x(m) - colW / 2, keyH);
      ctx.rotate(-Math.PI / 2);
      const reached = this.paint && (this.reached.get(m) || 0) >= 0.25;
      const p = this.showRange && this.profile;
      const range = p && m >= Math.round(p.low) && m <= Math.round(p.high) ? (m >= Math.round(p.comfy_low) && m <= Math.round(p.comfy_high) ? 0.85 : 0.4) : 0;
      // as on a piano, the white key runs on under the shorter black one
      if (isSharpKey(m)) style.key(ctx, { x: 0, y: 0, w: keyH, h: colW - 1, black: false, target: 0, next: false, sung: 0 }, clock);
      style.key(ctx, {
        x: 0, y: 0, w: keyH, h: colW - 1, black: isSharpKey(m), target: range || (reached ? 0.55 : 0), next: false,
        sung: m === sung ? Math.max(0.4, this.level) : (this.light.get(m) || 0) * 0.6, on,
      }, clock);
      ctx.restore();
    }
    ctx.restore();
    ctx.fillStyle = `rgba(${C.gold},0.85)`;
    ctx.fillRect(0, top, w, 2);
    // names: every C, the note you sing, and the edges of what you reached
    ctx.textAlign = 'center';
    ctx.textBaseline = 'bottom';
    const span = this.showRange && this.profile ? [Math.round(this.profile.low), Math.round(this.profile.high)] : this.paint ? this.span() : null;
    for (let m = low; m <= high; m++) {
      const mark = m === sung || (span && (m === span[0] || m === span[1]));
      if (m % 12 !== 0 && !mark) continue;
      if (!mark && colW < 9) continue;
      ctx.font = `${mark ? 700 : 500} ${Math.max(10, Math.min(14, colW * 0.9))}px "Anek Latin Variable", sans-serif`;
      ctx.fillStyle = mark ? `rgb(${C.light})` : `rgba(${C.ink},0.65)`;
      ctx.fillText(midiToName(m), x(m), h - 4);
    }
    if (midi != null) {
      // the exact pitch, to the cent, on the key's edge
      glow(ctx, x(midi), top + 1, 18, on ? C.voice : C.off, 0.9);
      ctx.fillStyle = `rgb(${on ? C.voice : C.off})`;
      ctx.fillRect(x(midi) - 1, top - 6, 2, 10);
    }
  }
}

/** Keys to show for a voice: its range with room around it, never fewer than two octaves. */
export function keysFor(profile, width) {
  const wide = width >= 760;
  if (!profile) return wide ? { low: 40, high: 76 } : { low: 45, high: 69 };
  let low = Math.floor(profile.low) - 3, high = Math.ceil(profile.high) + 3;
  const min = wide ? 30 : 24;
  while (high - low < min) { low--; high++; }
  return { low, high };
}
