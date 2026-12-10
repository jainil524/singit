import { C } from './themes';

/**
 * Key styles: how notes, keys, your voice and the bursts look. Only looks: where things are and whether a note was hit
 * is decided elsewhere (stage.js, voiceKeys.js), so changing the style never moves a note or changes a score.
 *
 * Every style draws the same states:
 *   note   coming, now (the one to sing), lit parts (sung on pitch), done (held long enough), missed (gone, not sung)
 *   key    plain, target (sing this), next, sung on pitch, sung off pitch
 */
export const KEY_STYLES = [
  { id: 'gilded', name: 'Gilded', words: 'Gold leaf. Held notes fill with molten light.' },
  { id: 'resonance', name: 'Resonance', words: 'Ringing glass. Every note you hold hums.' },
  { id: 'ember', name: 'Ember', words: 'Iron in a forge. Notes glow and throw sparks.' },
  { id: 'crystal', name: 'Crystal', words: 'Cut gems that catch the light.' },
  { id: 'silk', name: 'Silk', words: 'Soft ribbons with a sheen that flows.' },
  { id: 'ink', name: 'Ink', words: 'Quiet lines. Nothing moves but you.' },
];

const TAU = Math.PI * 2;
const rgba = (c, a) => `rgba(${c},${a})`;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

// ---------- shapes ----------
function cut(ctx, x, y, w, h, c) {
  c = Math.min(c, w / 3, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + c, y); ctx.lineTo(x + w, y); ctx.lineTo(x + w, y + h - c); ctx.lineTo(x + w - c, y + h);
  ctx.lineTo(x, y + h); ctx.lineTo(x, y + c); ctx.closePath();
}
function pill(ctx, x, y, w, h) {
  const r = Math.min(h / 2, w / 2);
  ctx.beginPath();
  ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
}
function gem(ctx, x, y, w, h) {
  const p = Math.min(h * 0.5, w / 3);
  ctx.beginPath();
  ctx.moveTo(x, y + h / 2); ctx.lineTo(x + p, y); ctx.lineTo(x + w - p, y); ctx.lineTo(x + w, y + h / 2);
  ctx.lineTo(x + w - p, y + h); ctx.lineTo(x + p, y + h); ctx.closePath();
}
function diamond(ctx, x, y, r) {
  ctx.beginPath();
  ctx.moveTo(x, y - r); ctx.lineTo(x + r, y); ctx.lineTo(x, y + r); ctx.lineTo(x - r, y); ctx.closePath();
}
/** Fill the sung parts of a note, clipped to its shape. */
function litParts(ctx, shape, n, fill) {
  if (!n.lit.length) return;
  ctx.save();
  shape();
  ctx.clip();
  ctx.fillStyle = fill;
  for (const [a, b] of n.lit) ctx.fillRect(a, n.y, Math.max(1, b - a), n.h);
  ctx.restore();
}
function front(ctx, n, rgb, width = 2) {
  // the edge where the light is being poured in right now
  if (!n.filling) return;
  const [, b] = n.lit[n.lit.length - 1];
  ctx.fillStyle = rgba(rgb, 0.95);
  ctx.fillRect(b - width / 2, n.y - 1, width, n.h + 2);
}
function vfill(ctx, y, h, stops) {
  const g = ctx.createLinearGradient(0, y, 0, y + h);
  for (const [at, c] of stops) g.addColorStop(at, c);
  return g;
}
function label(ctx, n, alpha = 0.92) {
  if (!n.name || n.w < 34 || n.h < 13) return;
  ctx.fillStyle = rgba(C.ink, alpha);
  ctx.font = `600 ${Math.min(14, n.h * 0.72)}px "Anek Latin Variable", sans-serif`;
  ctx.textBaseline = 'middle';
  ctx.textAlign = 'left';
  ctx.fillText(n.name, n.x + Math.min(10, n.h * 0.55), n.y + n.h / 2 + 1);
}
/** A soft round glow, drawn from a small cache instead of a new gradient each time. */
const glows = new Map();
function glow(ctx, x, y, r, rgb, alpha) {
  if (alpha <= 0.01 || r < 1) return;
  const key = `${rgb}`;
  let img = glows.get(key);
  if (!img || img.version !== C.version) {
    img = document.createElement('canvas');
    img.width = img.height = 128;
    const g = img.getContext('2d');
    const grad = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    grad.addColorStop(0, rgba(rgb, 1));
    grad.addColorStop(0.25, rgba(rgb, 0.45));
    grad.addColorStop(1, rgba(rgb, 0));
    g.fillStyle = grad;
    g.fillRect(0, 0, 128, 128);
    img.version = C.version;
    glows.set(key, img);
  }
  ctx.globalAlpha = alpha;
  ctx.drawImage(img, x - r, y - r, r * 2, r * 2);
  ctx.globalAlpha = 1;
}

