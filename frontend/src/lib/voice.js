import Vue from 'vue';
import { api } from './api';

/** Your voice profile, shared by every page: { low, high, comfy_low, comfy_high, voice_type, source } or null. */
export const voice = Vue.observable({ profile: null, loaded: false, testing: false });

/** The voice test opens over every page. */
export function openVoiceTest() { voice.testing = true; }

let pending = null;

export function loadVoice(again = false) {
  if (!pending || again) {
    pending = api.voice()
      .then((r) => { voice.profile = r.voice; })
      .catch(() => { /* no engine yet: the pages work without a profile */ })
      .finally(() => { voice.loaded = true; pending = null; });
  }
  return pending;
}

export function setVoice(profile) {
  voice.profile = profile;
  voice.loaded = true;
}

/** "3 steps lower", "Original key" */
export function keyName(shift) {
  if (!shift) return 'Original key';
  const n = Math.abs(shift);
  return `${n} ${n === 1 ? 'step' : 'steps'} ${shift < 0 ? 'lower' : 'higher'}`;
}
