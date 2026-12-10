"""Playlists, overlapping downloads, removal while preparing, saved takes, and the fast pitch decoder."""
import threading
import time

import librosa
import numpy as np
import pytest

import fast_viterbi
from songs import SongError, SongStore, display_names, playlist_id
from tests.synth import tone, wav_bytes
from tests.test_compare_songs_api import MELODY, client, fake_separator, wait_ready  # noqa: F401

PLAYLIST = "https://www.youtube.com/playlist?list=PLabcdefghij123"


def wait_for(check, timeout=40):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if check():
            return True
        time.sleep(0.05)
    return False


def fake_downloads(store, monkeypatch, delay=0.0, log=None):
    song = wav_bytes(tone(MELODY, gap=0.08))

    def download(song_id, url, d):
        if log is not None:
            log.append(("download", song_id, time.time()))
        time.sleep(delay)
        (d / "source.wav").write_bytes(song)

    monkeypatch.setattr(store, "_download", download)
    monkeypatch.setattr(store, "auto_lyrics", lambda song_id: None)


def test_fast_decoder_matches_librosa():
    y = tone([(57, 0.5), (None, 0.1), (64.4, 0.6), (60, 0.5)], vibrato_hz=5.5, vibrato_cents=40)
    kw = dict(fmin=65, fmax=1100, sr=16000, frame_length=1024, hop_length=320)
    fast = librosa.pyin(y, **kw)
    librosa.sequence.viterbi = fast_viterbi._original
    try:
        stock = librosa.pyin(y, **kw)
    finally:
        fast_viterbi.install()
    np.testing.assert_array_equal(fast[0], stock[0])
    np.testing.assert_array_equal(fast[1], stock[1])


@pytest.mark.parametrize("title,uploader,expected", [
    ("Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster)", "Rick Astley", ("Never Gonna Give You Up", "Rick Astley")),
    ("Tumhe Jo Maine Dekha Lyrical Video | Main Hoon Na |Abhijeet,Shreya Ghosal|Shahrukh Khan", "T-Series",
     ("Tumhe Jo Maine Dekha", "Abhijeet, Shreya Ghosal")),
    ("GUZARISH - SATINDER SARTAAJ | BHUSHAN KUMAR", "T-Series", ("Guzarish", "Satinder Sartaaj")),
    ("Aasman Ko Chukar", "Daler Mehndi", ("Aasman Ko Chukar", "Daler Mehndi")),
    ('"Tum Hi Ho" Aashiqui 2 Full Video Song | Aditya Roy Kapur', "T-Series", ("Tum Hi Ho", "T-Series")),
    ("Guru Randhawa: Lahore (Official Video) Bhushan Kumar", "T-Series", ("Lahore Bhushan Kumar", "Guru Randhawa")),
    ("Kaun Tujhe Full Video | M.S. DHONI", "T-Series", ("Kaun Tujhe", "T-Series")),
])
def test_display_names(title, uploader, expected):
    assert display_names({"title": title, "artist": uploader}) == expected


def test_playlist_id():
    assert playlist_id(PLAYLIST) == "PLabcdefghij123"
    assert playlist_id("https://www.youtube.com/watch?v=abcdefghijk&list=PLabcdefghij123") == "PLabcdefghij123"
    assert playlist_id("https://youtu.be/abcdefghijk") is None


def test_playlist_queues_songs_in_order(tmp_path, monkeypatch):
    store = SongStore(tmp_path, separator=fake_separator)
    fake_downloads(store, monkeypatch)
    entries = [{"id": f"video00000{i}", "title": f"Song {i}", "duration": 100} for i in range(3)]
    entries += [{"id": "toolong0000", "title": "Full concert", "duration": 9000}, {"id": "private0000", "title": "[Private video]"}]
    monkeypatch.setattr(store, "_list_playlist", lambda url: ("My mix", entries))
    r = store.start_playlist(PLAYLIST)
    assert (len(r["added"]), r["already"], r["skipped"], r["title"]) == (3, 0, 2, "My mix")
    assert [m["title"] for m in store.list()] == ["Song 0", "Song 1", "Song 2"]
    assert wait_for(lambda: all(m["status"] == "ready" for m in store.list()))
    again = store.start_playlist(PLAYLIST)
    assert (len(again["added"]), again["already"]) == (0, 3)
    with pytest.raises(SongError):
        store.start_playlist("https://youtu.be/abcdefghijk")


