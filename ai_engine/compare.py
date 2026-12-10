"""Compare a user's performance to a song's reference melody, note by note."""
import numpy as np

from freestyle import AnalysisError
from music import midi_to_name
from pitch import FPS, PitchTrack, curve_to_list, list_to_curve
from voice import find_key, fold, wrap_key

HIT_CENTS = 50
MAX_LAG_S = 0.75  # absorbs device latency incl. Bluetooth headphones
TIMING_OK_S = 0.15


def _user_on_song_grid(user: PitchTrack, offset_s: float, n: int) -> np.ndarray:
    """user curve re-indexed so index k corresponds to song time k / FPS."""
    out = np.full(n, np.nan)
    shift = int(round(offset_s * FPS))
    src = user.midi
    for k0 in range(n):
        j = k0 + shift
        if 0 <= j < len(src):
            out[k0] = src[j]
    return out


def _best_lag(ref: np.ndarray, usr: np.ndarray, max_lag: int) -> int:
    """Lag (frames) to add to user indices that best matches the reference (octave-agnostic)."""
    best_lag, best_score = 0, -1.0
    for lag in range(-max_lag, max_lag + 1):
        if lag >= 0:
            r, u = ref[: len(ref) - lag], usr[lag:]
        else:
            r, u = ref[-lag:], usr[: len(usr) + lag]
        both = ~np.isnan(r) & ~np.isnan(u)
        if both.sum() < FPS:  # need at least ~1 s overlap
            continue
        d = fold(u[both] - r[both])
        d = fold(d - np.median(d))  # ignore a constant flat/sharp tuning offset
        score = np.mean(np.abs(d) < 0.5) * both.sum() * (1 - 0.002 * abs(lag))  # prefer small lags on ties
        if score > best_score:
            best_lag, best_score = lag, score
    return best_lag


def compare_to_song(melody: dict, user: PitchTrack, offset_s: float = 0.0, sung_until_s: float | None = None,
                    sung_from_s: float = 0.0, hit_cents: float = HIT_CENTS, key_shift: int = 0, free_key: bool = False) -> dict:
    """
    melody: {"fps", "curve": [...], "notes": [{start, end, midi}]}
    offset_s: song time 0 happened `offset_s` seconds after the recording started.
    sung_until_s: song time when the user stopped (only notes before it are scored).
    sung_from_s: song time where the user started (for practicing a section).
    hit_cents: how far from the singer's pitch still counts as a hit.
    key_shift: semitones the music was moved. The singer's notes move with it.
    free_key: no music was playing, so any key is right. Find the one that was sung and judge in that.
    """
    if user.voiced_seconds < 1.0:
        raise AnalysisError("We couldn't hear you singing. Check your microphone, sing a bit louder, "
                            "and make sure you're wearing headphones.")
    ref = list_to_curve(melody["curve"]) + key_shift
    n = len(ref)
    usr = _user_on_song_grid(user, offset_s, n)

    max_lag = int(MAX_LAG_S * FPS)
    lag = _best_lag(ref, usr, max_lag)
    if lag:
        usr = _user_on_song_grid(user, offset_s + lag / FPS, n)

    away, follows = find_key(ref, usr)  # how far from the music you sang, and how well you followed the tune there
    moved = key_shift + (away if free_key else 0.0)
    ref = ref + (away if free_key else 0.0)

    if sung_until_s is None:
        voiced_idx = np.where(~np.isnan(usr))[0]
        sung_until_s = (voiced_idx[-1] / FPS + 1.0) if len(voiced_idx) else 0
    # Start scoring where the user actually started singing: the separated "vocals" of an intro
    # sometimes contain instrument bleed, and nobody should lose points for staying silent there.
    voiced_idx = np.where(~np.isnan(usr))[0]
    first_sung = voiced_idx[0] / FPS if len(voiced_idx) else 0.0
    start_from = max(sung_from_s - 0.05, first_sung - 1.0)
    notes = [{**nt, "midi": nt["midi"] + moved} for nt in melody["notes"]
             if nt["end"] > start_from and nt["start"] < sung_until_s - 0.1]
    if not notes:
        raise AnalysisError("You stopped before the singer started. Sing along a bit longer.")

    octave_shift = _octave(ref, usr)
    rows = _judge(notes, usr - octave_shift, hit_cents)
    scores = _scores(rows)
    own_key = None if free_key else _own_key(notes, ref, usr, hit_cents, away, follows, key_shift)
    sung_rows = [r for r in rows if r["verdict"] != "missed"]
    weak = _weak_sections(rows)

    return {
        "mode": "song",
        "scores": {k: round(v) for k, v in scores.items()},
        "counts": {
            "total": len(rows), "hit": sum(r["verdict"] == "hit" for r in rows),
            "flat": sum(r["verdict"] == "flat" for r in rows),
            "sharp": sum(r["verdict"] == "sharp" for r in rows),
            "missed": sum(r["verdict"] == "missed" for r in rows),
        },
        "hit_cents": hit_cents,
        "octave_shift": octave_shift,
        "key_shift": key_shift,
        "free_key": round(float(away), 2) if free_key else None,
        "own_key": own_key,
        "latency_ms": round((offset_s + lag / FPS) * 1000),
        "fine_lag_ms": round(lag / FPS * 1000),
        "sung_until": round(float(sung_until_s), 2),
        "sung_from": round(float(sung_from_s), 2),
        "notes": rows,
        "user_curve": {"fps": FPS, "midi": curve_to_list(usr)},
        "practice_sections": weak,
        "tips": _tips(rows, sung_rows, octave_shift, scores["pitch"], scores["timing"], scores["stability"], weak,
                      own_key, away if free_key else None),
    }


