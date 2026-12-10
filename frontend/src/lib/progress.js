import Vue from 'vue';
import { api } from './api';

/** Practice so far, shared by the header, the home page and the Progress page. */
export const progress = Vue.observable({ data: null, last: null, lastSong: null, loaded: false });

export async function refreshProgress() {
  try {
    const [data, takes] = await Promise.all([api.progress(), api.takes()]);
    progress.data = data;
    progress.last = takes[0] || null;
    progress.lastSong = takes.find((t) => t.kind === 'song') || null;
    progress.loaded = true;
  } catch (e) { /* shown elsewhere when the engine is down */ }
}

/** 95 -> '2 min', 3900 -> '1 h 5 min' */
export function duration(seconds) {
  if (seconds < 60) return `${Math.round(seconds)} s`;
  const m = Math.round(seconds / 60);
  return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ''}`;
}

export function dayName(seconds) {
  const d = new Date(seconds * 1000), today = new Date();
  const days = Math.round((new Date(today.toDateString()) - new Date(d.toDateString())) / 86400000);
  if (days === 0) return 'Today';
  if (days === 1) return 'Yesterday';
  return d.toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long', year: days > 300 ? 'numeric' : undefined });
}

export const clock = (seconds) => new Date(seconds * 1000).toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' });
