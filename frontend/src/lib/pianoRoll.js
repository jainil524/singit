import { isSharpKey, midiToName, formatTime } from './music';
import { C } from './themes';

/**
 * Draws a piano-roll: semitone rows, reference note bars, user pitch line(s), playhead.
 *
 * draw({
 *   t0, t1,                 // visible time window (seconds)
 *   low, high,              // visible MIDI range
 *   notes: [{start, end, midi, verdict?}],
 *   series: [{ times: number[], midis: (number|null)[], color, width, colorFn? }],
 *   now,                    // playhead time (optional)
 * })
 */
export class PianoRoll {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
  }

  resize() {
    const dpr = window.devicePixelRatio || 1;
    const rect = this.canvas.getBoundingClientRect();
    const w = Math.max(1, Math.round(rect.width * dpr));
    const h = Math.max(1, Math.round(rect.height * dpr));
    if (this.canvas.width !== w || this.canvas.height !== h) {
      this.canvas.width = w;
      this.canvas.height = h;
    }
    this.dpr = dpr;
    this.w = rect.width;
    this.h = rect.height;
  }

  colors() {
    const ink = (o) => `rgba(${C.ink},${o})`;
    return {
      rowSharp: `rgba(${C.gold},0.045)`, line: `rgba(${C.gold},0.2)`, label: ink(0.72),
      noteBorder: `rgb(${C.gold})`, hit: `rgb(${C.gold})`, flat: `rgb(${C.off})`, sharp: `rgb(${C.off})`, missed: ink(0.5),
      user: `rgb(${C.voice})`, playhead: `rgb(${C.daylight ? C.deep : C.light})`,
    };
  }

  draw({ t0, t1, low, high, notes = [], series = [], now = null }) {
    this.resize();
    const { ctx, w, h, dpr } = this;
    const colors = this.colors();
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    const labelW = 34;
    const plotW = w - labelW;
    const span = Math.max(0.001, t1 - t0);
    const rows = Math.max(1, high - low + 1);
    const rowH = h / rows;
    const x = (t) => labelW + ((t - t0) / span) * plotW;
    const y = (m) => h - ((m - low + 0.5) / rows) * h;

    // rows + labels
    ctx.font = '500 13px "Anek Latin Variable", sans-serif';
    ctx.textBaseline = 'middle';
    for (let m = low; m <= high; m++) {
      const top = y(m) - rowH / 2;
      if (isSharpKey(m)) {
        ctx.fillStyle = colors.rowSharp;
        ctx.fillRect(labelW, top, plotW, rowH);
      }
      if (m % 12 === 0) {
        ctx.fillStyle = colors.line;
        ctx.fillRect(labelW, top + rowH - 1, plotW, 1);
      }
      if (!isSharpKey(m) && (rowH >= 13 || m % 12 === 0)) {
        ctx.fillStyle = colors.label;
        ctx.fillText(midiToName(m), 4, y(m));
      }
    }

    // time grid
    const step = span > 40 ? 10 : span > 15 ? 5 : span > 6 ? 2 : 1;
    ctx.fillStyle = colors.line;
    for (let t = Math.ceil(t0 / step) * step; t <= t1; t += step) {
      ctx.fillRect(x(t), 0, 1, h);
    }
    ctx.fillStyle = colors.label;
    ctx.font = '500 13px "Anek Latin Variable", sans-serif';
    ctx.textBaseline = 'bottom';
    for (let t = Math.ceil(t0 / step) * step; t <= t1; t += step) {
      if (t >= 0) ctx.fillText(formatTime(t), x(t) + 3, h - 2);
    }

    // reference notes
    for (const n of notes) {
      if (n.end < t0 || n.start > t1) continue;
      const nx = x(n.start);
      const nw = Math.max(2, x(n.end) - nx);
      const ny = y(n.midi) - rowH * 0.42;
      const nh = Math.max(3, rowH * 0.84);
      const c = n.verdict ? colors[n.verdict] || colors.noteBorder : colors.noteBorder;
      ctx.globalAlpha = n.verdict === 'missed' ? 0 : n.verdict ? 0.5 : 0.35;
      ctx.fillStyle = c;
      cutRect(ctx, nx, ny, nw, nh, Math.min(4, nh / 3, nw / 3));
      ctx.fill();
      ctx.globalAlpha = 1;
      ctx.strokeStyle = c;
      ctx.lineWidth = 1;
      ctx.stroke();
      // note name on the bar when there's room
      if (!series.length && nw >= 28 && nh >= 10) {
        ctx.fillStyle = `rgba(${C.ink},0.95)`;
        ctx.font = `600 ${Math.min(12, Math.max(9, nh * 0.75))}px "Anek Latin Variable", sans-serif`;
        ctx.textBaseline = 'middle';
        ctx.save();
        ctx.beginPath();
        ctx.rect(nx, ny, nw, nh);
        ctx.clip();
        ctx.fillText(midiToName(n.midi), nx + 4, ny + nh / 2 + 0.5);
        ctx.restore();
      }
    }

    // user lines
    for (const s of series) {
      ctx.lineWidth = s.width || 2.5;
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      let prev = null;
      let first = 0, last = s.times.length;
      while (first < last) {
        const mid = (first + last) >> 1;
        if (s.times[mid] < t0 - 0.1) first = mid + 1; else last = mid;
      }
      for (let i = first; i < s.times.length && s.times[i] <= t1 + 0.1; i++) {
        const t = s.times[i];
        const m = s.midis[i];
        if (t < t0 - 0.1 || t > t1 + 0.1 || m == null || isNaN(m)) { prev = null; continue; }
        const px = x(t), py = y(m);
        if (prev && t - prev.t < 0.12 && Math.abs(m - prev.m) < 3) {
          ctx.strokeStyle = s.colorFn ? s.colorFn(t, m) : s.color || colors.user;
          ctx.beginPath();
          ctx.moveTo(prev.px, prev.py);
          ctx.lineTo(px, py);
          ctx.stroke();
        } else {
          ctx.fillStyle = s.colorFn ? s.colorFn(t, m) : s.color || colors.user;
          ctx.beginPath();
          ctx.arc(px, py, (s.width || 2.5) / 2, 0, Math.PI * 2);
          ctx.fill();
        }
        prev = { t, m, px, py };
      }
    }

    if (now != null && now >= t0 && now <= t1) {
      ctx.fillStyle = colors.playhead;
      ctx.globalAlpha = 0.7;
      ctx.fillRect(x(now) - 1, 0, 2, h);
      ctx.globalAlpha = 1;
    }
  }
}

function cutRect(ctx, x, y, w, h, c) {
  ctx.beginPath();
  ctx.moveTo(x + c, y);
  ctx.lineTo(x + w, y);
  ctx.lineTo(x + w, y + h - c);
  ctx.lineTo(x + w - c, y + h);
  ctx.lineTo(x, y + h);
  ctx.lineTo(x, y + c);
  ctx.closePath();
}

/** Visible MIDI range covering the given pitches with padding. */
export function rangeFor(midis, pad = 3, minSpan = 14) {
  const vals = midis.filter((m) => m != null && !isNaN(m));
  if (!vals.length) return { low: 48, high: 72 };
  vals.sort((a, b) => a - b);
  let low = Math.floor(vals[Math.floor(vals.length * 0.01)]) - pad;
  let high = Math.ceil(vals[Math.floor(vals.length * 0.99)]) + pad;
  while (high - low < minSpan) { low--; high++; }
  return { low, high };
}