/** Black keys are shorter and sit at the end where the notes arrive, as on a game keyboard. */
function place(k) {
  return k.black ? { ...k, x: k.x + k.w * 0.38, w: k.w * 0.62 } : k;
}

// ---------- the styles ----------
// n: { x, y, w, h, state: 'coming' | 'now' | 'past', lit: [[x0, x1]], filling, done, missed, level, name, seed }
// k: { x, y, w, h, black, target, next, sung (0..1), on, name, lane }

const gilded = {
  note(ctx, n, t) {
    const shape = () => cut(ctx, n.x, n.y, n.w, n.h, 5);
    const now = n.state === 'now', past = n.state === 'past';
    if (past && n.missed) {
      shape();
      ctx.lineWidth = 1;
      ctx.strokeStyle = rgba(C.gold, 0.32);
      ctx.stroke();
      return;
    }
    if (now) glow(ctx, n.x + n.w / 2, n.y + n.h / 2, Math.max(n.h * 2.2, 30), C.gold, 0.18);
    shape();
    ctx.fillStyle = rgba(C.bg, 0.82);
    ctx.fill();
    const a = past ? 0.14 : now ? 0.62 : 0.4;
    ctx.fillStyle = vfill(ctx, n.y, n.h, [[0, rgba(C.light, a)], [0.4, rgba(C.gold, a * 0.75)], [1, rgba(C.deep, a)]]);
    ctx.fill();
    litParts(ctx, shape, n, vfill(ctx, n.y, n.h, [[0, '#fffdf4'], [0.45, `rgb(${C.light})`], [1, `rgb(${C.gold})`]]));
    front(ctx, n, '255,255,255');
    shape();
    ctx.lineWidth = now ? 1.5 : 1;
    ctx.strokeStyle = rgba(n.done ? C.light : C.gold, past ? 0.4 : now ? 1 : 0.75);
    ctx.stroke();
    // the head: when to start
    if (!past) { diamond(ctx, n.x + 0.5, n.y + n.h / 2, Math.min(5, n.h * 0.38)); ctx.fillStyle = rgba(C.light, now ? 1 : 0.8); ctx.fill(); }
    if (!n.lit.length && !past) label(ctx, n);
  },
  key(ctx, k) {
    k = place(k);
    const x = k.x, w = k.w;
    if (k.black) {
      ctx.fillStyle = vfill(ctx, k.y, k.h, [[0, rgba(C.ink, 0.16)], [0.25, 'rgba(8,6,4,0.98)'], [1, 'rgba(0,0,0,1)']]);
    } else {
      const g = ctx.createLinearGradient(x, 0, x + w, 0);
      g.addColorStop(0, rgba(C.deep, 0.55));
      g.addColorStop(0.6, rgba(C.gold, 0.42));
      g.addColorStop(1, rgba(C.light, 0.62));
      ctx.fillStyle = g;
    }
    ctx.fillRect(x, k.y, w, k.h);
    if (k.target) {
      ctx.fillStyle = vfill(ctx, k.y, k.h, [[0, rgba(C.light, 0.95 * k.target)], [0.5, rgba(C.gold, 0.85 * k.target)], [1, rgba(C.deep, 0.9 * k.target)]]);
      ctx.fillRect(x, k.y, w, k.h);
    } else if (k.next) {
      ctx.fillStyle = rgba(C.gold, 0.22);
      ctx.fillRect(x, k.y, w, k.h);
    }
    if (k.sung) {
      ctx.fillStyle = rgba(k.on ? C.voice : C.off, 0.5 * k.sung);
      ctx.fillRect(x, k.y, w, k.h);
    }
    ctx.fillStyle = k.black ? rgba(C.gold, 0.35) : 'rgba(0,0,0,0.55)';
    ctx.fillRect(x, k.y + k.h - 1, w, 1);
  },
  trail: { glow: 12, core: 3.2 },
  orb(ctx, x, y, r, rgb) {
    glow(ctx, x, y, r * 1.6, rgb, 0.9);
    glow(ctx, x, y, r * 0.45, C.ink, 1);
  },
  bursts: { hold: 'spark', done: 'ring', big: 'spark' },
};

