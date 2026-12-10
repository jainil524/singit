"""Generate voice-like test audio with known notes."""
import numpy as np

SR = 16000


def tone(midi_seq, sr=SR, cents_off=0.0, vibrato_hz=0.0, vibrato_cents=0.0, gap=0.0, amp=0.3, seed=0):
    """midi_seq: list of (midi or None for silence, seconds). Returns float32 audio."""
    rng = np.random.default_rng(seed)
    out = []
    phase = 0.0
    for midi, dur in midi_seq:
        n = int(dur * sr)
        if midi is None:
            out.append(np.zeros(n, dtype=np.float32))
            continue
        t = np.arange(n) / sr
        m = midi + cents_off / 100 + (vibrato_cents / 100) * np.sin(2 * np.pi * vibrato_hz * t)
        f = 440 * 2 ** ((m - 69) / 12)
        ph = phase + 2 * np.pi * np.cumsum(f) / sr
        phase = ph[-1]
        sig = sum((0.6 ** k) * np.sin((k + 1) * ph) for k in range(6))
        env = np.minimum(1, np.minimum(t / 0.02, (dur - t) / 0.02))
        out.append((amp * sig * env / 2).astype(np.float32))
        if gap:
            out.append(np.zeros(int(gap * sr), dtype=np.float32))
    y = np.concatenate(out)
    y += rng.normal(0, 0.002, y.shape).astype(np.float32)
    return y


def wav_bytes(y, sr=SR):
    import io
    import soundfile as sf
    buf = io.BytesIO()
    sf.write(buf, y, sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()
