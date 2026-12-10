"""Pitch tracking (pYIN) and note segmentation."""
from dataclasses import dataclass

import librosa
import numpy as np
from scipy.ndimage import median_filter

import fast_viterbi

fast_viterbi.install()  # same pitches as stock librosa, about 15x faster

SR = 16000
HOP = 320  # 20 ms -> 50 frames per second
FRAME = 1024
FMIN = 65.0
FMAX = 1100.0
FPS = SR / HOP


@dataclass
class PitchTrack:
    times: np.ndarray   # seconds
    midi: np.ndarray    # float MIDI, nan where unvoiced
    rms_db: np.ndarray  # loudness per frame

    @property
    def voiced_seconds(self) -> float:
        return float(np.sum(~np.isnan(self.midi)) / FPS)


@dataclass
class Note:
    start: float
    end: float
    midi: float  # median MIDI (float) of the note

    @property
    def duration(self) -> float:
        return self.end - self.start


def track_pitch(y: np.ndarray, sr: int = SR, reject_noise: bool = True) -> PitchTrack:
    """reject_noise: drop stretches that are only room noise. Keep it on for microphone recordings;
    turn it off for separated song vocals, which have no room noise but do have stacked harmonies."""
    if sr != SR:
        y = librosa.resample(y, orig_sr=sr, target_sr=SR)
    y = np.asarray(y, dtype=np.float32)
    if y.size < FRAME * 2:
        empty = np.array([])
        return PitchTrack(empty, empty, empty)

    f0, voiced, prob = librosa.pyin(
        y, fmin=FMIN, fmax=FMAX, sr=SR, frame_length=FRAME, hop_length=HOP,
        center=True, fill_na=np.nan,
    )
    rms = librosa.feature.rms(y=y, frame_length=FRAME, hop_length=HOP, center=True)[0]
    n = min(len(f0), len(rms))
    f0, voiced, prob, rms = f0[:n], voiced[:n], prob[:n], rms[:n]
    rms_db = 20 * np.log10(np.maximum(rms, 1e-6))

    midi = librosa.hz_to_midi(f0)
    # Gate out very quiet frames (breath, room noise) relative to the loudest part.
    loud_ref = np.percentile(rms_db, 95) if n else -60
    quiet = rms_db < max(loud_ref - 35, -60)
    midi[(~voiced) | quiet] = np.nan
    if reject_noise:
        _drop_noise_runs(midi, prob)
    midi = _remove_blips(midi, min_len=3)

    times = librosa.frames_to_time(np.arange(n), sr=SR, hop_length=HOP)
    return PitchTrack(times=times, midi=midi, rms_db=rms_db)


def _drop_noise_runs(midi: np.ndarray, prob: np.ndarray) -> None:
    """pYIN's confidence dips often in real singing, so a frame can't be judged alone. In noise it never
    leaves its floor (0.01), so keep a run of frames if some of it is clearly a voice."""
    for a, b in _runs(~np.isnan(midi)):
        if np.mean(prob[a:b] > 0.015) < 0.15:
            midi[a:b] = np.nan


def _runs(mask: np.ndarray):
    """(start, end) of each stretch of True."""
    edges = np.flatnonzero(np.diff(np.concatenate([[False], mask, [False]]).astype(np.int8)))
    return zip(edges[::2], edges[1::2])


def _remove_blips(midi: np.ndarray, min_len: int) -> np.ndarray:
    """Drop voiced runs shorter than `min_len` frames (usually detection noise)."""
    out = midi.copy()
    for a, b in _runs(~np.isnan(out)):
        if b - a < min_len:
            out[a:b] = np.nan
    return out


def segment_notes(times: np.ndarray, midi: np.ndarray, min_dur: float = 0.12) -> list[Note]:
    """Split a pitch curve into notes: new note on silence or a jump of > ~0.7 semitone that sticks."""
    notes: list[Note] = []
    if len(midi) == 0:
        return notes
    smooth = midi.copy()
    voiced = ~np.isnan(smooth)
    if voiced.any():
        filled = np.where(voiced, smooth, 0.0)
        smooth = np.where(voiced, median_filter(filled, size=5), np.nan)
        # median_filter sees zeros near edges of voiced runs; restore raw values there
        edge = voiced & (np.abs(smooth - midi) > 1.5)
        smooth[edge] = midi[edge]

    dt = 1.0 / FPS
    min_frames = max(1, int(round(min_dur * FPS)))
    start = None
    cur = []

    def flush(end_idx):
        nonlocal start, cur
        if start is not None and len(cur) >= min_frames:
            notes.append(Note(float(times[start]), float(times[end_idx - 1] + dt), float(np.median(cur))))
        start, cur = None, []

    for i, m in enumerate(smooth):
        if np.isnan(m):
            flush(i)
            continue
        if start is None:
            start, cur = i, [m]
            continue
        ref = np.median(cur[-8:])
        if abs(m - ref) > 0.7:
            # Split only if the new pitch persists for the next 3 frames (not a glitch).
            ahead = smooth[i:i + 3]
            if len(ahead) == 3 and np.all(np.abs(ahead - m) < 0.5):
                flush(i)
                start, cur = i, [m]
                continue
        cur.append(m)
    flush(len(smooth))
    return notes


def curve_to_list(midi: np.ndarray, decimals: int = 2) -> list:
    return [None if np.isnan(v) else round(float(v), decimals) for v in midi]


def list_to_curve(values: list) -> np.ndarray:
    return np.array([np.nan if v is None else v for v in values], dtype=float)
