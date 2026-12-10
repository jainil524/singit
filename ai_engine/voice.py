"""Your voice: how low and high it goes, which key of a song suits it, and which key you sang in.

A tune is a pattern of steps. Moved up or down as a whole it is still the same tune, so a song can be fitted to a
voice. Keys are counted in semitones from the original, -6 to 6: anything further is the same as a smaller move in
another octave, and octaves are always forgiven.
"""
import time

import numpy as np

from freestyle import AnalysisError
from music import guess_voice_type, midi_to_name
from pitch import FPS, PitchTrack

KEYS = range(-6, 7)
OCTAVES = (-24, -12, 0, 12, 24)
HOLD_S = 0.35        # a note counts as reached when it is held this long
REACHED_S = 2.0      # singing beyond the tested range: this long, in at least two takes, stretches it


def fold(d):
    """Map a semitone difference into [-6, 6): octaves don't matter."""
    return (np.asarray(d) + 6) % 12 - 6


def wrap_key(shift: int) -> int:
    return int((shift + 6) % 12 - 6)


# ---------- the profile ----------

def histogram(curve) -> dict[str, float]:
    """Seconds sung on each semitone. Small enough to keep with every take."""
    midi = np.array([np.nan if v is None else v for v in curve], dtype=float)
    notes, counts = np.unique(np.round(midi[~np.isnan(midi)]).astype(int), return_counts=True)
    return {str(n): round(float(c) / FPS, 2) for n, c in zip(notes, counts)}


def _held(midi: np.ndarray) -> np.ndarray:
    """Pitches that were held steadily, one value per moment."""
    n = int(HOLD_S * FPS)
    if len(midi) < n:
        return np.array([])
    windows = np.lib.stride_tricks.sliding_window_view(midi, n)
    steady = ~np.isnan(windows).any(axis=1)
    windows = windows[steady]
    return np.median(windows[np.ptp(windows, axis=1) < 1.2], axis=1) if len(windows) else np.array([])


def _edge(held: np.ndarray, everything: np.ndarray, side: int) -> float | None:
    """The outermost held pitch. A tracking slip lands a whole octave away from anything else that was sung, so a
    believable edge has singing right next to it."""
    for p in np.sort(held)[::-side]:
        inner = (everything * side < p * side - 0.8) & (everything * side > p * side - 5)
        if inner.sum() >= 0.3 * FPS:
            return float(p)
    return None


def profile_from_test(track: PitchTrack, marks: list[float]) -> dict:
    """The guided test. marks: when "go high" and "sing something easy" started, in seconds."""
    midi = track.midi
    every = midi[~np.isnan(midi)]
    if len(every) < 4 * FPS:
        raise AnalysisError("We couldn't hear enough of your voice. Check the microphone in Settings, then try again.")
    held = _held(midi)
    low, high = _edge(held, every, -1), _edge(held, every, 1)
    if low is None or high is None or high - low < 5:
        raise AnalysisError("That covered only a few notes. Slide slowly as low as you comfortably can, hold it, "
                            "then do the same upwards.")
    easy = midi[int(marks[1] * FPS):] if len(marks) > 1 else midi[:0]
    easy = easy[~np.isnan(easy)]
    if len(easy) >= 3 * FPS:
        comfy = np.percentile(easy, [8, 92])
        # relaxed singing uses few notes; the comfortable zone around them is a little wider
        comfy = [max(low, comfy[0] - 1), min(high, comfy[1] + 2)]
    else:
        comfy = [low + (high - low) * 0.12, high - (high - low) * 0.25]
    if comfy[1] - comfy[0] < 7:
        middle, reach = (comfy[0] + comfy[1]) / 2, high - low
        comfy = [max(low, middle - min(reach, 8) / 2), min(high, middle + min(reach, 8) / 2)]
    return _profile(low, high, *comfy, source="test")


def _profile(low, high, comfy_low, comfy_high, source: str) -> dict:
    low, high = round(float(low), 1), round(float(high), 1)
    return {"low": low, "high": high, "comfy_low": round(float(comfy_low), 1), "comfy_high": round(float(comfy_high), 1),
            "low_name": midi_to_name(low), "high_name": midi_to_name(high), "semitones": int(round(high - low)),
            "voice_type": guess_voice_type(low, high), "source": source, "at": time.time()}


