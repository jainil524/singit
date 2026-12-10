import time

import numpy as np
import pytest

from compare import compare_to_song
from freestyle import AnalysisError
from pitch import SR, curve_to_list, segment_notes, track_pitch
from tests.synth import tone, wav_bytes

MELODY = [(None, 1.0)] + [(m, 0.5) for m in [60, 62, 64, 65, 67, 65, 64, 62, 60, 64, 67, 72, 67, 64, 60, 62]]


def make_melody(seq=MELODY):
    tr = track_pitch(tone(seq, gap=0.08))
    notes = segment_notes(tr.times, tr.midi, min_dur=0.1)
    return {"fps": 50.0, "curve": curve_to_list(tr.midi),
            "notes": [{"start": n.start, "end": n.end, "midi": n.midi} for n in notes]}


@pytest.fixture(scope="module")
def melody():
    return make_melody()


def user_track(transpose=0.0, cents=0.0, lead_silence=0.0, cut_after=None):
    seq = [(None, lead_silence)] if lead_silence else []
    seq += [(None if m is None else m + transpose, d) for m, d in MELODY]
    y = tone(seq, gap=0.08, cents_off=cents, seed=3)
    if cut_after is not None:
        y = y[: int((cut_after + lead_silence) * SR)]
    return track_pitch(y)


def test_identical_scores_near_100(melody):
    r = compare_to_song(melody, user_track())
    assert r["scores"]["overall"] >= 95
    assert r["counts"]["hit"] == r["counts"]["total"]


def test_octave_lower_is_forgiven(melody):
    r = compare_to_song(melody, user_track(transpose=-12))
    assert r["octave_shift"] == -12
    assert r["scores"]["notes_hit"] >= 90
    assert any("octave" in t["title"].lower() for t in r["tips"])


def test_flat_singer(melody):
    r = compare_to_song(melody, user_track(cents=-70))
    assert r["counts"]["flat"] >= r["counts"]["total"] * 0.8
    assert any("flat" in t["title"].lower() for t in r["tips"])


def test_stopping_halfway_scores_only_sung_part(melody):
    r = compare_to_song(melody, user_track(cut_after=5.0), sung_until_s=5.0)
    assert all(n["start"] < 5.0 for n in r["notes"])
    assert r["counts"]["missed"] <= 1
    assert r["scores"]["overall"] >= 85


def test_latency_is_aligned(melody):
    # user recording started 0.6 s before the song, and the user is 0.2 s late on top of that
    r = compare_to_song(melody, user_track(lead_silence=0.8), offset_s=0.6)
    assert abs(r["fine_lag_ms"] - 200) <= 40
    assert r["counts"]["hit"] >= r["counts"]["total"] - 1


def test_silent_intro_not_counted_as_missed(melody):
    # user skips the first 4 notes (e.g. instrument bleed in an intro) and sings the rest
    seq = [(None, 1.0 + 4 * 0.58)] + [(m, d) for m, d in MELODY[5:]]
    tr = track_pitch(tone(seq, gap=0.08, seed=4))
    r = compare_to_song(melody, tr)
    assert r["counts"]["missed"] <= 2
    assert r["notes"][0]["start"] >= 2.0  # first 3 skipped notes not scored (1 s grace before first sung note)


def test_wrong_notes_detected(melody):
    r = compare_to_song(melody, user_track(transpose=2))  # whole tone too high
    assert r["counts"]["sharp"] >= r["counts"]["total"] * 0.8


def test_one_bad_passage_is_named():
    long_song = [(None, 1.0)] + [(m, 0.5) for m in [60, 62, 64, 65, 67, 65, 64, 62] * 8]
    mel = make_melody(long_song)
    sung = [long_song[0]] + [(m - 1.2 if 34 <= i < 50 else m, d) for i, (m, d) in enumerate(long_song[1:])]
    r = compare_to_song(mel, track_pitch(tone(sung, gap=0.08, seed=8)))
    fixes = [t for t in r["tips"] if t["kind"] == "fix"]
    assert fixes and "too low" in fixes[0]["text"]
    assert not any(t["title"] == "Great pitch match" for t in r["tips"])


def test_silence_raises(melody):
    from pitch import PitchTrack
    empty = PitchTrack(np.arange(100) / 50, np.full(100, np.nan), np.full(100, -80.0))
    with pytest.raises(AnalysisError):
        compare_to_song(melody, empty)


# ---------- song store + API ----------

def fake_separator(stereo, progress_cb):
    progress_cb(0.5)
    progress_cb(1.0)
    return stereo, stereo * 0.1  # "vocals" = whole file, instrumental = quiet copy