const resonance = {
  note(ctx, n, t) {
    const shape = () => pill(ctx, n.x, n.y, n.w, n.h);
    const now = n.state === 'now', past = n.state === 'past';
    shape();
    ctx.fillStyle = rgba(C.bg, past && n.missed ? 0.3 : 0.6);
    ctx.fill();
    ctx.fillStyle = rgba(C.voice, past ? 0.03 : now ? 0.12 : 0.07);
    ctx.fill();
    litParts(ctx, shape, n, vfill(ctx, n.y, n.h, [[0, rgba(C.voice, 0.55)], [0.5, rgba(C.light, 0.35)], [1, rgba(C.gold, 0.5)]]));
    // a standing wave inside the glass: still while waiting, ringing while you sing it
    if (!(past && n.missed) && n.w > 10) {
      const ring = now ? 0.12 + n.level * 0.7 : n.done ? 0.1 : 0.06;
      const amp = n.h * 0.36 * ring, mid = n.y + n.h / 2, k = (n.seed % 5) + 3;
      ctx.save();
      shape();
      ctx.clip();
      ctx.beginPath();
      for (let i = 0; i <= 40; i++) {
        const u = i / 40, px = n.x + u * n.w;
        const v = Math.sin(u * Math.PI * k + (now ? t * 14 : 0)) * Math.sin(u * Math.PI);
        if (i) ctx.lineTo(px, mid + v * amp); else ctx.moveTo(px, mid + v * amp);
      }
      ctx.lineWidth = now ? 1.6 : 1;
      ctx.strokeStyle = rgba(n.lit.length ? C.voice : C.light, past ? 0.25 : now ? 0.95 : 0.5);
      ctx.stroke();
      ctx.restore();
    }
    shape();
    ctx.lineWidth = now ? 1.6 : 1;
    ctx.strokeStyle = rgba(n.done ? C.voice : C.light, past ? (n.missed ? 0.18 : 0.35) : now ? 0.95 : 0.55);
    if (past && n.missed) ctx.setLineDash([2, 4]);
    ctx.stroke();
    ctx.setLineDash([]);
    // light on the top of the glass
    if (!past) { ctx.fillStyle = 'rgba(255,255,255,0.22)'; ctx.fillRect(n.x + n.h * 0.4, n.y + 1.5, Math.max(0, n.w - n.h * 0.8), 1); }
    if (now) glow(ctx, n.x + n.w / 2, n.y + n.h / 2, Math.max(n.h * 2, 28), C.voice, 0.1 + n.level * 0.25);
  },
  key(ctx, k, t) {
    k = place(k);
    const w = k.w;
    if (k.black) {
      ctx.fillStyle = vfill(ctx, k.y, k.h, [[0, rgba(C.voice, 0.2)], [0.3, 'rgba(6,8,12,0.96)'], [1, 'rgba(0,0,0,1)']]);
    } else {
      const g = ctx.createLinearGradient(k.x, 0, k.x + w, 0);
      g.addColorStop(0, rgba(C.voice, 0.1));
      g.addColorStop(1, rgba(C.voice, 0.34));
      ctx.fillStyle = g;
    }
    ctx.fillRect(k.x, k.y, w, k.h);
    if (k.target || k.next) {
      ctx.fillStyle = rgba(C.voice, k.target ? 0.55 * k.target : 0.16);
      ctx.fillRect(k.x, k.y, w, k.h);
    }
    if (k.sung && k.h > 6) {
      const mid = k.y + k.h / 2, amp = k.h * 0.3 * k.sung;
      ctx.beginPath();
      for (let i = 0; i <= 16; i++) {
        const u = i / 16;
        const v = Math.sin(u * TAU * 2 - t * 16) * Math.sin(u * Math.PI);
        if (i) ctx.lineTo(k.x + u * w, mid + v * amp); else ctx.moveTo(k.x, mid);
      }
      ctx.strokeStyle = rgba(k.on ? C.voice : C.off, 0.95);
      ctx.lineWidth = 1.4;
      ctx.stroke();
    }
    ctx.fillStyle = rgba(C.light, k.target ? 0.9 : 0.22);
    ctx.fillRect(k.x + w - 1, k.y, 1, k.h);
    ctx.fillStyle = 'rgba(0,0,0,0.5)';
    ctx.fillRect(k.x, k.y + k.h - 1, w, 1);
  },
  trail: { glow: 9, core: 2, tint: 'voice' },
  orb(ctx, x, y, r, rgb, t) {
    glow(ctx, x, y, r * 1.3, rgb, 0.55);
    for (let i = 0; i < 2; i++) {
      const p = (t * 1.6 + i / 2) % 1;
      ctx.beginPath();
      ctx.arc(x, y, r * (0.35 + p * 0.9), 0, TAU);
      ctx.strokeStyle = rgba(rgb, 0.6 * (1 - p));
      ctx.lineWidth = 1.2;
      ctx.stroke();
    }
    glow(ctx, x, y, r * 0.4, C.ink, 1);
  },
  bursts: { hold: null, done: 'echo', big: 'echo' },
};

