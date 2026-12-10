async function request(url, options = {}) {
  let res;
  try {
    res = await fetch(url, options);
  } catch (e) {
    throw new Error("The Singit engine isn't answering. Start the app again with start.ps1.");
  }
  let body = null;
  try { body = await res.json(); } catch (e) { /* not json */ }
  if (!res.ok) {
    if (res.status === 502 || res.status === 504 || (res.status === 500 && !body)) {
      throw new Error("The Singit engine isn't answering. Start the app again with start.ps1.");
    }
    const detail = body && body.detail;
    throw new Error(typeof detail === 'string' ? detail : `Request failed (${res.status}).`);
  }
  return body;
}

export const api = {
  freestyle(wav) {
    const fd = new FormData();
    fd.append('audio', wav, 'recording.wav');
    return request('/api/freestyle', { method: 'POST', body: fd });
  },
  listSongs: () => request('/api/songs'),
  getSong: (id) => request(`/api/songs/${id}`),
  deleteSong: (id) => request(`/api/songs/${id}`, { method: 'DELETE' }),
  addYoutube: (url) => request('/api/songs/youtube', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ url }),
  }),
  addPlaylist: (url) => request('/api/songs/playlist', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ url }),
  }),
  uploadSong(file) {
    const fd = new FormData();
    fd.append('file', file, file.name);
    return request('/api/songs/upload', { method: 'POST', body: fd });
  },
  melody: (id) => request(`/api/songs/${id}/melody`),
  audioUrl: (id, track, key = 0) => `/api/songs/${id}/audio/${track}${key ? `?key=${key}` : ''}`,
  songKey: (id) => request(`/api/songs/${id}/key`),
  setSongKey: (id, shift) => request(`/api/songs/${id}/key`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ shift }),
  }),
  prepareKey: (id, shift) => request(`/api/songs/${id}/key/prepare`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ shift }),
  }),
  voice: () => request('/api/voice'),
  testVoice(wav, marks) {
    const fd = new FormData();
    fd.append('audio', wav, 'voice.wav');
    fd.append('marks', JSON.stringify(marks));
    return request('/api/voice', { method: 'POST', body: fd });
  },
  forgetVoice: () => request('/api/voice', { method: 'DELETE' }),
  lyrics: (id) => request(`/api/songs/${id}/lyrics`),
  searchLyrics: (q) => request(`/api/lyrics/search?q=${encodeURIComponent(q)}`),
  setLyrics: (id, body) => request(`/api/songs/${id}/lyrics`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  }),
  setLyricsOffset: (id, offset) => request(`/api/songs/${id}/lyrics/offset`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ offset }),
  }),
  deleteLyrics: (id) => request(`/api/songs/${id}/lyrics`, { method: 'DELETE' }),
  settings: () => request('/api/settings'),
  saveSettings: (values) => request('/api/settings', {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(values),
  }),
  takes: (before) => request('/api/takes' + (before ? `?before=${before}` : '')),
  take: (id) => request(`/api/takes/${id}`),
  takeAudioUrl: (id) => `/api/takes/${id}/audio`,
  starTake: (id, starred) => request(`/api/takes/${id}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ starred }),
  }),
  deleteTake: (id) => request(`/api/takes/${id}`, { method: 'DELETE' }),
  progress: () => request('/api/progress'),
  storage: () => request('/api/storage'),
  deleteRecordings: () => request('/api/recordings', { method: 'DELETE' }),
  deleteHistory: () => request('/api/takes', { method: 'DELETE' }),
  score(id, wav, { offset, sungUntil, sungFrom, key = 0, freeKey = false }) {
    const fd = new FormData();
    fd.append('audio', wav, 'recording.wav');
    fd.append('offset', String(offset));
    fd.append('sung_until', String(sungUntil));
    fd.append('sung_from', String(sungFrom || 0));
    fd.append('key', String(key));
    fd.append('free_key', String(freeKey));
    return request(`/api/songs/${id}/score`, { method: 'POST', body: fd });
  },
};