@pytest.fixture()
def client(tmp_path, monkeypatch):
    import main
    from songs import SongStore
    from fastapi.testclient import TestClient
    main.store = SongStore(tmp_path, separator=fake_separator)
    return TestClient(main.app)


def wait_ready(client, song_id, timeout=60):
    t0 = time.time()
    while time.time() - t0 < timeout:
        m = client.get(f"/api/songs/{song_id}").json()
        if m["status"] in ("ready", "error"):
            return m
        time.sleep(0.3)
    raise AssertionError("song never finished")


def test_upload_song_and_score(client):
    song = wav_bytes(tone(MELODY, gap=0.08))
    r = client.post("/api/songs/upload", files={"file": ("my song.wav", song, "audio/wav")})
    assert r.status_code == 200, r.text
    meta = wait_ready(client, r.json()["id"])
    assert meta["status"] == "ready", meta
    assert meta["title"] == "my song"
    assert client.get(f"/api/songs/{meta['id']}/audio/instrumental").status_code == 200
    mel = client.get(f"/api/songs/{meta['id']}/melody").json()
    assert len(mel["notes"]) >= 12

    user = wav_bytes(tone(MELODY, gap=0.08, seed=9))
    s = client.post(f"/api/songs/{meta['id']}/score", files={"audio": ("rec.wav", user, "audio/wav")},
                    data={"offset": "0", "sung_until": "12"})
    assert s.status_code == 200, s.text
    assert s.json()["scores"]["overall"] >= 90
    assert len(client.get("/api/songs").json()) == 1


def test_bad_inputs(client):
    assert client.post("/api/songs/youtube", json={"url": "https://example.com/x"}).status_code == 400
    assert client.post("/api/songs/upload", files={"file": ("notes.txt", b"x" * 5000, "text/plain")}).status_code == 400
    assert client.get("/api/songs/nope").status_code == 404
    bad = client.post("/api/freestyle", files={"audio": ("rec.webm", b"garbage" * 300, "audio/webm")})
    assert bad.status_code == 400 and "audio" in bad.json()["detail"].lower()


def test_corrupt_upload_ends_in_error(client):
    r = client.post("/api/songs/upload", files={"file": ("broken.mp3", b"\x00junk" * 1000, "audio/mpeg")})
    meta = wait_ready(client, r.json()["id"])
    assert meta["status"] == "error" and meta["error"]


def test_freestyle_endpoint(client):
    y = tone([(m, 0.6) for m in [57, 60, 64, 67, 64, 60]], gap=0.1)
    r = client.post("/api/freestyle", files={"audio": ("rec.wav", wav_bytes(y), "audio/wav")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["scores"]["accuracy"] >= 85 and body["range"]["low"] == "A3"
    quiet = client.post("/api/freestyle", files={"audio": ("rec.wav", wav_bytes(np.zeros(SR * 2, np.float32)), "audio/wav")})
    assert quiet.status_code == 422


# ---------- singing in your own key ----------

def test_another_key_with_music_is_explained(melody):
    """The tune was right, three steps lower than the music: say so, and say what it was worth there."""
    r = compare_to_song(melody, user_track(transpose=-3))
    assert r["scores"]["overall"] < 50
    assert r["own_key"] == {"steps": -3, "key_shift": -3, "overall": r["own_key"]["overall"]}
    assert r["own_key"]["overall"] >= 90
    assert r["tips"][0]["kind"] == "key" and "3 steps lower" in r["tips"][0]["title"]


def test_moved_music_scores_like_the_original(melody):
    """With the song moved down 5 steps, singing it there is perfect, and singing the old key is not."""
    r = compare_to_song(melody, user_track(transpose=-5), key_shift=-5)
    assert r["scores"]["overall"] >= 90 and r["own_key"] is None and r["key_shift"] == -5
    assert r["notes"][0]["target_midi"] == round(melody["notes"][0]["midi"] - 5, 2)
    assert compare_to_song(melody, user_track(), key_shift=-5)["scores"]["overall"] < 50


def test_without_music_any_key_is_right(melody):
    for k in (-6, -2.4, 1, 4.6):
        r = compare_to_song(melody, user_track(transpose=k), free_key=True)
        assert r["scores"]["overall"] >= 90, (k, r["scores"])
        assert abs(r["free_key"] - (k if k < 6 else k - 12)) < 0.2


def test_flat_is_not_another_key(melody):
    r = compare_to_song(melody, user_track(cents=-70))
    assert r["own_key"] is None