const ember = {
  note(ctx, n, t) {
    const shape = () => cut(ctx, n.x, n.y, n.w, n.h, 2);
    const now = n.state === 'now', past = n.state === 'past';
    if (past && n.missed) {
      shape();
      ctx.fillStyle = 'rgba(0,0,0,0.35)';
      ctx.fill();
      ctx.strokeStyle = rgba(C.ink, 0.14);
      ctx.lineWidth = 1;
      ctx.stroke();
      return;
    }
    shape();
    ctx.fillStyle = vfill(ctx, n.y, n.h, [[0, rgba(C.ink, 0.12)], [0.15, rgba(C.bg, 0.92)], [1, 'rgba(0,0,0,0.92)']]);
    ctx.fill();
    // heat waiting inside the iron, hottest along the top
    const heat = past ? 0.22 : now ? 0.95 : 0.6;
    ctx.fillStyle = vfill(ctx, n.y, n.h, [[0, rgba(C.light, heat * 0.8)], [0.3, rgba(C.off, heat * 0.55)], [1, rgba(C.deep, heat * 0.25)]]);
    ctx.fill();
    const flicker = 0.85 + 0.15 * Math.sin(t * 23 + n.seed);
    litParts(ctx, shape, n, vfill(ctx, n.y, n.h, [[0, '#fff8e6'], [0.3, rgba(C.light, flicker)], [0.7, rgba(C.gold, 1)], [1, rgba(C.off, 1)]]));
    front(ctx, n, '255,248,230', 3);
    shape();
    ctx.lineWidth = 1;
    ctx.strokeStyle = rgba(n.done ? C.light : C.off, past ? 0.35 : now ? 0.9 : 0.5);
    ctx.stroke();
    if (now) glow(ctx, n.x + n.w / 2, n.y + n.h / 2, Math.max(n.h * 2.4, 30), C.off, 0.16 + n.level * 0.2);
    if (!n.lit.length && !past) label(ctx, n, 0.8);
  },
  key(ctx, k, t) {
    k = place(k);
    const w = k.w;
    if (k.black) {
      ctx.fillStyle = vfill(ctx, k.y, k.h, [[0, rgba(C.off, 0.22)], [0.25, 'rgba(10,6,4,0.98)'], [1, 'rgba(0,0,0,1)']]);
    } else {
      const g = ctx.createLinearGradient(k.x, 0, k.x + w, 0);
      g.addColorStop(0, 'rgba(40,30,24,0.95)');
      g.addColorStop(0.7, 'rgba(78,60,48,0.95)');
      g.addColorStop(1, rgba(C.off, 0.45));
      ctx.fillStyle = g;
    }
    ctx.fillRect(k.x, k.y, w, k.h);
    const coal = k.target ? k.target * (0.8 + 0.2 * Math.sin(t * 9)) : k.next ? 0.25 : 0;
    if (coal) {
      ctx.fillStyle = vfill(ctx, k.y, k.h, [[0, rgba(C.light, coal)], [0.5, rgba(C.off, coal)], [1, rgba(C.deep, coal)]]);
      ctx.fillRect(k.x, k.y, w, k.h);
    }
    if (k.sung) {
      ctx.fillStyle = rgba(k.on ? C.light : C.off, 0.55 * k.sung);
      ctx.fillRect(k.x, k.y, w, k.h);
    }
    ctx.fillStyle = 'rgba(0,0,0,0.6)';
    ctx.fillRect(k.x, k.y + k.h - 1, w, 1);
  },
  trail: { glow: 14, core: 3, tint: 'off' },
  orb(ctx, x, y, r, rgb, t) {
    glow(ctx, x, y, r * (1.5 + 0.12 * Math.sin(t * 17)), C.off, 0.75);
    glow(ctx, x, y, r * 0.9, rgb, 0.9);
    glow(ctx, x, y, r * 0.35, C.ink, 1);
  },
  bursts: { hold: 'ember', done: 'ember', big: 'ember' },
};

