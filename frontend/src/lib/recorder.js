import { detectPitch } from './pitch';
import { hzToMidi } from './music';
import { readLocal, writeLocal } from './prefs';

const MAX_SR = 48000;

/** The microphone picked in Settings. Device ids differ per browser, so this stays in the browser. */
export const micChoice = {
  get: () => readLocal('singit-mic', ''),
  set: (id) => writeLocal('singit-mic', id),
};

async function getStream() {
  const audio = { echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1 };
  const id = micChoice.get();
  if (id) {
    try {
      return await navigator.mediaDevices.getUserMedia({ audio: { ...audio, deviceId: { exact: id } } });
    } catch (e) {
      if (e.name !== 'OverconstrainedError' && e.name !== 'NotFoundError') throw e;
      // that microphone is unplugged: use whichever one there is
    }
  }
  return navigator.mediaDevices.getUserMedia({ audio });
}

/**
 * Microphone session: live pitch callback + the recording as a WAV.
 *
 *   const mic = await openMic();
 *   mic.start(({ midi, rms }) => ...);   // midi = null when silent
 *   const { wav, startTime } = mic.stop();
 *   mic.close();
 *
 * `mic.ctx` is the AudioContext (use it to play songs so timing shares one clock).
 */
export async function openMic() {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    throw new Error('Your browser cannot use the microphone. Please use a recent Chrome, Edge or Firefox.');
  }
  let stream;
  try {
    stream = await getStream();
  } catch (e) {
    if (e && (e.name === 'NotAllowedError' || e.name === 'SecurityError')) {
      throw new Error('Microphone access was blocked. Click the lock/mic icon in the address bar, allow the microphone, and try again.');
    }
    if (e && e.name === 'NotReadableError') {
      throw new Error('Another program is using the microphone. Close it (Teams, Zoom, Discord...) and try again.');
    }
    if (e && e.name === 'NotFoundError') {
      throw new Error('No microphone was found. Plug one in (or check your headset) and try again.');
    }
    throw new Error('Could not open the microphone: ' + (e && e.message ? e.message : e));
  }

  const ctx = new (window.AudioContext || window.webkitAudioContext)();
  if (ctx.state === 'suspended') await ctx.resume();
  const source = ctx.createMediaStreamSource(stream);

  const analyser = ctx.createAnalyser();
  analyser.fftSize = 2048;
  source.connect(analyser);

  let chunks = [];
  let recording = false;
  let startTime = 0;
  let rafId = null;
  let onPitch = null;
  const timeBuf = new Float32Array(analyser.fftSize);
  const history = [];

  // Raw capture on the audio thread (AudioWorklet): no dropped buffers, and the worklet tells us
  // the exact AudioContext time of the first recorded sample, so song and voice line up.
  const mute = ctx.createGain();
  mute.gain.value = 0;
  mute.connect(ctx.destination);
  let processor;
  let useWorklet = !!(ctx.audioWorklet && window.AudioWorkletNode);
  if (useWorklet) {
    try {
      const url = URL.createObjectURL(new Blob([WORKLET_SRC], { type: 'application/javascript' }));
      await ctx.audioWorklet.addModule(url);
      URL.revokeObjectURL(url);
      processor = new AudioWorkletNode(ctx, 'singit-capture', { numberOfInputs: 1, numberOfOutputs: 1, channelCount: 1 });
      processor.port.onmessage = (e) => {
        const { type, samples, time } = e.data;
        if (type === 'started') startTime = time;
        else if (type === 'chunk' && recording) chunks.push(samples);
      };
    } catch (e) {
      useWorklet = false;
    }
  }
  if (!useWorklet) {
    // Fallback for very old browsers.
    processor = ctx.createScriptProcessor(4096, 1, 1);
    processor.onaudioprocess = (e) => {
      if (recording) chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));
    };
  }
  source.connect(processor);
  processor.connect(mute);

  // Automatic gain is off (it bends the recording), so some microphones are very quiet. Instead of a fixed
  // limit, follow the room: the floor drops at once and rises slowly, and a voice must stand clear of it.
  let floor = 0.004;
  let lastTick = 0;
  function tick(now) {
    rafId = requestAnimationFrame(tick);
    if (now - lastTick < 11) return; // fast screens draw 144 times a second; a voice doesn't change that fast
    lastTick = now;
    analyser.getFloatTimeDomainData(timeBuf);
    let sum = 0;
    for (let i = 0; i < timeBuf.length; i++) sum += timeBuf[i] * timeBuf[i];
    const rms = Math.sqrt(sum / timeBuf.length);
    floor = rms < floor ? floor * 0.8 + rms * 0.2 : Math.min(0.004, floor * 1.002);
    const res = detectPitch(timeBuf, ctx.sampleRate, { minRms: Math.max(0.0012, floor * 2.2) });
    let midi = null;
    if (res && res.clarity > 0.6) {
      const m = hzToMidi(res.hz);
      history.push(m);
      if (history.length > 3) history.shift();
      // median of last 3 to remove single-frame octave errors
      const sorted = [...history].sort((a, b) => a - b);
      midi = sorted[Math.floor(sorted.length / 2)];
      if (Math.abs(midi - m) > 1) midi = m;
    } else {
      history.length = 0;
    }
    if (onPitch) onPitch({ midi, rms, time: ctx.currentTime });
  }

  return {
    ctx,
    get sampleRate() { return ctx.sampleRate; },
    /** record: false only listens (the microphone test) */
    start(cb, { record = true } = {}) {
      chunks = [];
      onPitch = cb;
      recording = record;
      startTime = ctx.currentTime; // refined by the worklet's 'started' message
      if (useWorklet && record) processor.port.postMessage('start');
      if (!rafId) rafId = requestAnimationFrame(tick);
    },
    get startTime() { return startTime; },
    async stop() {
      recording = false;
      if (useWorklet) {
        // flush the worklet's partially filled buffer
        await new Promise((resolve) => {
          const prev = processor.port.onmessage;
          processor.port.onmessage = (e) => {
            if (e.data.type === 'chunk') chunks.push(e.data.samples);
            if (e.data.type === 'stopped') { processor.port.onmessage = prev; resolve(); }
          };
          processor.port.postMessage('stop');
          setTimeout(resolve, 500);
        });
      }
      onPitch = null;
      if (rafId) cancelAnimationFrame(rafId);
      rafId = null;
      const rate = Math.min(MAX_SR, ctx.sampleRate);
      const wav = encodeWav(resampleTo(concat(chunks), ctx.sampleRate, rate), rate);
      const seconds = chunks.reduce((n, c) => n + c.length, 0) / ctx.sampleRate;
      chunks = [];
      return { wav, startTime, seconds };
    },
    close() {
      recording = false;
      if (rafId) cancelAnimationFrame(rafId);
      try { processor.disconnect(); source.disconnect(); } catch (e) { /* ignore */ }
      stream.getTracks().forEach((t) => t.stop());
      ctx.close();
    },
  };
}

