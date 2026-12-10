"""Singit's database: one SQLite file holding your songs, lyrics, takes and settings.

Large audio stays in normal files next to it (songs in the cache folder, your recordings in the recordings
folder); the database keeps everything that gets searched, sorted or changed.
"""
import json
import sqlite3
import threading
import time
import zlib
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

SCHEMA = [
    # version 1
    """
    CREATE TABLE songs (
        id       TEXT PRIMARY KEY,
        status   TEXT NOT NULL,
        created  REAL NOT NULL,
        updated  REAL NOT NULL,
        meta     TEXT NOT NULL,          -- JSON: title, source, duration, melody range, progress...
        lyrics   TEXT                    -- JSON, or NULL when there are none
    );
    CREATE INDEX songs_by_age ON songs (created DESC);

    CREATE TABLE takes (
        id          INTEGER PRIMARY KEY,
        kind        TEXT NOT NULL CHECK (kind IN ('song', 'freestyle')),
        song_id     TEXT,                -- kept after a song is removed, so history survives and reconnects
        song_name   TEXT,
        song_by     TEXT,
        thumbnail   TEXT,
        at          REAL NOT NULL,
        seconds     REAL NOT NULL DEFAULT 0,
        overall     INTEGER NOT NULL,
        coverage    REAL NOT NULL DEFAULT 1,
        scores      TEXT NOT NULL DEFAULT '{}',
        starred     INTEGER NOT NULL DEFAULT 0,
        audio       TEXT,                -- file name in the recordings folder
        audio_bytes INTEGER NOT NULL DEFAULT 0,
        audio_shift REAL NOT NULL DEFAULT 0,  -- recording time = song time + audio_shift
        report      BLOB                 -- zlib-compressed JSON
    );
    CREATE INDEX takes_by_age ON takes (at DESC);
    CREATE INDEX takes_by_song ON takes (song_id, at DESC);

    CREATE TABLE settings (
        key   TEXT PRIMARY KEY,
        value TEXT NOT NULL              -- JSON
    );
    """,
    # version 2: singing in your own key
    """
    ALTER TABLE takes ADD COLUMN key_shift INTEGER NOT NULL DEFAULT 0;  -- semitones the music was moved
    ALTER TABLE takes ADD COLUMN pitches TEXT;                          -- JSON: seconds sung on each semitone
    """,
]

TAKE_COLUMNS = ("id, kind, song_id, song_name, song_by, thumbnail, at, seconds, overall, coverage, scores, starred, "
                "audio, audio_bytes, audio_shift, key_shift, report IS NOT NULL AS has_report")