def profile_from_takes(histograms: list[dict]) -> dict | None:
    """A first guess for people who haven't done the test."""
    total = _core(_sum(histograms))
    if sum(total.values()) < 15:
        return None
    notes = np.array(sorted(total))
    share = np.cumsum([total[n] for n in notes]) / sum(total.values())
    low, comfy_low, comfy_high, high = (float(notes[min(len(notes) - 1, np.searchsorted(share, q))]) for q in (0.02, 0.15, 0.85, 0.98))
    if high - low < 5:
        return None
    return _profile(low, high, comfy_low, max(comfy_high, comfy_low + 5), source="takes")


def _core(total: dict[int, float]) -> dict[int, float]:
    """The main body of what was sung. Stray notes far from it are tracking slips or a song leaking into the microphone."""
    kept = sorted(n for n, s in total.items() if s >= 0.3)
    if not kept:
        return {}
    groups, group = [], [kept[0]]
    for n in kept[1:]:
        if n - group[-1] <= 3:
            group.append(n)
        else:
            groups.append(group)
            group = [n]
    groups.append(group)
    main = max(groups, key=lambda g: sum(total[n] for n in g))
    return {n: total[n] for n in range(main[0], main[-1] + 1) if n in total}


def _sum(histograms: list[dict]) -> dict[int, float]:
    total: dict[int, float] = {}
    for h in histograms:
        for n, s in h.items():
            total[int(n)] = total.get(int(n), 0) + s
    return total


def grow(profile: dict, histograms: list[dict]) -> dict:
    """Voices develop: notes you sing again and again beyond the tested range become part of it."""
    total = _sum(histograms)

    def reached(n: int) -> bool:
        return total.get(n, 0) >= REACHED_S and sum(h.get(str(n), 0) >= HOLD_S for h in histograms) >= 2

    low, high = round(profile["low"]), round(profile["high"])
    while reached(low - 1):
        low -= 1
    while reached(high + 1):
        high += 1
    if low == round(profile["low"]) and high == round(profile["high"]):
        return profile
    new = _profile(min(low, profile["low"]), max(high, profile["high"]), profile["comfy_low"], profile["comfy_high"], "test")
    return {**new, "at": profile["at"], "grown": True}


# ---------- the key that suits you ----------

def fits(notes: list[dict], profile: dict) -> list[dict]:
    """How well a song suits a voice in each key: {shift, octave, inside (% within your range), strain}."""
    pitch = np.array([n["midi"] for n in notes], dtype=float)
    weight = np.array([n["end"] - n["start"] for n in notes], dtype=float)
    weight /= max(1e-9, weight.sum())
    out = []
    for shift in KEYS:
        best = None
        for octave in OCTAVES:
            p = pitch + shift + octave
            outside = np.maximum(0, np.maximum(profile["low"] - 0.5 - p, p - profile["high"] - 0.5))
            effort = np.maximum(0, np.maximum(profile["comfy_low"] - p, p - profile["comfy_high"]))
            strain = float(np.sum(weight * (np.minimum(effort, 12) / 14 + (outside > 0) * (1 + np.minimum(outside, 12) / 8))))
            if best is None or strain < best["strain"]:
                best = {"shift": shift, "octave": octave // 12, "inside": round(100 * float(np.sum(weight * (outside == 0)))),
                        "strain": round(strain, 4)}
        out.append(best)
    return out


def suggest(all_fits: list[dict]) -> int:
    """The easiest key, preferring small moves. 0 when moving wouldn't help noticeably."""
    original = next(f for f in all_fits if f["shift"] == 0)
    best = min(all_fits, key=lambda f: f["strain"] + 0.01 * abs(f["shift"]))
    return best["shift"] if original["strain"] - best["strain"] > 0.035 else 0


# ---------- the key you sang in ----------

def find_key(ref: np.ndarray, sung: np.ndarray) -> tuple[float, float]:
    """The constant distance (semitones, octaves ignored) at which a voice follows a melody best, and the share of
    moments that then match."""
    both = ~np.isnan(ref) & ~np.isnan(sung)
    if both.sum() < FPS:
        return 0.0, 0.0
    d = fold(sung[both] - ref[both])
    steps = np.arange(-6, 6, 0.1)
    share = np.array([np.mean(np.abs(fold(d - s)) < 0.5) for s in steps])
    s = steps[int(np.argmax(share))]
    near = fold(d - s)
    near = near[np.abs(near) < 0.5]
    exact = float(fold(s + (np.median(near) if len(near) else 0)))
    return exact, float(np.mean(np.abs(fold(d - exact)) < 0.5))