const crystal = {
  note(ctx, n, t) {
    const shape = () => gem(ctx, n.x, n.y, n.w, n.h);
    const now = n.state === 'now', past = n.state === 'past';
    if (past && n.missed) {
      shape();
      ctx.strokeStyle = rgba(C.light, 0.22);
      ctx.lineWidth = 1;
      ctx.stroke();
      return;
    }
    const a = past ? 0.25 : now ? 0.85 : 0.55;
    shape();
    ctx.fillStyle = rgba(C.bg, 0.75);
    ctx.fill();
    // two facets: the upper one catches the light
    ctx.save();
    shape();
    ctx.clip();
    ctx.fillStyle = rgba(C.light, 0.3 * a);
    ctx.fillRect(n.x, n.y, n.w, n.h / 2);
    ctx.fillStyle = rgba(C.deep, 0.4 * a);
    ctx.fillRect(n.x, n.y + n.h / 2, n.w, n.h / 2);
    ctx.restore();
    litParts(ctx, shape, n, vfill(ctx, n.y, n.h, [[0, '#ffffff'], [0.49, rgba(C.voice, 1)], [0.51, rgba(C.light, 1)], [1, rgba(C.gold, 1)]]));
    // a glint travels over cut stones that are coming or done
    if (!past || n.done) {
      const g = ((t * 0.5 + n.seed * 0.137) % 1.6) - 0.3;
      ctx.save();
      shape();
      ctx.clip();
      const gx = n.x + g * n.w;
      const sweep = ctx.createLinearGradient(gx - n.h, 0, gx + n.h, 0);
      sweep.addColorStop(0, 'rgba(255,255,255,0)');
      sweep.addColorStop(0.5, `rgba(255,255,255,${n.done ? 0.7 : 0.35})`);
      sweep.addColorStop(1, 'rgba(255,255,255,0)');
      ctx.fillStyle = sweep;
      ctx.fillRect(gx - n.h, n.y, n.h * 2, n.h);
      ctx.restore();
    }
    shape();
    ctx.lineWidth = now ? 1.5 : 1;
    ctx.strokeStyle = rgba(n.done ? '255,255,255' : C.light, past ? 0.4 : now ? 1 : 0.7);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(n.x + Math.min(n.h * 0.5, n.w / 3), n.y + n.h / 2);
    ctx.lineTo(n.x + n.w - Math.min(n.h * 0.5, n.w / 3), n.y + n.h / 2);
    ctx.strokeStyle = rgba(C.light, 0.3 * a);
    ctx.stroke();
    if (now) glow(ctx, n.x + n.w / 2, n.y + n.h / 2, Math.max(n.h * 2, 26), C.light, 0.14);
    if (!n.lit.length && !past) label(ctx, n);
  },
  key(ctx, k) {
    k = place(k);
    const w = k.w;
    ctx.fillStyle = k.black ? 'rgba(4,4,6,1)' : rgba(C.light, 0.3);
    ctx.fillRect(k.x, k.y, w, k.h);
    ctx.fillStyle = k.black ? rgba(C.light, 0.12) : 'rgba(255,255,255,0.22)';
    ctx.fillRect(k.x, k.y, w, k.h / 2);
    if (k.target || k.next) {
      ctx.fillStyle = vfill(ctx, k.y, k.h, [[0, rgba(C.light, k.target ? 0.95 * k.target : 0.25)], [0.5, rgba(C.voice, k.target ? 0.6 * k.target : 0.1)], [1, rgba(C.gold, k.target ? 0.9 * k.target : 0.2)]]);
      ctx.fillRect(k.x, k.y, w, k.h);
    }
    if (k.sung) {
      ctx.fillStyle = rgba(k.on ? '255,255,255' : C.off, 0.45 * k.sung);
      ctx.fillRect(k.x, k.y, w, k.h);
    }
    ctx.fillStyle = 'rgba(255,255,255,0.18)';
    ctx.fillRect(k.x, k.y, w, 1);
  },
  trail: { glow: 7, core: 1.6, sparkle: true },
  orb(ctx, x, y, r, rgb, t) {
    glow(ctx, x, y, r * 1.2, rgb, 0.65);
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(t * 0.8);
    for (const [s, a] of [[0.55, 0.9], [0.32, 1]]) {
      diamond(ctx, 0, 0, r * s);
      ctx.fillStyle = a === 1 ? '#ffffff' : rgba(rgb, a);
      ctx.fill();
    }
    ctx.restore();
  },
  bursts: { hold: 'glint', done: 'shard', big: 'shard' },
};

