"""Your voice: the voice test, the range that grows with practice, and the key that suits a song."""
import json

import numpy as np
import pytest

from freestyle import AnalysisError
from pitch import FPS, PitchTrack
from tests.synth import tone, wav_bytes
from tests.test_compare_songs_api import MELODY, client, fake_separator, wait_ready  # noqa: F401
from voice import find_key, fits, grow, histogram, profile_from_takes, profile_from_test, suggest, wrap_key


def track(midis):
    """A pitch track from (midi or None, seconds) pairs, with a little natural wobble."""
    rng = np.random.default_rng(3)
    m = np.concatenate([np.full(int(s * FPS), np.nan if v is None else v, float) for v, s in midis])
    m = m + np.where(np.isnan(m), 0, rng.normal(0, 0.08, len(m)))
    return PitchTrack(np.arange(len(m)) / FPS, m, np.zeros(len(m)))


def slide(a, b, seconds):
    return [(a + (b - a) * i / 10, seconds / 10) for i in range(11)]


def test_voice_test_finds_the_range():
    low = slide(52, 41, 4) + [(41, 1.2), (None, 1)]          # down to F2, held
    high = slide(45, 65, 4) + [(65, 1.0), (None, 1)]         # up to F4, held
    easy = [(m, 0.5) for m in (48, 50, 52, 53, 55, 53, 52, 50, 48, 47, 48, 50)]
    p = profile_from_test(track(low + high + easy), [7.2, 13.2])
    assert abs(p["low"] - 41) < 0.4 and abs(p["high"] - 65) < 0.4
    assert p["comfy_low"] >= 41 and p["comfy_high"] <= 65 and p["comfy_high"] - p["comfy_low"] >= 7
    assert p["low_name"] == "F2" and p["source"] == "test"


def test_a_tracking_slip_an_octave_down_is_not_a_low_note():
    low = slide(52, 45, 3) + [(45, 1.0), (33, 0.5), (None, 1)]   # 33 alone, far from anything sung: a slip
    high = slide(48, 64, 3) + [(64, 1.0)]
    p = profile_from_test(track(low + high), [5.5, 99])
    assert abs(p["low"] - 45) < 0.4


def test_too_little_for_a_range():
    with pytest.raises(AnalysisError):
        profile_from_test(track([(50, 3)]), [1, 2])
    with pytest.raises(AnalysisError):
        profile_from_test(track([(50, 3), (52, 3)]), [3, 6])


def test_range_grows_with_practice():
    p = {"low": 45.0, "high": 64.0, "comfy_low": 48.0, "comfy_high": 60.0, "at": 1}
    once = [{"66": 5.0, "65": 5.0}]
    assert grow(p, once) is p                                   # one take is not enough
    twice = [{"65": 1.5, "66": 0.2}, {"65": 1.0, "66": 3.0}]
    g = grow(p, twice)
    assert g["high"] == 65 and g["low"] == 45 and g["comfy_high"] == 60 and g["grown"]


def test_profile_from_takes_needs_enough_singing():
    assert profile_from_takes([{"50": 3.0}]) is None
    p = profile_from_takes([{str(m): 2.0 for m in range(45, 60)}])
    assert 45 <= p["low"] <= 46 and 58 <= p["high"] <= 59 and p["source"] == "takes"


def test_stray_notes_far_above_are_ignored():
    sung = {str(m): 2.0 for m in range(48, 67)}
    sung.update({"76": 0.4, "78": 0.35})       # the song leaking into the microphone
    p = profile_from_takes([sung])
    assert p["high"] <= 66


def test_histogram():
    assert histogram([None, 50.2, 49.9, 61.6]) == {"50": round(2 / FPS, 2), "62": round(1 / FPS, 2)}


def test_suggested_key_moves_a_high_song_down():
    # too high as written, and an octave down still above the comfortable zone
    notes = [{"start": i, "end": i + 0.9, "midi": m} for i, m in enumerate([66, 68, 70, 71, 72, 71, 70, 68, 66, 64])]
    baritone = {"low": 45.0, "high": 60.0, "comfy_low": 48.0, "comfy_high": 57.0}
    f = fits(notes, baritone)
    assert [x["shift"] for x in f] == list(range(-6, 7))
    assert next(x for x in f if x["shift"] == 0)["strain"] > 0.05
    k = suggest(f)
    assert -6 <= k <= -1
    assert next(x for x in f if x["shift"] == k)["inside"] == 100
    # a song that already fits stays where it is
    easy = [{**n, "midi": n["midi"] - 15} for n in notes]
    assert suggest(fits(easy, baritone)) == 0


def test_find_key():
    ref = np.array([60, 62, 64, 65, 67, 65, 64, 62] * 30, float)
    for k in (-5, -2.3, 0, 3):
        sung = ref + k - 12 + np.random.default_rng(1).normal(0, 0.15, len(ref))
        away, share = find_key(ref, sung)
        assert abs(away - k) < 0.15 and share > 0.9
    assert wrap_key(7) == -5 and wrap_key(-7) == 5 and wrap_key(6) == -6


# ---------- through the API ----------

def test_voice_and_key_api(client):  # noqa: F811
    assert client.get("/api/voice").json() == {"voice": None}
    y = np.concatenate([tone(slide(52, 41, 4) + [(41, 1.2)]), tone(slide(45, 65, 4) + [(65, 1.0)]),
                        tone([(m, 0.5) for m in (48, 50, 52, 53, 55, 53, 52, 50, 48, 47)])])
    r = client.post("/api/voice", files={"audio": ("v.wav", wav_bytes(y), "audio/wav")}, data={"marks": json.dumps([5.2, 10.2])})
    assert r.status_code == 200, r.text
    v = r.json()["voice"]
    assert abs(v["low"] - 41) < 0.6 and abs(v["high"] - 65) < 0.6

    song_id = wait_ready(client, client.post("/api/songs/upload", files={"file": ("A - B.wav", wav_bytes(tone(MELODY, gap=0.08)), "audio/wav")}).json()["id"])["id"]
    k = client.get(f"/api/songs/{song_id}/key").json()
    assert k["shift"] == 0 and k["ready"] and len(k["fits"]) == 13 and k["suggested"] is not None
    assert client.put(f"/api/songs/{song_id}/key", json={"shift": 9}).status_code == 400
    k = client.put(f"/api/songs/{song_id}/key", json={"shift": -3}).json()
    assert k["shift"] == -3 and client.get(f"/api/songs/{song_id}").json()["key_shift"] == -3

    assert client.delete("/api/voice").json() == {"voice": None}
    assert client.get(f"/api/songs/{song_id}/key").json()["fits"] is None
