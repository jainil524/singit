"""Song library: download/upload -> separate vocals (Demucs) -> reference melody.

Audio and melodies are files in the cache folder; everything else about a song is in the database (db.py)."""
import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import threading
import time
import traceback
from pathlib import Path

import numpy as np

from audio_io import AudioDecodeError, load_audio
from db import Database
from pitch import FPS, SR, curve_to_list, segment_notes, track_pitch

MAX_SECONDS = 12 * 60
MAX_PLAYLIST = 50
MELODY_VERSION = 3
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac", ".webm", ".mp4", ".wma", ".mkv"}
_YT_RE = re.compile(r"(?:youtube\.com/(?:watch\?.*?v=|shorts/|embed/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})")


DELETED = ".deleted"


class SongError(Exception):
    pass


class SongRemoved(Exception):
    """The song was deleted while it was waiting or being prepared."""


def ffmpeg_exe() -> str:
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def youtube_id(url: str) -> str | None:
    m = _YT_RE.search(url or "")
    return m.group(1) if m else None


def _reason(e: Exception) -> str:
    """The useful part of a yt-dlp error: 'ERROR: [youtube] abc: Video unavailable.' -> 'Video unavailable'"""
    msg = re.sub(r"^(?:ERROR:\s*)?(?:\[[^\]]+\]\s*)?(?:[\w-]{11,}:\s*)?(?:YouTube said:\s*)?", "", str(e)).strip()
    return (msg.splitlines() or [""])[0].split(". ")[0][:200].rstrip(". ") or "unknown error"


def playlist_id(url: str) -> str | None:
    m = re.search(r"(?:youtube\.com|youtu\.be)/\S*[?&]list=([A-Za-z0-9_-]{10,})", url or "")
    return m.group(1) if m else None


def display_names(meta: dict) -> tuple[str, str]:
    """(song, artist) to show in the library, without the clutter of video titles."""
    import lyrics as ly
    title, uploader = meta.get("title") or "Untitled song", meta.get("artist") or ""
    uploader = re.sub(r"\s*(?:-\s*Topic|VEVO)$", "", uploader, flags=re.IGNORECASE).strip()
    if meta.get("track"):
        return meta["track"], meta.get("artist_name") or uploader
    parts = [ly._clean(x) for x in title.split("|")]
    head = title.split("|")[0]
    song, artist = parts[0], ""
    for sep in (" - ", " \u2013 ", " \u2014 "):
        if sep in head:
            a, b = (ly._clean(x) for x in head.split(sep, 1))
            # "Artist - Song" is the norm; labels that use "Song - Singer | Composer | ..." put the song first
            song, artist = (a, b) if "|" in title else (b, a)
            break
    if not artist and ly.singer_colon_song(head):
        artist, song = ly.singer_colon_song(head)
    song = ly.quoted_name(title) or song
    if not artist:
        artist = next((re.sub(r"\s*,\s*", ", ", x) for x in parts[1:] if "," in x), "") or uploader
    if "|" in title:  # those labels also like to shout
        song, artist = (" ".join(w.capitalize() if w.isascii() and w.isupper() else w for w in x.split()) for x in (song, artist))
    return song or title, artist


