/**
 * Themes. Each one has the same parts, so every screen and every drawing works in all of them:
 *   gold   the song, its target notes, and the main action (with a light and a deep tone for the metal look)
 *   voice  you
 *   off    off pitch, and errors
 *   haze   the light in the room
 */
export const THEMES = [
  {
    id: 'aurum', name: 'Aurum', words: 'Black lacquer and gold leaf',
    bg: ['#0a0806', '#130f0a', '#1d1710', '#2d2418', '#57462d'],
    ink: ['#f9f2e2', '#d6c9ae', '#a8997c'],
    gold: '#e2b65e', light: '#ffebb8', deep: '#8f6223', voice: '#fff6da', haze: '#96611b', off: '#ff6a48',
  },
  {
    id: 'crimson', name: 'Crimson', words: 'Wine velvet and rose gold',
    bg: ['#0e0607', '#180a0d', '#251015', '#381a20', '#6b323c'],
    ink: ['#fcefea', '#dfc3bb', '#b08d86'],
    gold: '#eaa981', light: '#ffe2d0', deep: '#9a4f38', voice: '#fff3ea', haze: '#8f2a38', off: '#ff4766',
  },
  {
    id: 'jade', name: 'Jade', words: 'Deep jade and pale gold',
    bg: ['#050b08', '#0a1510', '#10211a', '#1a3429', '#376351'],
    ink: ['#f0f7ee', '#bfd1c2', '#8aa293'],
    gold: '#dcc170', light: '#fff3c4', deep: '#86702c', voice: '#d5ffe4', haze: '#2a7d5b', off: '#ff7a52',
  },
  {
    id: 'nocturne', name: 'Nocturne', words: 'Violet night and champagne',
    bg: ['#08060f', '#110d1c', '#1b152d', '#2b2245', '#55477f'],
    ink: ['#f5f0fc', '#ccc2e0', '#9c90b6'],
    gold: '#dcbd90', light: '#fff0d8', deep: '#8b6a46', voice: '#ecdcff', haze: '#5d42a8', off: '#ff6b7c',
  },
  {
    id: 'pearl', name: 'Pearl', words: 'Ivory paper and antique gold', daylight: true,
    bg: ['#f5eedf', '#fdf8ec', '#ebe0ca', '#dccdb0', '#b7a37c'],
    ink: ['#2b2013', '#5a4a33', '#6b593c'],
    gold: '#9a6814', light: '#cf9c3e', deep: '#66420f', voice: '#3a2817', haze: '#a9782c', off: '#86124f',
  },
];

const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
const triple = (hex) => rgb(hex).join(',');

/** Colors for canvas drawing, as 'r,g,b' strings. Always the current theme: read them while drawing. */
export const C = { gold: '', light: '', deep: '', haze: '', voice: '', off: '', ink: '', bg: '', blend: 'lighter', daylight: false, version: 0 };

export function themeById(id) { return THEMES.find((t) => t.id === id) || THEMES[0]; }

/** 0..1 colors for the WebGL background. */
export function glColors() {
  const f = (s) => s.split(',').map((x) => Number(x) / 255);
  return { gold: f(C.gold), light: f(C.light), deep: f(C.deep), haze: f(C.haze) };
}

export function applyTheme(id) {
  const t = themeById(id);
  const css = document.documentElement.style;
  const set = (k, v) => css.setProperty(k, v);
  ['900', '800', '700', '600', '500'].forEach((n, i) => set(`--bg-${n}`, t.bg[i]));
  set('--ink', t.ink[0]);
  set('--ink-2', t.ink[1]);
  set('--ink-3', t.ink[2]);
  for (const k of ['gold', 'light', 'deep', 'haze', 'voice', 'off']) set(`--${k}`, t[k]);
  set('--gold-rgb', triple(t.gold));
  set('--light-rgb', triple(t.light));
  set('--ink-rgb', triple(t.ink[0]));
  set('--bg-rgb', triple(t.bg[0]));
  set('--off-rgb', triple(t.off));
  set('--voice-rgb', triple(t.voice));
  // brushed metal: for text it must stay readable from end to end, for surfaces it may go darker
  set('--metal-text', t.daylight
    ? `linear-gradient(100deg, ${t.deep}, ${t.gold} 35%, ${t.light} 50%, ${t.gold} 65%, ${t.deep})`
    : `linear-gradient(100deg, ${t.gold}, ${t.light} 30%, #fffdf4 46%, ${t.light} 60%, ${t.gold} 85%)`);
  set('--metal', t.daylight
    ? `linear-gradient(100deg, ${t.deep}, ${t.gold} 22%, ${t.light} 46%, ${t.gold} 64%, ${t.deep})`
    : `linear-gradient(100deg, ${t.gold}, ${t.light} 38%, #fffaf0 47%, ${t.light} 56%, ${t.gold} 78%, ${t.light})`);
  set('--on-metal', t.daylight ? '#fffaf0' : '#22180a');
  css.colorScheme = t.daylight ? 'light' : 'dark';
  document.documentElement.dataset.daylight = t.daylight ? 'yes' : 'no';
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.content = t.bg[0];

  Object.assign(C, {
    gold: triple(t.gold), light: triple(t.light), deep: triple(t.deep), haze: triple(t.haze), voice: triple(t.voice), off: triple(t.off),
    ink: triple(t.ink[0]), bg: triple(t.bg[0]), daylight: !!t.daylight,
    blend: t.daylight ? 'source-over' : 'lighter', // light adds up on black; on paper, ink covers
    version: C.version + 1,
  });
  window.dispatchEvent(new Event('singit-theme'));
}