const silk = {
  note(ctx, n, t) {
    const shape = () => pill(ctx, n.x, n.y + n.h * 0.08, n.w, n.h * 0.84);
    const now = n.state === 'now', past = n.state === 'past';
    if (past && n.missed) {
      shape();
      ctx.fillStyle = rgba(C.gold, 0.06);
      ctx.fill();
      return;
    }
    const a = past ? 0.35 : now ? 1 : 0.8;
    shape();
    ctx.fillStyle = vfill(ctx, n.y, n.h, [[0, rgba(C.light, 0.55 * a)], [0.5, rgba(C.gold, 0.7 * a)], [1, rgba(C.deep, 0.75 * a)]]);
    ctx.fill();
    // the sheen flows along the ribbon; the ribbon itself stays put
    ctx.save();
    shape();
    ctx.clip();
    const p = (t * 60 + n.seed * 31) % 160;
    for (let sx = n.x - 160 + p; sx < n.x + n.w; sx += 160) {
      const g = ctx.createLinearGradient(sx, 0, sx + 80, 0);
      g.addColorStop(0, rgba(C.light, 0));
      g.addColorStop(0.5, rgba(C.light, past ? 0.08 : 0.22));
      g.addColorStop(1, rgba(C.light, 0));
      ctx.fillStyle = g;
      ctx.fillRect(sx, n.y, 80, n.h);
    }
    ctx.restore();
    litParts(ctx, shape, n, vfill(ctx, n.y, n.h, [[0, rgba(C.voice, 0.95)], [0.5, rgba(C.light, 0.95)], [1, rgba(C.gold, 0.9)]]));
    if (now) glow(ctx, n.x + n.w / 2, n.y + n.h / 2, Math.max(n.h * 2.4, 30), C.light, 0.12 + n.level * 0.15);
    if (!n.lit.length && !past) label(ctx, n, 0.85);
  },
  key(ctx, k) {
    k = place(k);
    const w = k.w;
    ctx.fillStyle = k.black ? vfill(ctx, k.y, k.h, [[0, rgba(C.light, 0.15)], [0.35, 'rgba(12,9,6,1)'], [1, 'rgba(0,0,0,1)']]) : vfill(ctx, k.y, k.h, [[0, rgba(C.light, 0.5)], [0.5, rgba(C.gold, 0.32)], [1, rgba(C.deep, 0.4)]]);
    pill(ctx, k.black ? k.x : k.x - k.h, k.y + 0.5, k.black ? w : w + k.h, k.h - 1);
    ctx.fill();
    if (k.target || k.next || k.sung) {
      ctx.fillStyle = rgba(k.sung ? (k.on ? C.voice : C.off) : C.light, k.sung ? 0.6 * k.sung : k.target ? 0.75 * k.target : 0.18);
      pill(ctx, k.black ? k.x : k.x - k.h, k.y + 0.5, k.black ? w : w + k.h, k.h - 1);
      ctx.fill();
    }
  },
  trail: { glow: 18, core: 2.4, soft: true },
  orb(ctx, x, y, r, rgb) {
    glow(ctx, x, y, r * 1.8, rgb, 0.6);
    glow(ctx, x, y, r * 0.7, C.ink, 0.9);
  },
  bursts: { hold: null, done: 'petal', big: 'petal' },
};