class Database:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._con = sqlite3.connect(str(self.path), check_same_thread=False, timeout=15, isolation_level=None)
        self._con.row_factory = sqlite3.Row
        self._con.execute("PRAGMA journal_mode = WAL")
        self._con.execute("PRAGMA synchronous = NORMAL")
        self._migrate()

    def close(self):
        with self._lock:
            self._con.close()

    @contextmanager
    def write(self):
        """One change at a time; everything inside happens, or none of it does."""
        with self._lock:
            self._con.execute("BEGIN IMMEDIATE")
            try:
                yield self._con
            except BaseException:
                self._con.execute("ROLLBACK")
                raise
            self._con.execute("COMMIT")

    def rows(self, sql: str, args=()) -> list:
        with self._lock:
            return self._con.execute(sql, args).fetchall()

    def row(self, sql: str, args=()):
        with self._lock:
            return self._con.execute(sql, args).fetchone()

    def _migrate(self):
        with self._lock:
            version = self._con.execute("PRAGMA user_version").fetchone()[0]
            for i, script in enumerate(SCHEMA[version:], start=version + 1):
                self._con.executescript(f"BEGIN; {script}; PRAGMA user_version = {i}; COMMIT;")

    def backup(self, folder: Path, keep: int = 5):
        """A dated copy of the whole database, at most one per day."""
        folder = Path(folder)
        target = folder / f"singit-{date.today():%Y-%m-%d}.db"
        if target.exists():
            return
        folder.mkdir(parents=True, exist_ok=True)
        part = target.with_suffix(".part")
        copy = sqlite3.connect(str(part))
        try:
            with self._lock:
                self._con.backup(copy)
        finally:
            copy.close()
        part.replace(target)
        for old in sorted(folder.glob("singit-*.db"))[:-keep]:
            old.unlink(missing_ok=True)

    # ---------- songs ----------
    def song(self, song_id: str) -> dict | None:
        r = self.row("SELECT meta FROM songs WHERE id = ?", (song_id,))
        return json.loads(r["meta"]) if r else None

    def songs(self) -> list[dict]:
        return [json.loads(r["meta"]) for r in self.rows("SELECT meta FROM songs ORDER BY created DESC")]

    def change_song(self, song_id: str, changes: dict, create: bool = False) -> dict | None:
        """Merge changes into a song. Returns None when it doesn't exist (and create is off)."""
        with self.write() as con:
            r = con.execute("SELECT meta FROM songs WHERE id = ?", (song_id,)).fetchone()
            if r is None and not create:
                return None
            meta = {**(json.loads(r["meta"]) if r else {"id": song_id}), **changes, "updated": time.time()}
            con.execute(
                "INSERT INTO songs (id, status, created, updated, meta) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT (id) DO UPDATE SET status = excluded.status, created = excluded.created, "
                "updated = excluded.updated, meta = excluded.meta",
                (song_id, meta.get("status") or "queued", meta.get("created") or meta["updated"], meta["updated"],
                 json.dumps(meta)))
            return meta

    def delete_song(self, song_id: str) -> bool:
        with self.write() as con:
            return con.execute("DELETE FROM songs WHERE id = ?", (song_id,)).rowcount > 0

    def lyrics(self, song_id: str) -> dict | None:
        r = self.row("SELECT lyrics FROM songs WHERE id = ?", (song_id,))
        return json.loads(r["lyrics"]) if r and r["lyrics"] else None

    def set_lyrics(self, song_id: str, doc: dict | None):
        with self.write() as con:
            con.execute("UPDATE songs SET lyrics = ? WHERE id = ?", (json.dumps(doc) if doc else None, song_id))

    # ---------- takes ----------
    @staticmethod
    def _take(r) -> dict:
        t = dict(r)
        t["scores"] = json.loads(t["scores"])
        t["starred"] = bool(t["starred"])
        t["has_report"] = bool(t["has_report"])
        t["has_audio"] = bool(t.pop("audio"))
        return t

    def add_take(self, *, kind: str, overall: int, at: float | None = None, seconds: float = 0, coverage: float = 1,
                 scores: dict | None = None, report: dict | None = None, song: dict | None = None,
                 audio_shift: float = 0, key_shift: int = 0, pitches: dict | None = None) -> int:
        song = song or {}
        blob = zlib.compress(json.dumps(report).encode(), 6) if report else None
        with self.write() as con:
            return con.execute(
                "INSERT INTO takes (kind, song_id, song_name, song_by, thumbnail, at, seconds, overall, coverage, scores, "
                "audio_shift, key_shift, pitches, report) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (kind, song.get("id"), song.get("name"), song.get("by"), song.get("thumbnail"), at or time.time(),
                 seconds, int(overall), coverage, json.dumps(scores or {}), audio_shift, key_shift,
                 json.dumps(pitches) if pitches is not None else None, blob)).lastrowid

    def pitches(self, limit: int = 60) -> list[dict]:
        """What you sang in your latest takes: seconds on each semitone."""
        return [json.loads(r["pitches"]) for r in self.rows(
            "SELECT pitches FROM takes WHERE pitches IS NOT NULL ORDER BY at DESC LIMIT ?", (limit,))]

    def takes_without_pitches(self) -> list[int]:
        return [r["id"] for r in self.rows("SELECT id FROM takes WHERE pitches IS NULL AND report IS NOT NULL")]

    def set_pitches(self, take_id: int, pitches: dict):
        with self.write() as con:
            con.execute("UPDATE takes SET pitches = ? WHERE id = ?", (json.dumps(pitches), take_id))

    def set_take_audio(self, take_id: int, name: str | None, size: int = 0):
        with self.write() as con:
            con.execute("UPDATE takes SET audio = ?, audio_bytes = ? WHERE id = ?", (name, size, take_id))

    def take(self, take_id: int) -> dict | None:
        r = self.row(f"SELECT {TAKE_COLUMNS} FROM takes WHERE id = ?", (take_id,))
        return self._take(r) if r else None

    def take_report(self, take_id: int) -> dict | None:
        r = self.row("SELECT report FROM takes WHERE id = ?", (take_id,))
        return json.loads(zlib.decompress(r["report"])) if r and r["report"] else None

    def take_audio(self, take_id: int) -> str | None:
        r = self.row("SELECT audio FROM takes WHERE id = ?", (take_id,))
        return r["audio"] if r else None

    def takes(self, song_id: str | None = None, limit: int = 50, before: float | None = None) -> list[dict]:
        where, args = [], []
        if song_id:
            where.append("song_id = ?")
            args.append(song_id)
        if before:
            where.append("at < ?")
            args.append(before)
        sql = f"SELECT {TAKE_COLUMNS} FROM takes {'WHERE ' + ' AND '.join(where) if where else ''} ORDER BY at DESC LIMIT ?"
        return [self._take(r) for r in self.rows(sql, (*args, limit))]

    def star_take(self, take_id: int, starred: bool):
        with self.write() as con:
            con.execute("UPDATE takes SET starred = ? WHERE id = ?", (int(starred), take_id))

    def delete_take(self, take_id: int):
        with self.write() as con:
            con.execute("DELETE FROM takes WHERE id = ?", (take_id,))

    def best(self, song_id: str) -> int | None:
        """Best score among takes that cover at least half of the song."""
        return self.row("SELECT MAX(overall) AS b FROM takes WHERE song_id = ? AND coverage >= 0.5", (song_id,))["b"]

    def song_scores(self) -> dict:
        """song id -> {best, take_count, takes: the last 12, oldest first}"""
        out = {}
        for r in self.rows("SELECT song_id, COUNT(*) AS n, MAX(CASE WHEN coverage >= 0.5 THEN overall END) AS best "
                           "FROM takes WHERE song_id IS NOT NULL GROUP BY song_id"):
            out[r["song_id"]] = {"best": r["best"], "take_count": r["n"], "takes": []}
        for r in self.rows("SELECT * FROM (SELECT id, song_id, at, overall, coverage, ROW_NUMBER() OVER "
                           "(PARTITION BY song_id ORDER BY at DESC) AS k FROM takes WHERE song_id IS NOT NULL) "
                           "WHERE k <= 12 ORDER BY at"):
            out[r["song_id"]]["takes"].append({k: r[k] for k in ("id", "at", "overall", "coverage")})
        return out

    # ---------- settings ----------
    def settings(self) -> dict:
        return {r["key"]: json.loads(r["value"]) for r in self.rows("SELECT key, value FROM settings")}

    def forget_setting(self, key: str):
        with self.write() as con:
            con.execute("DELETE FROM settings WHERE key = ?", (key,))

    def set_settings(self, values: dict):
        with self.write() as con:
            con.executemany("INSERT INTO settings (key, value) VALUES (?, ?) "
                            "ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                            [(k, json.dumps(v)) for k, v in values.items()])

    # ---------- progress ----------
    def progress(self, days: int = 84, today: date | None = None) -> dict:
        """Practice per day, streak and totals, in the computer's own time zone."""
        today = today or date.today()
        rows = self.rows("SELECT at, seconds, overall, kind FROM takes ORDER BY at")
        per_day: dict[date, dict] = {}
        for r in rows:
            d = per_day.setdefault(datetime.fromtimestamp(r["at"]).date(), {"seconds": 0.0, "takes": 0, "best": 0})
            d["seconds"] += r["seconds"]
            d["takes"] += 1
            d["best"] = max(d["best"], r["overall"])
        # a streak survives until the end of today
        streak, day = 0, today if today in per_day else today - timedelta(days=1)
        while day in per_day:
            streak, day = streak + 1, day - timedelta(days=1)
        longest = run = 0
        prev = None
        for d in sorted(per_day):
            run = run + 1 if prev and d - prev == timedelta(days=1) else 1
            longest, prev = max(longest, run), d
        calendar = []
        for i in range(days - 1, -1, -1):
            d = today - timedelta(days=i)
            calendar.append({"date": d.isoformat(), **per_day.get(d, {"seconds": 0.0, "takes": 0, "best": 0})})
        scores = [r["overall"] for r in rows]
        recent, earlier = scores[-10:], scores[-20:-10]
        return {
            "days": calendar,
            "streak": streak, "longest_streak": longest,
            "today_seconds": per_day.get(today, {}).get("seconds", 0.0),
            "week_seconds": sum(x["seconds"] for x in calendar[-7:]),
            "total_seconds": sum(r["seconds"] for r in rows), "total_takes": len(rows),
            "recent_average": round(sum(recent) / len(recent)) if recent else None,
            "earlier_average": round(sum(earlier) / len(earlier)) if len(earlier) >= 5 else None,
        }