class SongStore:
    def __init__(self, cache_dir: Path, separator=None, db: Database | None = None):
        self.dir = Path(cache_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.db = db or Database(self.dir / "singit.db")
        self._clear_deleted()
        self._import_files()
        # Downloads wait on the network, preparing waits on the processor: run them side by side.
        self._downloads: "queue.Queue[str]" = queue.Queue()
        self._queue: "queue.Queue[str]" = queue.Queue()
        # `separator(stereo_44k: np.ndarray, progress_cb) -> (vocals, instrumental)`; swappable in tests.
        self._separate = separator or demucs_separate
        self._recover_interrupted()
        threading.Thread(target=self._download_worker, daemon=True).start()
        threading.Thread(target=self._worker, daemon=True).start()

    # ---------- metadata ----------
    def get(self, song_id: str) -> dict | None:
        return self.db.song(song_id)

    def _save(self, song_id: str, _new: bool = False, **changes) -> dict:
        meta = self.db.change_song(song_id, changes, create=_new)
        if meta is None:
            raise SongRemoved(song_id)
        return meta

    def list(self) -> list[dict]:
        return self.db.songs()

    def delete(self, song_id: str) -> bool:
        if not self.db.delete_song(song_id):
            return False
        self._discard_files(song_id)
        return True

    def _discard_files(self, song_id: str):
        """Windows can't delete a file that is still playing, so mark the folder and finish at the next start."""
        d = self.dir / song_id
        if d.is_dir():
            (d / DELETED).touch()
            shutil.rmtree(d, ignore_errors=True)

    def _new_folder(self, song_id: str) -> Path:
        d = self.dir / song_id
        if (d / DELETED).exists():
            shutil.rmtree(d, ignore_errors=True)
            (d / DELETED).unlink(missing_ok=True)
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _clear_deleted(self):
        for mark in self.dir.glob(f"*/{DELETED}"):
            shutil.rmtree(mark.parent, ignore_errors=True)

    def _import_files(self):
        """Earlier versions kept each song's details in meta.json and lyrics.json. Bring those into the database."""
        for path in sorted(self.dir.glob("*/meta.json")):
            song_id = path.parent.name
            if self.db.song(song_id):
                continue
            try:
                meta = json.loads(path.read_text(encoding="utf-8"))
                takes = meta.pop("takes", None) or []
                for k in ("best", "take_count"):
                    meta.pop(k, None)
                self.db.change_song(song_id, meta, create=True)
                lyr = path.parent / "lyrics.json"
                if lyr.exists():
                    self.db.set_lyrics(song_id, json.loads(lyr.read_text(encoding="utf-8")))
                name, by = display_names(meta)
                for t in takes:
                    self.db.add_take(kind="song", overall=t["overall"], at=t["at"], coverage=t["coverage"],
                                     seconds=round((meta.get("duration") or 0) * t["coverage"], 1),
                                     song={"id": song_id, "name": name, "by": by, "thumbnail": meta.get("thumbnail")})
            except Exception:  # noqa: BLE001
                traceback.print_exc()  # one unreadable song must not block the rest

    def file(self, song_id: str, name: str) -> Path | None:
        p = self.dir / song_id / name
        return p if p.exists() else None

    def melody(self, song_id: str) -> dict | None:
        p = self.file(song_id, "melody.json")
        return json.loads(p.read_text(encoding="utf-8")) if p else None

    # ---------- lyrics ----------
    def lyrics(self, song_id: str) -> dict | None:
        return self.db.lyrics(song_id)

    def _write_lyrics(self, song_id: str, doc: dict) -> dict:
        self._save(song_id, lyrics_status="found", lyrics_error=None)
        self.db.set_lyrics(song_id, doc)
        return doc

    def _song_and_melody(self, song_id: str) -> tuple[dict, dict]:
        meta, melody = self.get(song_id), self.melody(song_id)
        if not meta or not melody:
            raise SongError("This song isn't in your library any more.")
        return meta, melody

    def auto_lyrics(self, song_id: str) -> dict | None:
        """Look the song up on LRCLIB. Records the outcome in meta; never raises."""
        import lyrics as ly
        meta, melody = self.get(song_id), self.melody(song_id)
        if not meta or not melody:
            return None
        artist, track = ly.guess_query(meta)
        try:
            rec = ly.best_match(meta)
            if not rec:
                self._save(song_id, lyrics_status="none", lyrics_query=f"{artist} {track}".strip())
                return None
            return self._lyrics_from_record(song_id, rec)
        except Exception as e:  # noqa: BLE001
            # e.g. offline: looked up again the next time the song is opened
            self.db.change_song(song_id, {"lyrics_status": "error", "lyrics_error": str(e)})
            return None

    def _lyrics_from_record(self, song_id: str, rec: dict) -> dict:
        import lyrics as ly
        meta, melody = self._song_and_melody(song_id)
        synced = bool(rec.get("syncedLyrics"))
        doc = ly.build(rec.get("syncedLyrics") or rec.get("plainLyrics"), synced, melody, meta.get("duration") or 0,
                       {"type": "lrclib", "id": rec.get("id"), "artist": rec.get("artistName"), "track": rec.get("trackName")})
        return self._write_lyrics(song_id, doc)

    def lyrics_from_lrclib(self, song_id: str, lrclib_id: int) -> dict:
        import lyrics as ly
        return self._lyrics_from_record(song_id, ly.get_by_id(lrclib_id))

    def lyrics_from_text(self, song_id: str, text: str) -> dict:
        import lyrics as ly
        meta, melody = self._song_and_melody(song_id)
        synced = ly.is_lrc(text)
        doc = ly.build(text, synced, melody, meta.get("duration") or 0, {"type": "pasted"})
        return self._write_lyrics(song_id, doc)

    def set_lyrics_offset(self, song_id: str, offset: float) -> dict:
        doc = self.lyrics(song_id)
        if not doc:
            raise SongError("This song has no lyrics yet.")
        doc["offset"] = round(max(-60.0, min(60.0, float(offset))), 2)
        return self._write_lyrics(song_id, doc)

    def remove_lyrics(self, song_id: str):
        self.db.set_lyrics(song_id, None)
        self._save(song_id, lyrics_status="removed")

    def _recover_interrupted(self):
        """Songs that were still being prepared when the app closed go back in line."""
        for m in self.list():
            if m.get("status") in ("ready", "error"):
                continue
            attempts = (m.get("attempts") or 0) + (m.get("status") in ("separating", "analyzing"))
            if attempts >= 2:
                self._save(m["id"], status="error", attempts=0,
                           error="Preparing this song stopped twice before it finished. Try again with other programs closed.")
                continue
            has_audio = m.get("status") not in ("downloading",) and any(
                p.suffix not in (".part", ".ytdl") for p in (self.dir / m["id"]).glob("source.*"))
            if has_audio:
                self._save(m["id"], status="waiting", progress=0.0, attempts=attempts)
                self._queue.put(m["id"])
            elif m.get("url"):
                self._save(m["id"], status="queued", progress=0.0, attempts=attempts)
                self._downloads.put(m["id"])
            else:
                self._save(m["id"], status="error", error="The uploaded file went missing. Upload it again.")

    # ---------- starting jobs ----------
    def _should_start(self, song_id: str) -> bool:
        m = self.get(song_id)
        return not m or m.get("status") == "error"

    def _enqueue_video(self, vid: str, **info) -> tuple[str, bool]:
        """Returns (song_id, newly_added)."""
        song_id = f"yt-{vid}"
        if not self._should_start(song_id):
            return song_id, False
        fields = dict(source="youtube", url=f"https://www.youtube.com/watch?v={vid}", title="YouTube video",
                      status="queued", progress=0.0, error=None, created=time.time())
        fields.update({k: v for k, v in info.items() if v is not None})
        self._new_folder(song_id)
        self._save(song_id, _new=True, **fields)
        self._downloads.put(song_id)
        return song_id, True

    def start_youtube(self, url: str) -> str:
        vid = youtube_id(url)
        if not vid:
            raise SongError("That doesn't look like a YouTube link. Paste a link like https://www.youtube.com/watch?v=...")
        return self._enqueue_video(vid)[0]

    def start_playlist(self, url: str) -> dict:
        """Queue every song of a YouTube playlist (up to MAX_PLAYLIST)."""
        if not playlist_id(url):
            raise SongError("That link has no playlist in it. Open the playlist on YouTube and copy its link.")
        title, entries = self._list_playlist(url)
        added, already, skipped = [], 0, 0
        now = time.time()
        for i, e in enumerate(entries[:MAX_PLAYLIST]):
            if not e.get("id") or (e.get("duration") or 0) > MAX_SECONDS or e.get("title") in ("[Private video]", "[Deleted video]"):
                skipped += 1
                continue
            # slightly older timestamps keep the playlist's own order in the newest-first library
            song_id, new = self._enqueue_video(e["id"], title=e.get("title"), artist=e.get("uploader") or e.get("channel"),
                                               duration=e.get("duration"), created=now - i * 0.001,
                                               thumbnail=f"https://i.ytimg.com/vi/{e['id']}/hqdefault.jpg")
            if new:
                added.append(song_id)
            else:
                already += 1
        if not added and not already:
            raise SongError("No usable songs were found in that playlist. It may be private or empty.")
        return {"title": title, "added": added, "already": already, "skipped": skipped, "limit": MAX_PLAYLIST}

    def _list_playlist(self, url: str) -> tuple:
        import yt_dlp
        opts = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist", "playlistend": MAX_PLAYLIST,
                "js_runtimes": {"node": {}, "deno": {}}, "socket_timeout": 30}
        pid = playlist_id(url)
        # automatic mixes only exist next to a video; real playlists have their own page
        target = url if pid.startswith("RD") else f"https://www.youtube.com/playlist?list={pid}"
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(target, download=False)
        except Exception as e:  # noqa: BLE001
            raise SongError(f"Couldn't read that playlist: {_reason(e)}. Check the link, and that the playlist is public.") from e
        return info.get("title") or "Playlist", [e for e in (info.get("entries") or []) if e]

    def start_upload(self, data: bytes, filename: str) -> str:
        ext = Path(filename or "").suffix.lower()
        if ext not in AUDIO_EXTS:
            raise SongError(f"'{filename}' isn't a supported audio file. Use MP3, WAV, M4A, FLAC, OGG or MP4.")
        if len(data) < 1000:
            raise SongError("That file is empty or too small.")
        song_id = "up-" + hashlib.sha1(data).hexdigest()[:16]
        if self._should_start(song_id):
            (self._new_folder(song_id) / f"source{ext}").write_bytes(data)
            self._save(song_id, _new=True, source="upload", title=Path(filename).stem, status="queued",
                       progress=0.0, error=None, created=time.time())
            self._queue.put(song_id)
        return song_id

    # ---------- processing ----------
    def _guarded(self, song_id: str, step) -> bool:
        """Run one preparation step; record a readable error if it fails."""
        try:
            step(song_id)
            return True
        except SongRemoved:
            self._discard_files(song_id)
        except Exception as e:  # noqa: BLE001
            if not isinstance(e, SongError):
                traceback.print_exc()
            msg = str(e) if isinstance(e, SongError) else f"Something went wrong while preparing the song: {e}"
            try:
                self._save(song_id, status="error", error=msg)
            except SongRemoved:
                self._discard_files(song_id)
        return False

    def _download_worker(self):
        while True:
            song_id = self._downloads.get()
            if self.get(song_id) and self._guarded(song_id, self._download_step):
                self._queue.put(song_id)

    def _download_step(self, song_id: str):
        meta = self._save(song_id, status="downloading", progress=0.0)
        self._download(song_id, meta["url"], self.dir / song_id)
        self._save(song_id, status="waiting", progress=0.0)

    def _worker(self):
        self._upgrade_melodies()
        while True:
            song_id = self._queue.get()
            if self.get(song_id):
                self._guarded(song_id, self._process)

    def _process(self, song_id: str):
        d = self.dir / song_id
        src = next((p for p in d.glob("source.*") if p.suffix not in (".part", ".ytdl")), None)
        if not src:
            raise SongError("The song's audio file went missing. Add it again.")

        self._save(song_id, status="separating", progress=0.0)
        try:
            stereo = load_audio(str(src), sr=44100, mono=False)
        except AudioDecodeError as e:
            raise SongError(str(e)) from e
        if stereo.ndim == 1:
            stereo = np.stack([stereo, stereo])
        duration = stereo.shape[1] / 44100
        if duration < 5:
            raise SongError("This song is shorter than 5 seconds.")
        if duration > MAX_SECONDS:
            raise SongError(f"This song is {duration/60:.0f} minutes long. Songs up to {MAX_SECONDS//60} minutes are supported.")
        self._save(song_id, duration=round(duration, 2))

        _encode_mp3(src, d / "original.mp3")

        def sep_progress(p):
            self._save(song_id, progress=round(float(p), 3))

        vocals, instrumental = self._separate(stereo, sep_progress)
        _write_mp3(instrumental, 44100, d / "instrumental.mp3")

        self._save(song_id, status="analyzing", progress=0.0)
        vocals_mono = np.mean(vocals, axis=0) if vocals.ndim == 2 else vocals
        import librosa
        import soundfile as sf
        v16 = librosa.resample(vocals_mono.astype(np.float32), orig_sr=44100, target_sr=SR)
        sf.write(str(d / "vocals.wav"), v16, SR, subtype="PCM_16")
        self._build_melody(song_id, v16)
        self.auto_lyrics(song_id)

    def _build_melody(self, song_id: str, v16: np.ndarray):
        """Separated vocals (16 kHz mono) -> melody.json + meta. Reusable when the melody logic improves."""
        from music import midi_to_name
        track = track_pitch(v16, SR, reject_noise=False)
        midi = track.midi.copy()
        voiced = midi[~np.isnan(midi)]
        if len(voiced) < FPS * 3:
            raise SongError("We couldn't find a clear singing voice in this song. Try a song with vocals.")
        # Drop pitches far outside the singer's range (instrument bleed, e.g. a bass note in the intro)
        med = float(np.median(voiced))
        midi[np.abs(midi - med) > 15] = np.nan
        notes = segment_notes(track.times, midi, min_dur=0.1)
        if len(notes) < 5:
            raise SongError("We couldn't find a clear singing voice in this song. Try a song with vocals.")
        melody = {
            "version": MELODY_VERSION,
            "fps": FPS,
            "curve": curve_to_list(midi),
            "notes": [{"start": round(n.start, 3), "end": round(n.end, 3), "midi": round(n.midi, 2)} for n in notes],
        }
        d = self.dir / song_id
        (d / "melody.json").write_text(json.dumps(melody), encoding="utf-8")
        vm = midi[~np.isnan(midi)]
        self._save(song_id, status="ready", progress=1.0, note_count=len(notes),
                   melody_range={"low": midi_to_name(np.percentile(vm, 3)), "high": midi_to_name(np.percentile(vm, 97))})

    def _upgrade_melodies(self):
        """Rebuild melodies made by an older version of the melody logic (fast: reuses saved vocals)."""
        import soundfile as sf
        for m in self.list():
            if m.get("status") != "ready":
                continue
            mel_path, voc_path = self.file(m["id"], "melody.json"), self.file(m["id"], "vocals.wav")
            if not (mel_path and voc_path):
                continue
            try:
                version = json.loads(mel_path.read_text(encoding="utf-8")).get("version", 1)
            except json.JSONDecodeError:
                version = 0
            if version < MELODY_VERSION:
                try:
                    v16, _ = sf.read(str(voc_path), dtype="float32")
                    self._build_melody(m["id"], v16)
                except Exception:  # noqa: BLE001
                    traceback.print_exc()

    def _download(self, song_id: str, url: str, d: Path) -> Path:
        import yt_dlp

        def hook(s):
            if s.get("status") == "downloading":
                total = s.get("total_bytes") or s.get("total_bytes_estimate")
                if total:
                    self._save(song_id, progress=round(s.get("downloaded_bytes", 0) / total, 3))

        base = {
            "noplaylist": True, "quiet": True, "no_warnings": True,
            "ffmpeg_location": ffmpeg_exe(), "js_runtimes": {"node": {}, "deno": {}},
            "socket_timeout": 30,
        }
        try:
            with yt_dlp.YoutubeDL(base) as ydl:
                info = ydl.extract_info(url, download=False)
            if info.get("is_live"):
                raise SongError("Live streams can't be used. Pick a regular video.")
            dur = info.get("duration") or 0
            if dur > MAX_SECONDS:
                raise SongError(f"This video is {dur/60:.0f} minutes long. Songs up to {MAX_SECONDS//60} minutes are supported.")
            self._save(song_id, title=info.get("title") or "YouTube video", artist=info.get("uploader"),
                       thumbnail=info.get("thumbnail"), track=info.get("track"),
                       artist_name=(info.get("artist") or info.get("creator") or "").split(",")[0].strip() or None)
            opts = dict(base, format="bestaudio/best", outtmpl=str(d / "source.%(ext)s"), progress_hooks=[hook])
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
        except SongError:
            raise
        except Exception as e:  # noqa: BLE001
            raise SongError(f"Couldn't download from YouTube: {_reason(e)}. Check the link, or add the song as a file instead.") from e
        src = next((p for p in d.glob("source.*") if p.suffix not in (".part", ".ytdl")), None)
        if not src:
            raise SongError("The YouTube download didn't produce an audio file. Try another video or upload a file.")
        return src


