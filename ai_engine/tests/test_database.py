"""The database: import of older libraries, takes with recordings, progress, settings, and who may talk to the engine."""
import json
import time
from datetime import date, datetime, timedelta

import numpy as np
import pytest

import lyrics as ly
from audio_io import load_audio, save_voice
from compare import compare_to_song
from db import Database
from songs import SongStore
from takes import TakeStore
from tests.synth import tone, wav_bytes
from tests.test_compare_songs_api import MELODY, client, fake_separator, make_melody, user_track, wait_ready  # noqa: F401


@pytest.fixture()
def song(client):  # noqa: F811
    """(client, song id) for a prepared song."""
    r = client.post("/api/songs/upload", files={"file": ("Tester - My Song.wav", wav_bytes(tone(MELODY, gap=0.08)), "audio/wav")})
    return client, wait_ready(client, r.json()["id"])["id"]


def sing(client, song_id, cents=0, until=11, lead=0.0):  # noqa: F811
    y = tone(MELODY, gap=0.08, cents_off=cents, seed=5)[: int(until * 16000)]
    y = np.concatenate([np.zeros(int(lead * 16000), np.float32), y])
    r = client.post(f"/api/songs/{song_id}/score", files={"audio": ("r.wav", wav_bytes(y), "audio/wav")},
                    data={"offset": str(lead), "sung_until": str(until)})
    assert r.status_code == 200, r.text
    return r.json()


# ---------- moving in from files ----------

def test_older_library_is_imported_once(tmp_path):
    d = tmp_path / "yt-abcdefghijk"
    d.mkdir()
    now = time.time()
    (d / "meta.json").write_text(json.dumps({
        "id": d.name, "title": "Psy - Gentleman", "status": "ready", "created": 5.0, "duration": 100, "best": 70, "take_count": 2,
        "takes": [{"at": now - 60, "overall": 40, "coverage": 0.2}, {"at": now, "overall": 70, "coverage": 0.9}]}))
    (d / "lyrics.json").write_text(json.dumps({"synced": True, "offset": 3.5, "auto_offset": 0, "lines": []}))
    broken = tmp_path / "yt-brokenbroke"
    broken.mkdir()
    (broken / "meta.json").write_text("{not json")

    store = SongStore(tmp_path, separator=fake_separator)
    assert [m["id"] for m in store.list()] == [d.name]
    assert store.lyrics(d.name)["offset"] == 3.5                 # hand-set lyric timing survives
    assert store.db.song_scores()[d.name]["best"] == 70 and store.db.song_scores()[d.name]["take_count"] == 2
    assert "best" not in store.get(d.name)

    SongStore(tmp_path, separator=fake_separator)                # opening it again must not duplicate anything
    assert len(store.db.takes()) == 2


def test_removed_song_can_be_added_again(song):
    client, song_id = song
    import main
    folder = main.store.dir / song_id
    assert client.delete(f"/api/songs/{song_id}").status_code == 200
    assert not folder.exists()
    folder.mkdir()                                               # as if Windows had kept a playing file
    (folder / ".deleted").touch()
    r = client.post("/api/songs/upload", files={"file": ("again.wav", wav_bytes(tone(MELODY, gap=0.08)), "audio/wav")})
    assert wait_ready(client, r.json()["id"])["status"] == "ready"
    assert not (folder / ".deleted").exists()
    assert len(SongStore(main.store.dir, separator=fake_separator).list()) == 1


# ---------- takes ----------

def test_take_keeps_report_and_recording(song):
    client, song_id = song
    result = sing(client, song_id, cents=-60, lead=0.5)
    t = client.get(f"/api/takes/{result['take']['id']}").json()
    assert t["kind"] == "song" and t["song_name"] == "My Song" and t["song_by"] == "Tester" and t["song_ready"]
    assert t["report"]["counts"] == result["counts"] and t["has_audio"]
    audio = client.get(f"/api/takes/{t['id']}/audio")
    assert audio.status_code == 200 and audio.headers["content-type"] == "audio/ogg"
    y = load_audio(audio.content, sr=16000)
    # recording time = song time + audio_shift: the first note (1.0 s into the song) must start right there
    first_sound = np.argmax(np.abs(y) > 0.05) / 16000
    assert abs(first_sound - (1.0 + t["audio_shift"])) < 0.06


