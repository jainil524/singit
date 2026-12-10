export const NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];

export function hzToMidi(hz) {
  return 69 + 12 * Math.log2(hz / 440);
}

export function midiToName(midi) {
  const m = Math.round(midi);
  return NOTE_NAMES[((m % 12) + 12) % 12] + (Math.floor(m / 12) - 1);
}

export function isSharpKey(midi) {
  return [1, 3, 6, 8, 10].includes(((Math.round(midi) % 12) + 12) % 12);
}

/** cents away from the nearest semitone (-50..50) */
export function centsOff(midi) {
  return (midi - Math.round(midi)) * 100;
}

export function formatTime(s) {
  if (s == null || isNaN(s)) return '0:00';
  const m = Math.floor(s / 60);
  const sec = Math.floor(s % 60);
  return `${m}:${String(sec).padStart(2, '0')}`;
}

/** 'G#3' -> 56 */
export function nameToMidi(name) {
  const m = /^([A-G]#?)(-?[0-9]+)$/.exec(name || '');
  return m ? NOTE_NAMES.indexOf(m[1]) + (parseInt(m[2], 10) + 1) * 12 : null;
}

const GRADES = [
  [95, 'S', 'Nearly flawless'],
  [85, 'A', 'A strong take'],
  [70, 'B', 'Good, with a few slips'],
  [50, 'C', 'Getting there'],
  [0, 'D', 'A start to build on'],
];

/** Letter grade and a plain summary for a 0-100 score. */
export function gradeOf(score) {
  const g = GRADES.find(([min]) => score >= min) || GRADES[GRADES.length - 1];
  return { letter: g[1], words: g[2] };
}
