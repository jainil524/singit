"""Freestyle analysis: everything we can tell about a performance without a reference song."""
import numpy as np
from scipy.ndimage import uniform_filter1d

from music import detect_key, guess_voice_type, midi_to_name
from pitch import FPS, PitchTrack, curve_to_list, segment_notes


class AnalysisError(Exception):
    pass


def _clip100(x) -> float:
    return float(np.clip(x, 0, 100))


def _vibrato(cents: np.ndarray):
    """Return (rate_hz, depth_cents) if a 4-8 Hz oscillation is present in a held note."""
    n = len(cents)
    if n < int(0.6 * FPS):
        return None
    t = np.arange(n)
    detrended = cents - np.polyval(np.polyfit(t, cents, 2), t)
    window = np.hanning(n)
    spec = np.abs(np.fft.rfft(detrended * window))
    freqs = np.fft.rfftfreq(n, d=1 / FPS)
    band = (freqs >= 3.5) & (freqs <= 8.5)
    if not band.any():
        return None
    k = np.argmax(np.where(band, spec, 0))
    band_energy = spec[band].max()
    total = spec[1:].mean() + 1e-9
    depth = (np.percentile(detrended, 95) - np.percentile(detrended, 5)) / 2
    if band_energy / total > 3.0 and depth >= 15:
        return float(freqs[k]), float(depth)
    return None


def analyze_freestyle(track: PitchTrack) -> dict:
    if track.voiced_seconds < 1.0:
        raise AnalysisError(
            "We couldn't hear enough singing. Sing a bit louder or longer (at least a few seconds), "
            "and check that the right microphone is selected."
        )

    midi = track.midi
    voiced = ~np.isnan(midi)
    vm = midi[voiced]

    low, high = np.percentile(vm, 3), np.percentile(vm, 97)
    notes = segment_notes(track.times, midi)
    durations = np.array([n.duration for n in notes]) if notes else np.array([])

    key_name, scale, key_conf = detect_key(
        np.array([n.midi for n in notes]) if notes else vm,
        durations if notes else None,
    )

    # Per-note intonation: distance from the nearest semitone (prefer in-key notes)
    note_rows, abs_errs, signed_errs, stabilities, weights = [], [], [], [], []
    vibratos, long_notes = [], 0
    for n in notes:
        i0 = int(round(n.start * FPS))
        i1 = int(round(n.end * FPS))
        seg = midi[i0:i1]
        seg = seg[~np.isnan(seg)]
        if len(seg) < 3:
            continue
        target = round(n.midi)
        if scale is not None and (target % 12) not in scale:
            alt = [t for t in (target - 1, target + 1) if t % 12 in scale]
            if alt and abs(alt[0] - n.midi) < 0.75:
                target = alt[0]
        err = (n.midi - target) * 100
        abs_errs.append(abs(err))
        signed_errs.append(err)
        weights.append(n.duration)

        # Stability: wobble around the note, skipping the first 80 ms (onset scoop)
        body = seg[int(0.08 * FPS):] if len(seg) > int(0.2 * FPS) else seg
        cents = (body - np.median(body)) * 100
        vib = _vibrato(cents) if n.duration >= 0.6 else None
        if n.duration >= 0.6:
            long_notes += 1
            if vib:
                vibratos.append(vib)
        if n.duration >= 0.3:
            # vibrato is intentional wobble; don't count it as instability
            if vib:
                period = max(2, int(round(FPS / vib[0])))
                wobble = np.std(uniform_filter1d(cents, period, mode="nearest"))
            else:
                wobble = np.std(cents)
            stabilities.append(wobble)

        note_rows.append({
            "start": round(n.start, 2), "end": round(n.end, 2),
            "note": midi_to_name(target), "midi": int(target), "cents": round(float(err), 1),
            "verdict": "in tune" if abs(err) <= 25 else ("flat" if err < 0 else "sharp"),
        })

    if not abs_errs:
        raise AnalysisError("We heard sound but no clear notes. Try holding each note a little longer.")

    w = np.array(weights)
    mean_abs = float(np.average(abs_errs, weights=w))
    mean_signed = float(np.average(signed_errs, weights=w))
    accuracy = _clip100(100 - (mean_abs - 8) * 100 / 42)  # <=8c -> 100, >=50c -> 0
    wobble = float(np.median(stabilities)) if stabilities else 10.0
    stability = _clip100(100 - (wobble - 8) * 100 / 45)

    # Phrases (breath): runs of singing separated by >= 0.35 s silence
    phrases, run, gap = [], 0, 0
    gap_frames = int(0.35 * FPS)
    for v in voiced:
        if v:
            run += 1 + (gap if 0 < gap < gap_frames else 0)
            gap = 0
        else:
            gap += 1
            if gap >= gap_frames and run:
                phrases.append(run / FPS)
                run = 0
    if run:
        phrases.append(run / FPS)

    loud = track.rms_db[voiced]
    dyn_range = float(np.percentile(loud, 95) - np.percentile(loud, 10))
    dyn_steady = float(np.std(loud))

    vib_pct = 100 * len(vibratos) / long_notes if long_notes else 0.0
    vib_rate = float(np.mean([v[0] for v in vibratos])) if vibratos else None
    vib_depth = float(np.mean([v[1] for v in vibratos])) if vibratos else None

    in_tune_pct = 100 * np.mean([abs(e) <= 25 for e in abs_errs])
    overall = _clip100(0.6 * accuracy + 0.3 * stability + 0.1 * min(100, in_tune_pct))

    tips = _tips(accuracy, mean_signed, stability, notes, signed_errs, phrases, vib_pct, vib_rate,
                 dyn_steady, low, high)

    return {
        "mode": "freestyle",
        "scores": {"overall": round(overall), "accuracy": round(accuracy), "stability": round(stability),
                   "in_tune_pct": round(float(in_tune_pct))},
        "range": {"low": midi_to_name(low), "high": midi_to_name(high),
                  "low_midi": round(float(low), 2), "high_midi": round(float(high), 2),
                  "semitones": int(round(high - low))},
        "voice_type": guess_voice_type(low, high),
        "key": {"name": key_name, "confidence": round(key_conf, 2)},
        "intonation": {"avg_cents_off": round(mean_abs, 1), "tendency_cents": round(mean_signed, 1)},
        "vibrato": {"present_pct": round(vib_pct), "rate_hz": vib_rate and round(vib_rate, 1),
                    "depth_cents": vib_depth and round(vib_depth)},
        "phrases": {"count": len(phrases), "longest_s": round(max(phrases), 1) if phrases else 0,
                    "average_s": round(float(np.mean(phrases)), 1) if phrases else 0},
        "dynamics": {"range_db": round(dyn_range, 1), "steadiness_db": round(dyn_steady, 1)},
        "duration_s": round(float(track.times[-1]) if len(track.times) else 0, 1),
        "notes": note_rows,
        "pitch_curve": {"fps": FPS, "midi": curve_to_list(midi)},
        "tips": tips,
    }


