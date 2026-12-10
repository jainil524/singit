import numpy as np
import pytest

import lyrics as ly


def test_parse_lrc_handles_multi_stamps_and_order():
    text = "[ar: Someone]\n[00:12.50] Second line\n[00:05.00][01:05.00] Chorus line\n[00:20] Third\nno stamp here"
    lines = ly.parse_lrc(text)
    assert [l["start"] for l in lines] == [5.0, 12.5, 20.0, 65.0]
    assert lines[0]["text"] == "Chorus line"
    assert ly.is_lrc(text) and not ly.is_lrc("just some words\nmore words")


@pytest.mark.parametrize("title,expected", [
    ("Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster)", ("Rick Astley", "Never Gonna Give You Up")),
    ("Adele – Hello [Official Music Video]", ("Adele", "Hello")),
    ("Ed Sheeran - Perfect ft. Beyoncé", ("Ed Sheeran", "Perfect")),
    ("Arijit Singh - Kesariya (Full Video Song)", ("Arijit Singh", "Kesariya")),
    ("The Buggles - Video Killed the Radio Star", ("The Buggles", "Video Killed the Radio Star")),
])
def test_guess_query(title, expected):
    assert ly.guess_query({"title": title}) == expected


def test_pipe_style_title():
    meta = {"title": "Tumhe Jo Maine Dekha Lyrical Video | Main Hoon Na |Abhijeet,Shreya Ghosal|Shahrukh Khan,Sushmita Sen",
            "artist": "T-Series Bollywood Classics"}
    c = ly.candidate_queries(meta)
    assert c[0] == ("Abhijeet", "Tumhe Jo Maine Dekha")
    assert ("", "Tumhe Jo Maine Dekha") in c


def test_guess_query_prefers_youtube_music_metadata():
    assert ly.guess_query({"title": "whatever", "track": "Hello", "artist_name": "Adele"}) == ("Adele", "Hello")


def _melody_with_phrases(phrase_starts, phrase_len=3.0, total=60.0, fps=50.0):
    n = int(total * fps)
    curve = [None] * n
    notes = []
    for s in phrase_starts:
        for k in range(int(s * fps), min(n, int((s + phrase_len) * fps))):
            curve[k] = 60.0
        notes.append({"start": s, "end": s + phrase_len, "midi": 60.0})
    return {"fps": fps, "curve": curve, "notes": notes}


def test_align_offset_finds_video_intro_shift():
    phrases = [10, 15, 20, 25, 30, 35, 40]
    melody = _melody_with_phrases(phrases)
    # lyrics file timed for the studio track, which starts 6.4 s earlier than this video
    lines = [{"start": p - 6.4, "text": f"line {i}"} for i, p in enumerate(phrases)]
    assert abs(ly.align_offset(lines, melody) - 6.4) <= 0.1


def test_align_offset_zero_when_already_aligned():
    phrases = [8, 13, 19, 24, 31, 37]
    melody = _melody_with_phrases(phrases, phrase_len=2.5)
    lines = [{"start": p, "text": "x"} for p in phrases]
    assert abs(ly.align_offset(lines, melody)) <= 0.1


def test_spread_plain_text_follows_phrases():
    melody = _melody_with_phrases([5, 10, 15, 20])
    out = ly.spread_plain("one\ntwo\n\nthree\nfour", melody)
    assert [l["start"] for l in out] == [5, 10, 15, 20]


def test_finish_lines_caps_long_gaps():
    out = ly.finish_lines([{"start": 1, "text": "a"}, {"start": 30, "text": "b"}, {"start": 31, "text": ""}], 40)
    assert out[0]["end"] == 9.0 and len(out) == 2


# ---------- API with a fake LRCLIB ----------

FAKE_LRC = "\n".join(f"[00:{int(s):02d}.00] Line {i}" for i, s in enumerate([1, 3, 5, 7, 9]))


@pytest.fixture()
def lyrics_client(tmp_path, monkeypatch):
    import main
    from fastapi.testclient import TestClient
    from songs import SongStore
    from tests.test_compare_songs_api import MELODY, fake_separator, wait_ready
    from tests.synth import tone, wav_bytes

    calls = []

    def fake_get(path, params):
        calls.append((path, params))
        if path == "search":
            return [{"id": 7, "artistName": "Tester", "trackName": "My Song", "duration": 12.0,
                     "syncedLyrics": FAKE_LRC, "plainLyrics": "Line 0"}]
        if path == "get/7":
            return {"id": 7, "artistName": "Tester", "trackName": "My Song", "syncedLyrics": FAKE_LRC}
        raise ly.LyricsError("not found")

    monkeypatch.setattr(ly, "_get", fake_get)
    main.store = SongStore(tmp_path, separator=fake_separator)
    client = TestClient(main.app)
    r = client.post("/api/songs/upload", files={"file": ("Tester - My Song.wav", wav_bytes(tone(MELODY, gap=0.08)), "audio/wav")})
    meta = wait_ready(client, r.json()["id"])
    assert meta["status"] == "ready", meta
    return client, meta["id"], calls


def test_lyrics_fetched_automatically(lyrics_client):
    client, song_id, calls = lyrics_client
    body = client.get(f"/api/songs/{song_id}/lyrics").json()
    assert body["found"] and body["synced"]
    assert [l["text"] for l in body["lines"]] == [f"Line {i}" for i in range(5)]
    assert calls[0][1]["track_name"] == "My Song" and calls[0][1]["artist_name"] == "Tester"


def test_lyrics_offset_paste_and_remove(lyrics_client):
    client, song_id, _ = lyrics_client
    r = client.put(f"/api/songs/{song_id}/lyrics/offset", json={"offset": 1.5})
    assert r.json()["offset"] == 1.5
    pasted = client.put(f"/api/songs/{song_id}/lyrics", json={"text": "hello there\nsecond line\nthird"}).json()
    assert pasted["found"] and not pasted["synced"] and len(pasted["lines"]) == 3
    assert client.put(f"/api/songs/{song_id}/lyrics", json={"lrclib_id": 7}).json()["synced"]
    assert client.delete(f"/api/songs/{song_id}/lyrics").status_code == 200
    gone = client.get(f"/api/songs/{song_id}/lyrics").json()
    assert gone["found"] is False  # removed stays removed (no automatic re-fetch)
    assert client.put(f"/api/songs/{song_id}/lyrics", json={}).status_code == 400