const ink = {
  note(ctx, n) {
    const now = n.state === 'now', past = n.state === 'past';
    const shape = () => cut(ctx, n.x, n.y + 1, n.w, n.h - 2, 3);
    litParts(ctx, shape, n, `rgb(${C.gold})`);
    shape();
    ctx.lineWidth = now ? 2 : 1.2;
    ctx.strokeStyle = rgba(C.gold, past ? (n.missed ? 0.25 : 0.5) : now ? 1 : 0.7);
    if (past && n.missed) ctx.setLineDash([3, 4]);
    ctx.stroke();
    ctx.setLineDash([]);
    if (!n.lit.length && !past) label(ctx, n, 0.85);
  },
  key(ctx, k) {
    k = place(k);
    const w = k.w;
    ctx.fillStyle = k.black ? rgba(C.bg, 1) : rgba(C.ink, 0.16);
    ctx.fillRect(k.x, k.y, w, k.h);
    if (k.black) { ctx.strokeStyle = rgba(C.gold, 0.45); ctx.lineWidth = 1; ctx.strokeRect(k.x + 0.5, k.y + 0.5, w - 1, k.h - 1); }
    if (k.target) { ctx.fillStyle = rgba(C.gold, 0.85); ctx.fillRect(k.x, k.y, w, k.h); }
    if (k.sung) { ctx.fillStyle = rgba(k.on ? C.voice : C.off, 0.6); ctx.fillRect(k.x + w - 5, k.y, 5, k.h); }
    ctx.fillStyle = rgba(C.gold, 0.45);
    ctx.fillRect(k.x, k.y + k.h - 1, w, 1);
  },
  trail: { glow: 0, core: 2 },
  orb(ctx, x, y, r, rgb) {
    ctx.beginPath();
    ctx.arc(x, y, Math.max(5, r * 0.28), 0, TAU);
    ctx.fillStyle = rgba(rgb, 1);
    ctx.fill();
    ctx.beginPath();
    ctx.arc(x, y, Math.max(9, r * 0.5), 0, TAU);
    ctx.strokeStyle = rgba(rgb, 0.6);
    ctx.lineWidth = 1.2;
    ctx.stroke();
  },
  bursts: { hold: null, done: null, big: null },
  calm: true,
};

const STYLES = { gilded, resonance, ember, crystal, silk, ink };

export function keyStyle(id) { return STYLES[id] || gilded; }

// ---------- your voice as a line of light ----------
export function drawTrail(ctx, style, segments, reduced) {
  // segments: [{ x0, y0, x1, y1, good, alpha }]
  const tr = style.trail;
  const tint = tr.tint === 'off' ? C.off : tr.tint === 'voice' ? C.voice : C.gold;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  const passes = tr.glow && !reduced ? [[tr.glow, 0.13], [tr.core, 0.95]] : [[tr.core, 0.95]];
  for (const [width, alpha] of passes) {
    ctx.lineWidth = width;
    for (const s of segments) {
      const rgb = width === tr.core ? (s.good ? C.voice : C.off) : (s.good ? tint : C.off);
      ctx.strokeStyle = rgba(rgb, alpha * s.alpha);
      ctx.beginPath();
      ctx.moveTo(s.x0, s.y0);
      ctx.lineTo(s.x1, s.y1);
      ctx.stroke();
    }
  }
  if (tr.sparkle && !reduced) {
    for (let i = 0; i < segments.length; i += 9) {
      const s = segments[i];
      if (!s.good) continue;
      diamond(ctx, s.x1, s.y1, 1.6);
      ctx.fillStyle = rgba('255,255,255', 0.8 * s.alpha);
      ctx.fill();
    }
  }
}

