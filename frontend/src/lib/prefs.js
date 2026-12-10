import Vue from 'vue';
import { api } from './api';
import { applyTheme, themeById } from './themes';

const CACHE = 'singit-prefs';

/** How far from the singer still counts as a hit, in semitones. The engine uses the same limits. */
export const TOLERANCE = { gentle: 0.7, normal: 0.5, strict: 0.3 };

/** The app's settings. They live in the database; this copy makes the first paint right. */
export const prefs = Vue.observable({
  theme: 'aurum', effects: 'full', lyrics_size: 'normal', key_style: 'gilded', backing: 'original', strictness: 'normal',
  goal_minutes: 10, keep_recordings: true,
});

let onStage = false;

export function readLocal(key, fallback = null) {
  try {
    const v = JSON.parse(localStorage.getItem(key));
    return v == null ? fallback : v;
  } catch (e) {
    return fallback;
  }
}

export function writeLocal(key, value) {
  try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* private window */ }
}

function paint() {
  // the stage is always dark, like a real one
  applyTheme(onStage && themeById(prefs.theme).daylight ? 'aurum' : prefs.theme);
  document.documentElement.dataset.effects = prefs.effects;
}

function take(values) {
  for (const k of Object.keys(prefs)) if (values && values[k] !== undefined) prefs[k] = values[k];
  writeLocal(CACHE, { ...prefs });
  paint();
}

export function setStage(on) {
  if (onStage === on) return;
  onStage = on;
  if (themeById(prefs.theme).daylight) paint();
}

/** Motion the person asked for, here or in Windows. */
export function calm() {
  return prefs.effects !== 'full' || (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
}

export function startPrefs() {
  take(readLocal(CACHE));
  return loadPrefs();
}

export async function loadPrefs() {
  try { take(await api.settings()); } catch (e) { /* the engine isn't up yet; the cached values are fine */ }
}

/** Change a setting at once, then save it. Goes back if saving fails. */
export async function setPref(key, value) {
  const before = prefs[key];
  take({ [key]: value });
  try {
    take(await api.saveSettings({ [key]: value }));
  } catch (e) {
    take({ [key]: before });
    throw e;
  }
}