def test_quiet_recordings_are_made_audible(tmp_path):
    y = tone([(57, 1.0), (60, 1.0)], sr=48000, amp=0.004, seed=1)
    save_voice(y, tmp_path / "a.ogg")
    back = load_audio(str(tmp_path / "a.ogg"), sr=48000)
    assert abs(len(back) - len(y)) < 2000
    assert 0.08 < np.sqrt(np.mean(back ** 2)) < 0.3 and np.max(np.abs(back)) <= 1.0
    save_voice(np.zeros(48000, np.float32), tmp_path / "silent.ogg")  # must not divide by zero


def test_recordings_can_be_switched_off_starred_and_deleted(song):
    client, song_id = song
    a, b = sing(client, song_id)["take"]["id"], sing(client, song_id)["take"]["id"]
    assert client.put(f"/api/takes/{a}", json={"starred": True}).json()["starred"]
    assert client.get("/api/storage").json()["recordings"] == 2
    assert client.delete("/api/recordings").json()["deleted"] == 1   # the starred one stays
    assert client.get(f"/api/takes/{b}/audio").status_code == 404 and client.get(f"/api/takes/{a}/audio").status_code == 200
    assert client.get(f"/api/takes/{b}").json()["report"]            # scores and report stay

    client.put("/api/settings", json={"keep_recordings": False})
    c = sing(client, song_id)["take"]
    assert not c["has_audio"]
    assert client.delete(f"/api/takes/{a}").status_code == 200 and client.get(f"/api/takes/{a}").status_code == 404
    client.delete(f"/api/songs/{song_id}")
    left = client.get("/api/takes").json()
    assert len(left) == 2 and left[0]["song_name"] == "My Song"      # history outlives the song
    assert client.get(f"/api/takes/{left[0]['id']}").json()["song_ready"] is False


def test_freestyle_takes_are_saved(client):  # noqa: F811
    y = tone([(m, 0.6) for m in [57, 60, 64, 67, 64, 60]], gap=0.1)
    r = client.post("/api/freestyle", files={"audio": ("rec.wav", wav_bytes(y), "audio/wav")}).json()
    assert r["take"]["kind"] == "freestyle" and r["take"]["has_audio"] and r["take"]["is_best"] is False
    assert client.get("/api/takes").json()[0]["id"] == r["take"]["id"]


def test_strictness_changes_what_counts_as_a_hit(song):
    client, song_id = song
    hits = {}
    for level in ("gentle", "normal", "strict"):
        client.put("/api/settings", json={"strictness": level})
        hits[level] = sing(client, song_id, cents=-40)["counts"]["hit"]
    assert hits["gentle"] >= 14 and hits["normal"] >= 14 and hits["strict"] <= 2
    assert compare_to_song(make_melody(), user_track(cents=-60), hit_cents=70)["counts"]["hit"] >= 14


# ---------- progress ----------

def test_streak_and_goal(tmp_path):
    db = Database(tmp_path / "x.db")
    noon = datetime.combine(date.today(), datetime.min.time()) + timedelta(hours=12)
    for days_ago, seconds in ((0, 60), (0, 90), (1, 30), (2, 30), (4, 600)):
        db.add_take(kind="freestyle", overall=50 + days_ago, at=(noon - timedelta(days=days_ago)).timestamp(), seconds=seconds)
    p = db.progress()
    assert p["streak"] == 3 and p["longest_streak"] == 3 and p["today_seconds"] == 150 and p["total_takes"] == 5
    assert p["days"][-1]["takes"] == 2 and p["days"][-4]["takes"] == 0 and len(p["days"]) == 84
    tomorrow = db.progress(today=date.today() + timedelta(days=1))
    assert tomorrow["streak"] == 3 and tomorrow["today_seconds"] == 0    # not broken until the day is over
    assert db.progress(today=date.today() + timedelta(days=2))["streak"] == 0