// ---------- bursts ----------
/** Small moving lights for moments: holding a note, finishing it, a milestone. Shared by every style. */
export class Bursts {
  constructor() { this.items = []; }

  clear() { this.items = []; }

  /** kind comes from the style; size is 1 for a normal moment and up to 3 for a milestone */
  add(kind, x, y, { size = 1, toward = -1 } = {}) {
    if (!kind || this.items.length > 220) return;
    const rnd = Math.random;
    if (kind === 'ring' || kind === 'echo') {
      const rings = kind === 'echo' ? 1 + Math.round(size) : 1 + Math.round(size - 1);
      for (let i = 0; i < rings; i++) this.items.push({ kind: 'ring', x, y, life: 1, rate: 1.6 - i * 0.15, delay: i * 0.12, r: 6, grow: (kind === 'echo' ? 22 : 30) * size, rgb: kind === 'echo' ? C.voice : C.gold });
      return;
    }
    const count = { spark: 2, ember: 3, glint: 1, shard: 7, petal: 5 }[kind] * (kind === 'spark' || kind === 'ember' || kind === 'glint' ? 1 : size);
    for (let i = 0; i < count; i++) {
      const p = { kind, x, y, life: 1, rate: 1 + rnd() * 1.2, size: 1 + rnd() * 1.8, spin: rnd() * TAU, delay: 0 };
      if (kind === 'spark') Object.assign(p, { vx: toward * (60 + rnd() * 190), vy: (rnd() - 0.5) * 150, rgb: rnd() < 0.6 ? C.gold : C.light });
      if (kind === 'ember') Object.assign(p, { vx: toward * (20 + rnd() * 60), vy: -40 - rnd() * 90, rgb: rnd() < 0.5 ? C.off : C.light, rate: 0.7 + rnd() * 0.8 });
      if (kind === 'glint') Object.assign(p, { vx: toward * (30 + rnd() * 80), vy: (rnd() - 0.5) * 40, rgb: '255,255,255', rate: 2.2 });
      if (kind === 'shard') Object.assign(p, { vx: (rnd() - 0.5) * 260 * size, vy: (rnd() - 0.8) * 200, rgb: rnd() < 0.5 ? C.light : C.voice, size: 2 + rnd() * 3 * size, rate: 1.3 });
      if (kind === 'petal') Object.assign(p, { vx: toward * (20 + rnd() * 60), vy: -20 - rnd() * 50, rgb: rnd() < 0.5 ? C.light : C.gold, size: 3 + rnd() * 3, rate: 0.6 + rnd() * 0.4 });
      this.items.push(p);
    }
  }

  draw(ctx, dt) {
    if (!this.items.length) return;
    for (const p of this.items) {
      if (p.delay > 0) { p.delay -= dt; continue; }
      p.life -= dt * p.rate;
      if (p.life <= 0) continue;
      if (p.kind === 'ring') {
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r + (1 - p.life) * p.grow, 0, TAU);
        ctx.strokeStyle = rgba(p.rgb, p.life * 0.8);
        ctx.lineWidth = 1.5;
        ctx.stroke();
        continue;
      }
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      if (p.kind === 'ember') { p.vx *= 0.98; p.vy *= 0.985; } else if (p.kind === 'shard') { p.vy += 380 * dt; } else p.vy *= 0.97;
      p.spin += dt * 4;
      ctx.fillStyle = rgba(p.rgb, clamp(p.life, 0, 1) * (p.kind === 'ember' ? 0.7 + 0.3 * Math.sin(p.spin * 5) : 1));
      if (p.kind === 'shard' || p.kind === 'glint') {
        ctx.save();
        ctx.translate(p.x, p.y);
        ctx.rotate(p.spin);
        diamond(ctx, 0, 0, p.size);
        ctx.fill();
        ctx.restore();
      } else if (p.kind === 'petal') {
        ctx.beginPath();
        ctx.ellipse(p.x + Math.sin(p.spin) * 6, p.y, p.size, p.size * 0.45, p.spin * 0.5, 0, TAU);
        ctx.fill();
      } else ctx.fillRect(p.x, p.y, p.size, p.size);
    }
    this.items = this.items.filter((p) => p.life > 0);
  }
}

export { glow };