def test_next_song_downloads_while_current_one_separates(tmp_path, monkeypatch):
    release, log = threading.Event(), []

    def slow_separator(stereo, progress):
        release.wait(30)
        return fake_separator(stereo, progress)

    store = SongStore(tmp_path, separator=slow_separator)
    fake_downloads(store, monkeypatch, log=log)
    a, b = (store.start_youtube(f"https://youtu.be/video00000{i}") for i in range(2))
    try:
        assert wait_for(lambda: store.get(a)["status"] == "separating" and store.get(b)["status"] == "waiting")
    finally:
        release.set()
    assert wait_for(lambda: store.get(b)["status"] == "ready")


def test_removing_a_song_while_it_is_prepared_leaves_nothing_behind(tmp_path, monkeypatch):
    release = threading.Event()

    def slow_separator(stereo, progress):
        release.wait(30)
        return fake_separator(stereo, progress)

    store = SongStore(tmp_path, separator=slow_separator)
    fake_downloads(store, monkeypatch)
    a = store.start_youtube("https://youtu.be/video000001")
    b = store.start_youtube("https://youtu.be/video000002")
    assert wait_for(lambda: store.get(a)["status"] == "separating" and store.get(b)["status"] == "waiting")
    store.delete(a)
    release.set()
    assert wait_for(lambda: store.get(b)["status"] == "ready")  # the next one still gets done
    assert [m["id"] for m in store.list()] == [b]
    assert not (tmp_path / a).exists()


def test_scores_are_remembered(client):  # noqa: F811
    song = wav_bytes(tone(MELODY, gap=0.08))
    sid = client.post("/api/songs/upload", files={"file": ("a.wav", song, "audio/wav")}).json()["id"]
    wait_ready(client, sid)

    def sing(cents, until):
        rec = wav_bytes(tone(MELODY, gap=0.08, cents_off=cents, seed=5)[: int(until * 16000)])
        return client.post(f"/api/songs/{sid}/score", files={"audio": ("r.wav", rec, "audio/wav")},
                           data={"offset": "0", "sung_until": str(until)}).json()["take"]

    short = sing(0, 3)
    assert short["coverage"] < 0.5 and not short["is_best"]   # a perfect few seconds is not a best take
    weak = sing(-60, 11)
    assert weak["is_best"] and weak["previous_best"] is None
    good = sing(0, 11)
    assert good["is_best"] and good["previous_best"] == weak["overall"]
    meta = client.get(f"/api/songs/{sid}").json()
    assert meta["best"] == good["overall"] and meta["take_count"] == 3 and len(meta["takes"]) == 3
    assert meta["name"] == "a"


def test_unfinished_songs_resume_after_restart(tmp_path, monkeypatch):
    blocked = SongStore(tmp_path, separator=lambda *_: threading.Event().wait(60))
    fake_downloads(blocked, monkeypatch)
    ids = [blocked.start_youtube(f"https://youtu.be/video00000{i}") for i in range(2)]
    assert wait_for(lambda: [blocked.get(i)["status"] for i in ids] == ["separating", "waiting"])
    monkeypatch.setattr(SongStore, "auto_lyrics", lambda self, song_id: None)
    reopened = SongStore(tmp_path, separator=fake_separator)  # same folder, as after closing and reopening the app
    assert wait_for(lambda: all(reopened.get(i)["status"] == "ready" for i in ids))
