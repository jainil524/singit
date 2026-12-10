"""Your takes: scores, full reports and recordings. Plus the app's settings."""
import csv
import io
import threading
from datetime import datetime
from pathlib import Path

from audio_io import load_audio, save_voice
from db import Database
from voice import grow, histogram, profile_from_takes

# key -> (default, allowed values or a (low, high) range)
SETTINGS = {
    "theme": ("aurum", ("aurum", "crimson", "jade", "nocturne", "pearl")),
    "effects": ("full", ("full", "calm", "off")),
    "lyrics_size": ("normal", ("normal", "large", "huge")),
    "key_style": ("gilded", ("gilded", "resonance", "ember", "crystal", "silk", "ink")),
    "backing": ("original", ("original", "instrumental", "silent")),
    "strictness": ("normal", ("gentle", "normal", "strict")),
    "goal_minutes": (10, (1, 180)),
    "keep_recordings": (True, (True, False)),
}

HIT_CENTS = {"gentle": 70, "normal": 50, "strict": 30}


VOICE = "voice_test"  # kept next to the settings, but not one a page may set freely


def _pitches(report: dict) -> dict:
    return histogram((report.get("user_curve") or report.get("pitch_curve") or {}).get("midi") or [])


class SettingError(Exception):
    pass


def read_settings(db: Database) -> dict:
    saved = db.settings()
    return {k: saved[k] if k in saved and _valid(k, saved[k]) else default for k, (default, _) in SETTINGS.items()}


def change_settings(db: Database, values: dict) -> dict:
    for k, v in values.items():
        if k not in SETTINGS:
            raise SettingError(f"There is no setting called '{k}'.")
        if not _valid(k, v):
            raise SettingError(f"'{v}' isn't a possible value for '{k}'.")
    db.set_settings(values)
    return read_settings(db)


def _valid(key: str, value) -> bool:
    default, allowed = SETTINGS[key]
    if type(value) is not type(default):
        return False
    if isinstance(default, int) and not isinstance(default, bool):
        return allowed[0] <= value <= allowed[1]
    return value in allowed


class TakeStore:
    def __init__(self, db: Database, folder: Path):
        self.db = db
        self.dir = Path(folder)
        self.dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def add(self, kind: str, report: dict, recording: bytes, song: dict | None = None) -> dict:
        """Save a finished take. Returns what the results page needs to know about it."""
        scores = report["scores"]
        coverage, previous = 1.0, None
        if song:
            total = max(1, song.get("note_count") or report["counts"]["total"])
            coverage = round(min(1.0, report["counts"]["total"] / total), 2)
            previous = self.db.best(song["id"])
            seconds = report["sung_until"] - max(report["sung_from"], report["notes"][0]["start"] - 1)
        else:
            seconds = report["duration_s"]
        take_id = self.db.add_take(
            kind=kind, overall=scores["overall"], seconds=round(max(0.0, seconds), 1), coverage=coverage, scores=scores,
            report=report, song=song, audio_shift=report.get("latency_ms", 0) / 1000,
            key_shift=report.get("key_shift") or 0, pitches=_pitches(report))
        if read_settings(self.db)["keep_recordings"]:
            self._save_audio(take_id, recording)
        is_best = bool(song) and coverage >= 0.5 and (previous is None or scores["overall"] > previous)
        return {**self.db.take(take_id), "is_best": is_best, "previous_best": previous}

    # ---------- your voice ----------
    def voice(self) -> dict | None:
        """Your range: from the voice test if you did it, else guessed from what you sang."""
        for take_id in self.db.takes_without_pitches():  # from before Singit kept these
            self.db.set_pitches(take_id, _pitches(self.db.take_report(take_id) or {}))
        sung = self.db.pitches()
        tested = self.db.settings().get(VOICE)
        return grow(tested, sung) if tested else profile_from_takes(sung)

    def set_voice(self, profile: dict | None):
        if profile:
            self.db.set_settings({VOICE: profile})
        else:
            self.db.forget_setting(VOICE)

    def _save_audio(self, take_id: int, recording: bytes):
        path = self.dir / f"take-{take_id}.ogg"
        try:
            save_voice(load_audio(recording, sr=48000), path)
            self.db.set_take_audio(take_id, path.name, path.stat().st_size)
        except Exception as e:  # noqa: BLE001
            print(f"Couldn't keep the recording of take {take_id}: {e}")  # the score is still saved
            path.unlink(missing_ok=True)

    def audio_path(self, take_id: int) -> Path | None:
        name = self.db.take_audio(take_id)
        path = self.dir / name if name else None
        return path if path and path.exists() else None

    def delete(self, take_id: int):
        self._drop_audio(take_id)
        self.db.delete_take(take_id)

    def _drop_audio(self, take_id: int) -> bool:
        name = self.db.take_audio(take_id)
        if not name:
            return True
        try:
            (self.dir / name).unlink(missing_ok=True)
        except PermissionError:  # still playing on Windows; sweep() removes it at the next start
            pass
        self.db.set_take_audio(take_id, None)
        return True

    def delete_recordings(self, keep_starred: bool = True) -> int:
        """Remove the audio but keep every score and report."""
        gone = 0
        for t in self.db.takes(limit=1_000_000):
            if t["has_audio"] and not (keep_starred and t["starred"]):
                self._drop_audio(t["id"])
                gone += 1
        return gone

    def delete_all(self) -> int:
        takes = self.db.takes(limit=1_000_000)
        for t in takes:
            self.delete(t["id"])
        return len(takes)

    def sweep(self):
        """Remove recordings no take refers to any more."""
        known = {r["audio"] for r in self.db.rows("SELECT audio FROM takes WHERE audio IS NOT NULL")}
        for f in self.dir.glob("take-*.ogg"):
            if f.name not in known:
                try:
                    f.unlink()
                except PermissionError:
                    pass

    def csv(self) -> str:
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["Date", "Kind", "Song", "Singer", "Score", "Seconds sung", "Part of song", "Pitch", "Timing", "Steadiness",
                    "Key moved"])
        for t in self.db.takes(limit=1_000_000):
            s = t["scores"]
            w.writerow([datetime.fromtimestamp(t["at"]).strftime("%Y-%m-%d %H:%M"), t["kind"], _cell(t["song_name"]),
                        _cell(t["song_by"]), t["overall"], round(t["seconds"]),
                        f"{t['coverage']:.0%}" if t["kind"] == "song" else "", s.get("pitch", s.get("accuracy", "")),
                        s.get("timing", ""), s.get("stability", ""), t["key_shift"] or ""])
        return out.getvalue()


def _cell(text: str | None) -> str:
    """Song titles come from the internet: stop spreadsheets from running one that looks like a formula."""
    text = text or ""
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text