def _tips(accuracy, mean_signed, stability, notes, signed_errs, phrases, vib_pct, vib_rate,
          dyn_steady, low, high) -> list[dict]:
    tips = []

    def add(kind, title, text):
        tips.append({"kind": kind, "title": title, "text": text})

    if accuracy >= 85:
        add("good", "Great pitch", "Your notes are landing very close to the center of the pitch. Keep it up!")
    if mean_signed <= -15:
        add("fix", "You tend to sing flat",
            f"On average you are {abs(mean_signed):.0f} cents under the note. Think of the note slightly 'higher' "
            "before you sing it, keep your breath support steady to the end of phrases, and lift your soft palate "
            "(the feeling of the start of a yawn).")
    elif mean_signed >= 15:
        add("fix", "You tend to sing sharp",
            f"On average you are {mean_signed:.0f} cents above the note. You may be pushing too much air or "
            "tensing up. Relax your jaw and neck, and sing a little softer on high notes.")

    # High vs low notes
    if len(notes) >= 6:
        pitches = np.array([n.midi for n in notes[:len(signed_errs)]])
        errs = np.array(signed_errs[:len(pitches)])
        hi_mask = pitches >= np.percentile(pitches, 75)
        if hi_mask.sum() >= 2 and np.mean(errs[hi_mask]) < -20:
            add("fix", "High notes go flat",
                "Your highest notes drop under pitch. Don't reach up with your chin; keep the larynx relaxed and "
                "give those notes more breath support. Lip trills sliding up to those notes help a lot.")
        lo_mask = pitches <= np.percentile(pitches, 25)
        if lo_mask.sum() >= 2 and np.mean(np.abs(errs[lo_mask])) > 30:
            add("fix", "Low notes are unsteady",
                "Low notes are drifting. Don't push them louder; let them be lighter and speak-like.")

    if stability < 60:
        add("fix", "Shaky held notes",
            "Your pitch wobbles while holding notes. Practice holding one note for 8 seconds on 'ah' at a "
            "comfortable volume while watching the live pitch line stay flat.")
    elif stability >= 85:
        add("good", "Steady notes", "You hold notes steadily. That shows good breath control.")

    if vib_pct >= 30 and vib_rate:
        if 4.5 <= vib_rate <= 7:
            add("good", "Natural vibrato", f"You have a healthy vibrato at about {vib_rate:.1f} wobbles per second.")
        elif vib_rate > 7:
            add("fix", "Fast vibrato", "Your vibrato is fast and tight. That often means throat tension, "
                "so relax and let the note float.")

    if phrases and max(phrases) < 4 and len(phrases) >= 3:
        add("fix", "Short breaths", "Your sung phrases are short. Breathe low into your belly before each phrase "
            "and practice long hisses ('ssss') for 20+ seconds to build breath control.")

    if dyn_steady > 9:
        add("fix", "Volume jumps around", "Your loudness changes a lot. Aim for an even, comfortable volume first, "
            "then add loud and soft on purpose.")

    span = high - low
    if span < 7:
        add("info", "Explore your range", "You only used a small range. Try sirens (sliding 'woo' from low to high) "
            "to warm up and discover more notes.")

    if not any(t["kind"] == "fix" for t in tips):
        add("info", "Next step", "Pick a song and see how close you get to a real singer, note by note.")
    return tips