def _encode_mp3(src: Path, dst: Path):
    r = subprocess.run([ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(src), "-vn", "-ac", "2",
                        "-ar", "44100", "-b:a", "160k", str(dst)], capture_output=True, text=True)
    if r.returncode != 0:
        raise SongError(f"Couldn't convert the audio: {r.stderr[-300:]}")


def _write_mp3(stereo: np.ndarray, sr: int, dst: Path):
    import soundfile as sf
    wav = dst.with_suffix(".tmp.wav")
    data = stereo.T if stereo.ndim == 2 else stereo
    peak = np.max(np.abs(data)) or 1.0
    sf.write(str(wav), (data / max(1.0, peak)).astype(np.float32), sr, subtype="PCM_16")
    try:
        _encode_mp3(wav, dst)
    finally:
        wav.unlink(missing_ok=True)


# ---------- Demucs ----------
_model = None
_model_lock = threading.Lock()


def _get_model():
    global _model
    with _model_lock:
        if _model is None:
            from demucs.pretrained import get_model
            _model = get_model("htdemucs")
            _model.eval()
        return _model


def demucs_separate(stereo: np.ndarray, progress_cb):
    """stereo: (2, n) float32 at 44.1 kHz -> (vocals (2, n), instrumental (2, n))."""
    import torch
    import demucs.apply as dapply

    model = _get_model()

    class _ProgressShim:  # demucs calls tqdm.tqdm(futures, ...) when progress=True
        @staticmethod
        def tqdm(iterable, **_kw):
            items = list(iterable)
            for i, it in enumerate(items):
                yield it
                progress_cb((i + 1) / max(1, len(items)))

    original = dapply.tqdm
    dapply.tqdm = _ProgressShim
    try:
        wav = torch.from_numpy(np.ascontiguousarray(stereo, dtype=np.float32))
        ref = wav.mean(0)
        mean, std = ref.mean(), ref.std() + 1e-8
        wav = (wav - mean) / std
        # Two segments at a time, less overlap, no repeated shifted pass: ~20% faster, same melody.
        torch.set_num_threads(max(1, (os.cpu_count() or 4) // 4))
        with torch.inference_mode():
            out = dapply.apply_model(model, wav[None], device="cpu", split=True, overlap=0.1, shifts=0,
                                     num_workers=2, progress=True)[0]
        out = out * std + mean
    finally:
        dapply.tqdm = original
    sources = model.sources
    vocals = out[sources.index("vocals")].numpy()
    instrumental = sum(out[i] for i, s in enumerate(sources) if s != "vocals").numpy()
    return vocals, instrumental
