/** Index of the lyric line being sung at time t (offset already applied by caller), or -1. */
export function lineIndexAt(lines, t) {
  let lo = 0, hi = lines.length - 1, ans = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (lines[mid].start <= t) { ans = mid; lo = mid + 1; } else hi = mid - 1;
  }
  return ans;
}

/** Lyric text sung at time t (song time), or ''. */
export function lyricAt(doc, t) {
  if (!doc || !doc.found) return '';
  const lines = doc.lines;
  const i = lineIndexAt(lines, t - (doc.offset || 0));
  if (i < 0) return '';
  const ln = lines[i];
  return t - (doc.offset || 0) <= ln.end + 0.5 ? ln.text : '';
}
