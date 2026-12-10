"""Small music-theory helpers: note names, keys, voice types."""
import numpy as np

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# Krumhansl-Schmuckler key profiles
_MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
_MAJOR_SCALE = [0, 2, 4, 5, 7, 9, 11]
_MINOR_SCALE = [0, 2, 3, 5, 7, 8, 10]

# Typical comfortable ranges (MIDI) for common voice types
VOICE_TYPES = [
    ("Bass", 40, 64),       # E2 - E4
    ("Baritone", 45, 69),   # A2 - A4
    ("Tenor", 48, 72),      # C3 - C5
    ("Alto", 53, 77),       # F3 - F5
    ("Mezzo-soprano", 57, 81),  # A3 - A5
    ("Soprano", 60, 84),    # C4 - C6
]


def midi_to_name(midi: float) -> str:
    m = int(round(float(midi)))
    return f"{NOTE_NAMES[m % 12]}{m // 12 - 1}"


def hz_to_midi(hz):
    return 69 + 12 * np.log2(np.asarray(hz, dtype=float) / 440.0)


def detect_key(midi: np.ndarray, weights: np.ndarray | None = None):
    """Return (key_name, scale_pitch_classes, confidence 0..1) from a set of pitches."""
    midi = np.asarray(midi, dtype=float)
    ok = ~np.isnan(midi)
    if ok.sum() < 5:
        return None, None, 0.0
    w = np.ones(ok.sum()) if weights is None else np.asarray(weights, dtype=float)[ok]
    pcs = np.round(midi[ok]).astype(int) % 12
    hist = np.bincount(pcs, weights=w, minlength=12)
    if hist.sum() == 0:
        return None, None, 0.0
    best = (-2, None, None)
    for tonic in range(12):
        for profile, label, scale in ((_MAJOR, "major", _MAJOR_SCALE), (_MINOR, "minor", _MINOR_SCALE)):
            r = np.corrcoef(hist, np.roll(profile, tonic))[0, 1]
            if np.isfinite(r) and r > best[0]:
                best = (r, f"{NOTE_NAMES[tonic]} {label}", [(tonic + s) % 12 for s in scale])
    r, name, scale = best
    return name, scale, float(max(0.0, min(1.0, r)))


def guess_voice_type(low_midi: float, high_midi: float) -> str:
    """Pick the voice type whose typical range best overlaps the sung range."""
    best_name, best_score = VOICE_TYPES[0][0], -1e9
    center = (low_midi + high_midi) / 2
    for name, lo, hi in VOICE_TYPES:
        overlap = max(0.0, min(hi, high_midi) - max(lo, low_midi))
        score = overlap - 0.3 * abs(center - (lo + hi) / 2)
        if score > best_score:
            best_name, best_score = name, score
    return best_name