def _octave(ref: np.ndarray, usr: np.ndarray) -> int:
    both = ~np.isnan(ref) & ~np.isnan(usr)
    return int(12 * np.round(np.median(usr[both] - ref[both]) / 12)) if both.sum() >= FPS // 2 else 0


def _own_key(notes, ref, usr, hit_cents, away, follows, key_shift) -> dict | None:
    """The tune was right but in another key than the music. Say so, and what it is worth in that key."""
    steps = int(round(away))
    both = ~np.isnan(ref) & ~np.isnan(usr)
    # music sits on whole steps: being 70 cents under it the whole time is singing flat, not another key
    if steps == 0 or abs(away - steps) > 0.3 or follows < 0.45 or follows - float(np.mean(np.abs(fold(usr[both] - ref[both])) < 0.5)) < 0.25:
        return None
    there = [{**nt, "midi": nt["midi"] + away} for nt in notes]
    scores = _scores(_judge(there, usr - _octave(ref + away, usr), hit_cents))
    return {"steps": steps, "key_shift": wrap_key(key_shift + steps), "overall": round(scores["overall"])}


def _judge(notes: list[dict], usr_cmp: np.ndarray, hit_cents: float) -> list[dict]:
    """One row per note of the singer. usr_cmp is the voice in the singer's octave."""
    rows = []
    prev_round = None
    for idx, nt in enumerate(notes):
        i0, i1 = int(round(nt["start"] * FPS)), int(round(nt["end"] * FPS))
        i1 = max(i1, i0 + 1)
        dur = nt["end"] - nt["start"]
        window = usr_cmp[i0:i1]
        voiced_frac = float(np.mean(~np.isnan(window))) if len(window) else 0.0
        target = nt["midi"]
        row = {"i": idx, "start": nt["start"], "end": nt["end"], "note": midi_to_name(target),
               "target_midi": round(target, 2)}

        if voiced_frac < 0.3:
            row.update(verdict="missed", cents=None, timing=None)
        else:
            skip = min(int(0.1 * FPS), len(window) // 4)
            body = window[skip:]
            body = body[~np.isnan(body)]
            if len(body) == 0:
                body = window[~np.isnan(window)]
            sung = float(np.median(body))
            err = (sung - target) * 100
            if abs(err) > 900:  # a different octave just for this note; forgive the octave
                err = float(fold((sung - target)) * 100)
            verdict = "hit" if abs(err) <= hit_cents else ("flat" if err < 0 else "sharp")

            timing = None
            cur_round = round(target)
            if cur_round != prev_round:  # onset only measurable when the pitch changes
                # (the look-back window can't start before the previous note ended)
                prev_end = int(round(notes[idx - 1]["end"] * FPS)) if idx else 0
                s0 = max(0, i0 - int(0.35 * FPS), prev_end)
                seg = usr_cmp[s0:i1]
                # within ~half a semitone, so a neighbouring note isn't mistaken for this one
                close = np.where(~np.isnan(seg) & (np.abs(seg - target) < 0.6))[0]
                if len(close):
                    timing = round((s0 + close[0]) / FPS - nt["start"], 3)
            row.update(verdict=verdict, cents=round(err, 1), sung_note=midi_to_name(sung),
                       timing=timing, stability=round(float(np.std(body) * 100), 1) if len(body) > 3 else None)
        row["duration"] = round(dur, 3)
        prev_round = round(target)
        rows.append(row)

    return rows


def _scores(rows: list[dict]) -> dict:
    sung_rows = [r for r in rows if r["verdict"] != "missed"]
    durs = np.array([r["duration"] for r in rows])
    if sung_rows:
        errs = np.array([abs(r["cents"]) for r in sung_rows])
        w = np.array([r["duration"] for r in sung_rows])
        per_note = np.clip(100 - (errs - 10) * 100 / 190, 0, 100)  # <=10c -> 100, >=200c -> 0
        pitch_score = float(np.average(per_note, weights=w))
        timed = [r["timing"] for r in sung_rows if r["timing"] is not None]
        timing_score = 100 * float(np.mean([abs(t) <= TIMING_OK_S for t in timed])) if timed else 100.0
        stab = [r["stability"] for r in sung_rows if r.get("stability") is not None and r["duration"] >= 0.4]
        stability_score = float(np.clip(100 - (np.median(stab) - 10) * 100 / 50, 0, 100)) if stab else 100.0
    else:
        pitch_score = timing_score = stability_score = 0.0
    notes_hit = 100 * sum(r["verdict"] == "hit" for r in rows) / len(rows)
    completion = 100 * float(durs[[r["verdict"] != "missed" for r in rows]].sum() / durs.sum())
    overall = 0.40 * pitch_score + 0.25 * notes_hit + 0.15 * timing_score + 0.10 * completion + 0.10 * stability_score
    return {"overall": overall, "pitch": pitch_score, "notes_hit": notes_hit, "timing": timing_score,
            "completion": completion, "stability": stability_score}


def _weak_sections(rows, window_s=10.0):
    """Up to 3 non-overlapping ~10 s windows with the lowest hit rate."""
    if not rows:
        return []
    end = rows[-1]["end"]
    candidates = []
    t = 0.0
    while t < end:
        inside = [r for r in rows if t <= r["start"] < t + window_s]
        if len(inside) >= 4:
            rate = sum(r["verdict"] == "hit" for r in inside) / len(inside)
            candidates.append((rate, t, len(inside)))
        t += window_s / 2
    candidates.sort()
    picked = []
    for rate, start, count in candidates:
        if rate >= 0.6:
            break
        if all(abs(start - p["start"]) >= window_s for p in picked):
            picked.append({"start": round(start, 1), "end": round(min(end, start + window_s), 1),
                           "hit_pct": round(rate * 100)})
        if len(picked) == 3:
            break
    return sorted(picked, key=lambda p: p["start"])


def _fmt_t(s):
    return f"{int(s // 60)}:{int(s % 60):02d}"


def steps_text(n: int) -> str:
    """-3 -> '3 steps lower'"""
    return f"{abs(n)} {'step' if abs(n) == 1 else 'steps'} {'lower' if n < 0 else 'higher'}"


def _tips(rows, sung_rows, octave_shift, pitch_score, timing_score, stability_score, weak=(), own_key=None, free_key=None):
    tips = []

    def add(kind, title, text):
        tips.append({"kind": kind, "title": title, "text": text})

    if own_key:
        add("key", f"You sang it {steps_text(own_key['steps'])}",
            f"You followed the tune, but {steps_text(own_key['steps'])} than the music, so most notes counted as off. "
            f"In your own key this take is worth {own_key['overall']}. Move the song's key, and the music comes to you.")
        return tips
    if free_key is not None and abs(round(free_key)) >= 1:
        add("info", f"Your key was {steps_text(round(free_key))}",
            "You sang without music, so any key is right. You were scored in yours.")
    if octave_shift:
        direction = "lower" if octave_shift < 0 else "higher"
        add("info", f"You sang an octave {direction}",
            f"That's completely fine. You were scored in your own octave.")

    if not sung_rows:
        add("fix", "We didn't hear you on the notes", "Sing along while the song plays and wear headphones.")
        return tips

    errs = np.array([r["cents"] for r in sung_rows])
    tendency = float(np.median(errs))
    hit_rate = sum(r["verdict"] == "hit" for r in rows) / len(rows)
    if pitch_score >= 85 and hit_rate >= 0.85:
        add("good", "Great pitch match", "You're matching the singer's notes very closely.")
    if tendency <= -20:
        add("fix", "You're mostly flat",
            f"Most of your notes are about {abs(tendency):.0f} cents under the singer. Listen carefully to each note "
            "before singing it, support your breath, and aim slightly higher.")
    elif tendency >= 20:
        add("fix", "You're mostly sharp",
            f"Most of your notes are about {tendency:.0f} cents above the singer. Relax and use a little less push.")

    if weak and abs(tendency) < 20:
        # mostly fine, but one passage slips: name it
        w = min(weak, key=lambda x: x["hit_pct"])
        there = [r["cents"] for r in sung_rows if w["start"] <= r["start"] < w["end"]]
        where = f"{_fmt_t(w['start'])} to {_fmt_t(w['end'])}"
        if len(there) >= 3 and abs(np.median(there)) > 50:
            m = float(np.median(there))
            add("fix", f"You slip at {_fmt_t(w['start'])}",
                f"From {where} you sang about {abs(m) / 100:.1f} semitones too {'low' if m < 0 else 'high'}. Listen to that "
                "part once without singing, find its first note, then practice only that part.")
        else:
            add("fix", f"Learn the part at {_fmt_t(w['start'])}",
                f"You hit {w['hit_pct']}% of the notes from {where}. Practice only that part until it feels easy.")

    targets = np.array([r["target_midi"] for r in sung_rows])
    if len(sung_rows) >= 8:
        hi = targets >= np.percentile(targets, 80)
        if hi.sum() >= 3 and np.mean(errs[hi]) < -30:
            add("fix", "High notes fall short",
                f"Your highest notes (around {midi_to_name(np.percentile(targets, 90))}) come out flat. Practice them "
                "slowly on a lip trill or 'ng' sound, then add the words.")
        lo = targets <= np.percentile(targets, 20)
        if lo.sum() >= 3 and np.mean(np.abs(errs[lo])) > 60:
            add("fix", "Low notes are off",
                f"Your lowest notes (around {midi_to_name(np.percentile(targets, 10))}) are off pitch. Sing them lighter "
                "and don't press down with your throat.")

    timed = [r["timing"] for r in sung_rows if r["timing"] is not None]
    if len(timed) >= 5:
        med = float(np.median(timed))
        if med > 0.12:
            add("fix", "You come in late",
                f"You start notes about {med*1000:.0f} ms after the singer. Breathe before the phrase starts so "
                "you're ready to sing exactly on the beat.")
        elif med < -0.12:
            add("fix", "You rush ahead", "You tend to start notes before the singer. Listen to the beat and wait for it.")
        elif timing_score >= 80:
            add("good", "Good timing", "You're coming in right with the singer.")

    missed = [r for r in rows if r["verdict"] == "missed"]
    if len(missed) >= max(3, 0.2 * len(rows)):
        add("fix", "Missed notes",
            f"You skipped {len(missed)} notes. Learn the melody by listening a few times, and "
            "choose the backing with the singer so you can follow along.")

    big = [r for r in sung_rows if abs(r["cents"]) > 150]
    if len(big) >= 3:
        r0 = big[0]
        add("fix", "Some wrong notes",
            f"{len(big)} notes were more than a semitone away (first one at {_fmt_t(r0['start'])}: you sang "
            f"{r0['sung_note']}, the song has {r0['note']}). Replay those parts and match them slowly.")

    if stability_score < 60:
        add("fix", "Shaky long notes", "Your long notes wobble. Keep steady air flowing all the way to the end of the note.")

    if not any(t["kind"] == "fix" for t in tips):
        add("info", "Level up", "Try it with music only, or pick a harder song with bigger jumps.")
    return tips