def test_backup_is_a_working_copy(tmp_path):
    db = Database(tmp_path / "x.db")
    db.change_song("yt-a", {"title": "A"}, create=True)
    db.backup(tmp_path / "b")
    db.backup(tmp_path / "b")
    files = list((tmp_path / "b").iterdir())
    assert len(files) == 1 and Database(files[0]).song("yt-a")["title"] == "A"


def test_failed_change_leaves_nothing_half_done(tmp_path):
    db = Database(tmp_path / "x.db")
    with pytest.raises(RuntimeError):
        with db.write() as con:
            con.execute("INSERT INTO settings VALUES ('a', '1')")
            raise RuntimeError
    assert db.settings() == {}


# ---------- settings ----------

def test_settings(client):  # noqa: F811
    s = client.get("/api/settings").json()
    assert s["theme"] == "aurum" and s["goal_minutes"] == 10
    assert client.put("/api/settings", json={"theme": "jade", "goal_minutes": 20}).json()["theme"] == "jade"
    assert client.get("/api/settings").json()["goal_minutes"] == 20
    for bad in ({"theme": "nope"}, {"goal_minutes": 0}, {"goal_minutes": "10"}, {"keep_recordings": 1}, {"whatever": 1}):
        assert client.put("/api/settings", json=bad).status_code == 400, bad


def test_unreadable_saved_setting_falls_back(client):  # noqa: F811
    import main
    main.store.db.set_settings({"theme": "a theme from a future version"})
    assert client.get("/api/settings").json()["theme"] == "aurum"


def test_history_file_is_safe_to_open(tmp_path):
    db = Database(tmp_path / "x.db")
    db.add_take(kind="song", overall=80, song={"id": "a", "name": '=HYPERLINK("http://evil")', "by": "गायक"})
    text = TakeStore(db, tmp_path / "r").csv()
    assert "'=HYPERLINK" in text and "गायक" in text


# ---------- who may talk to the engine ----------

def test_other_websites_are_refused(client):  # noqa: F811
    assert client.get("/api/songs", headers={"origin": "http://localhost:8080"}).status_code == 200
    assert client.get("/api/songs", headers={"origin": "https://evil.example"}).status_code == 403
    assert client.get("/api/songs", headers={"host": "evil.example:8000"}).status_code == 403
    assert client.get("/api/songs", headers={"origin": "null"}).status_code == 403
    assert client.delete("/api/takes", headers={"origin": "http://localhost.evil.example"}).status_code == 403


# ---------- lyrics ----------

def test_lyrics_are_looked_up_again_after_being_offline(client, monkeypatch):  # noqa: F811
    def offline(*_):
        raise ly.LyricsError("offline")
    monkeypatch.setattr(ly, "_get", offline)
    r = client.post("/api/songs/upload", files={"file": ("Tester - My Song.wav", wav_bytes(tone(MELODY, gap=0.08)), "audio/wav")})
    sid = wait_ready(client, r.json()["id"])["id"]
    for _ in range(100):  # the lookup runs right after the song becomes ready
        if client.get(f"/api/songs/{sid}").json().get("lyrics_status"):
            break
        time.sleep(0.05)
    assert client.get(f"/api/songs/{sid}/lyrics").json()["found"] is False
    lrc = "\n".join(f"[00:0{s}.00] Line {s}" for s in (1, 3, 5, 7))
    monkeypatch.setattr(ly, "_get", lambda *_: [{"id": 1, "trackName": "My Song", "artistName": "Tester", "syncedLyrics": lrc}])
    assert client.get(f"/api/songs/{sid}/lyrics").json()["found"] is True