const WORKLET_SRC = `
class SingitCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.recording = false;
    this.buf = new Float32Array(4096);
    this.n = 0;
    this.port.onmessage = (e) => {
      if (e.data === 'start') { this.recording = true; this.n = 0; this.pendingStart = true; }
      if (e.data === 'stop') {
        this.recording = false;
        if (this.n) this.port.postMessage({ type: 'chunk', samples: this.buf.slice(0, this.n) });
        this.n = 0;
        this.port.postMessage({ type: 'stopped' });
      }
    };
  }
  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (this.recording && ch) {
      if (this.pendingStart) { this.pendingStart = false; this.port.postMessage({ type: 'started', time: currentTime }); }
      for (let i = 0; i < ch.length; i++) {
        this.buf[this.n++] = ch[i];
        if (this.n === this.buf.length) {
          this.port.postMessage({ type: 'chunk', samples: this.buf });
          this.buf = new Float32Array(4096);
          this.n = 0;
        }
      }
    }
    return true;
  }
}
registerProcessor('singit-capture', SingitCapture);
`;

function concat(chunks) {
  const n = chunks.reduce((s, c) => s + c.length, 0);
  const out = new Float32Array(n);
  let o = 0;
  for (const c of chunks) { out.set(c, o); o += c.length; }
  return out;
}

/** Downsample with box-filter averaging (cheap anti-aliasing). */
function resampleTo(input, fromSr, toSr) {
  if (fromSr === toSr) return input;
  const ratio = fromSr / toSr;
  const n = Math.floor(input.length / ratio);
  const out = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const a = Math.floor(i * ratio);
    const b = Math.min(input.length, Math.max(a + 1, Math.floor((i + 1) * ratio)));
    let s = 0;
    for (let j = a; j < b; j++) s += input[j];
    out[i] = s / (b - a);
  }
  return out;
}

function encodeWav(samples, sr) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const v = new DataView(buffer);
  const w = (o, s) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); };
  w(0, 'RIFF'); v.setUint32(4, 36 + samples.length * 2, true); w(8, 'WAVE');
  w(12, 'fmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, sr, true); v.setUint32(28, sr * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  w(36, 'data'); v.setUint32(40, samples.length * 2, true);
  let o = 44;
  for (let i = 0; i < samples.length; i++, o += 2) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    v.setInt16(o, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Blob([buffer], { type: 'audio/wav' });
}
