"""Singit engine: HTTP API for singing analysis, the song library, your takes and settings."""
import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel

from audio_io import AudioDecodeError, load_audio
from compare import compare_to_song
from db import Database
from freestyle import AnalysisError, analyze_freestyle
from pitch import SR, track_pitch
from songs import SongError, SongStore, display_names
from takes import HIT_CENTS, SettingError, TakeStore, change_settings, read_settings
from transpose import is_ready, move_song, moved_file
from voice import KEYS, fits, profile_from_test, suggest

HERE = Path(__file__).parent
CACHE_DIR = Path(os.environ.get("SINGIT_CACHE", HERE / "cache"))  # prepared songs
DATA_DIR = Path(os.environ.get("SINGIT_DATA", HERE / "data"))     # the database and your recordings
VERSION = 4  # raise together with ENGINE in frontend/src/App.vue when the page needs a newer engine
MAX_UPLOAD = 160 * 1024 * 1024

store: SongStore | None = None
takes: TakeStore | None = None


def get_store() -> SongStore:
    global store
    if store is None:
        store = SongStore(CACHE_DIR, db=Database(DATA_DIR / "singit.db"))
    return store


def get_takes() -> TakeStore:
    global takes
    db = get_store().db
    if takes is None or takes.db is not db:
        takes = TakeStore(db, db.path.parent / "recordings")
    return takes


def _yield_to_browser():
    """Preparing a song uses every core. Run below normal priority so the live view stays smooth meanwhile."""
    try:
        if os.name == "nt":
            import ctypes
            kernel32 = ctypes.windll.kernel32
            kernel32.GetCurrentProcess.restype = ctypes.c_void_p
            kernel32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
            kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), 0x4000)  # BELOW_NORMAL_PRIORITY_CLASS
        else:
            os.nice(5)
    except Exception:  # noqa: BLE001
        pass  # only a nicety


@asynccontextmanager
async def lifespan(_app):
    _yield_to_browser()
    db = get_store().db  # also starts the song workers and picks up unfinished songs
    get_takes().sweep()
    try:
        db.backup(db.path.parent / "backups")
    except Exception as e:  # noqa: BLE001
        print(f"Couldn't back up the database: {e}")
    yield


app = FastAPI(title="Singit Engine", lifespan=lifespan)

LOCAL = {"localhost", "127.0.0.1", "[::1]", "testserver"}


@app.middleware("http")
async def only_this_computer(request: Request, call_next):
    """The engine has no login because only your own browser should reach it. Refuse requests that another
    website sends to it behind your back."""
    def host(value: str) -> str:
        value = value.split("://", 1)[-1].split("/", 1)[0]
        return value.rsplit(":", 1)[0] if not value.endswith("]") else value

    origin = request.headers.get("origin")
    if host(request.headers.get("host", "")) not in LOCAL or (origin and host(origin) not in LOCAL):
        return JSONResponse({"detail": "Singit only answers to this computer."}, status_code=403)
    return await call_next(request)


async def _read_upload(f: UploadFile) -> bytes:
    data = await f.read()
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "That file is too big (max 160 MB).")
    if not data:
        raise HTTPException(400, "The file was empty. Please record or choose the file again.")
    return data


def _track_from_bytes(data: bytes):
    try:
        y = load_audio(data, sr=SR)
    except AudioDecodeError as e:
        raise HTTPException(400, str(e))
    return track_pitch(y, SR)


@app.get("/api/health")
def health():
    return {"ok": True, "version": VERSION}


@app.post("/api/freestyle")
async def freestyle(audio: UploadFile = File(...)):
    data = await _read_upload(audio)

    def work():
        report = analyze_freestyle(_track_from_bytes(data))
        return {**report, "take": get_takes().add("freestyle", report, data)}

    try:
        return await asyncio.to_thread(work)
    except AnalysisError as e:
        raise HTTPException(422, str(e))


class YoutubeIn(BaseModel):
    url: str


def _public(meta: dict, scores: dict | None = None) -> dict:
    """A song as the app shows it: clean names, and your scores for it."""
    name, artist = display_names(meta)
    mine = (get_store().db.song_scores() if scores is None else scores).get(meta["id"], {})
    return {**meta, "name": name, "by": artist, "best": mine.get("best"), "take_count": mine.get("take_count", 0),
            "takes": mine.get("takes", [])}


@app.get("/api/songs")
def list_songs():
    scores = get_store().db.song_scores()
    return [_public(m, scores) for m in get_store().list()]


@app.post("/api/songs/youtube")
def add_youtube(body: YoutubeIn):
    try:
        song_id = get_store().start_youtube(body.url.strip())
    except SongError as e:
        raise HTTPException(400, str(e))
    return _public(get_store().get(song_id))


@app.post("/api/songs/playlist")
def add_playlist(body: YoutubeIn):
    try:
        return get_store().start_playlist(body.url.strip())
    except SongError as e:
        raise HTTPException(400, str(e))


@app.post("/api/songs/upload")
async def add_upload(file: UploadFile = File(...)):
    data = await _read_upload(file)
    try:
        song_id = get_store().start_upload(data, file.filename or "song")
    except SongError as e:
        raise HTTPException(400, str(e))
    return _public(get_store().get(song_id))


def _song_or_404(song_id: str) -> dict:
    meta = get_store().get(song_id)
    if not meta:
        raise HTTPException(404, "Song not found. It may have been deleted.")
    return meta


@app.get("/api/songs/{song_id}")
def get_song(song_id: str):
    return _public(_song_or_404(song_id))


@app.delete("/api/songs/{song_id}")
def delete_song(song_id: str):
    _song_or_404(song_id)
    get_store().delete(song_id)
    return {"ok": True}


@app.get("/api/songs/{song_id}/melody")
def get_melody(song_id: str):
    meta = _song_or_404(song_id)
    if meta.get("status") != "ready":
        raise HTTPException(409, "This song is still being prepared.")
    return get_store().melody(song_id)


def _check_key(shift: int) -> int:
    if shift not in KEYS:
        raise HTTPException(400, "A song can be moved by up to 6 steps in each direction.")
    return shift


@app.get("/api/songs/{song_id}/audio/{track}")
async def get_audio(song_id: str, track: str, key: int = 0):
    """The song, or only its music. In another key it is made on request, which takes a few seconds the first time."""
    if track not in ("original", "instrumental"):
        raise HTTPException(404, "Unknown track.")
    _song_or_404(song_id)
    if not get_store().file(song_id, f"{track}.mp3"):
        raise HTTPException(404, "This track isn't ready yet.")
    folder = get_store().dir / song_id
    if _check_key(key) and not is_ready(folder, key):
        await _move(song_id, key)
    return FileResponse(moved_file(folder, track, key), media_type="audio/mpeg")


async def _move(song_id: str, shift: int):
    try:
        await asyncio.to_thread(move_song, get_store().dir / song_id, shift)
    except Exception as e:  # noqa: BLE001
        print(f"Couldn't move {song_id} by {shift}: {e}")
        raise HTTPException(500, "The music couldn't be moved to that key. Try another key, or use the original one.")


def _key_info(song_id: str, meta: dict) -> dict:
    shift = meta.get("key_shift") or 0
    info = {"shift": shift, "ready": shift == 0 or is_ready(get_store().dir / song_id, shift), "suggested": None, "fits": None}
    voice = get_takes().voice()
    if voice:
        info["fits"] = fits(get_store().melody(song_id)["notes"], voice)
        info["suggested"] = suggest(info["fits"])
    return info


@app.get("/api/songs/{song_id}/key")
def get_key(song_id: str):
    """The key this song is set to, and how well each key suits your voice."""
    return _key_info(song_id, _ready_or_409(song_id))


class KeyIn(BaseModel):
    shift: int


@app.put("/api/songs/{song_id}/key")
async def put_key(song_id: str, body: KeyIn):
    """Remember the key. The page then asks /key/prepare for the music, so choosing stays instant."""
    _ready_or_409(song_id)
    meta = get_store().db.change_song(song_id, {"key_shift": _check_key(body.shift)})
    return _key_info(song_id, meta)


@app.post("/api/songs/{song_id}/key/prepare")
async def prepare_key(song_id: str, body: KeyIn):
    _ready_or_409(song_id)
    await _move(song_id, _check_key(body.shift))
    return {"ready": True, "shift": body.shift}


def _ready_or_409(song_id: str) -> dict:
    meta = _song_or_404(song_id)
    if meta.get("status") != "ready":
        raise HTTPException(409, "This song is still being prepared.")
    return meta


@app.get("/api/songs/{song_id}/lyrics")
async def get_lyrics(song_id: str):
    """Lyrics for the sing screen. Looks them up automatically the first time."""
    meta = _ready_or_409(song_id)
    doc = get_store().lyrics(song_id)
    if doc is None and meta.get("lyrics_status") in (None, "error"):  # never tried, or offline the last time
        doc = await asyncio.to_thread(get_store().auto_lyrics, song_id)
        meta = _song_or_404(song_id)
    if doc is None:
        import lyrics as ly
        artist, track = ly.guess_query(meta)
        return {"found": False, "status": meta.get("lyrics_status"), "error": meta.get("lyrics_error"),
                "query": f"{artist} {track}".strip()}
    return {"found": True, **doc}


@app.get("/api/lyrics/search")
async def search_lyrics(q: str):
    import lyrics as ly
    if not q.strip():
        raise HTTPException(400, "Type a song name to search for.")
    try:
        return await asyncio.to_thread(ly.search, q.strip())
    except ly.LyricsError as e:
        raise HTTPException(502, str(e))


class LyricsIn(BaseModel):
    lrclib_id: int | None = None
    text: str | None = None


@app.put("/api/songs/{song_id}/lyrics")
async def put_lyrics(song_id: str, body: LyricsIn):
    import lyrics as ly
    _ready_or_409(song_id)
    try:
        if body.lrclib_id is not None:
            doc = await asyncio.to_thread(get_store().lyrics_from_lrclib, song_id, body.lrclib_id)
        elif body.text and body.text.strip():
            doc = await asyncio.to_thread(get_store().lyrics_from_text, song_id, body.text)
        else:
            raise HTTPException(400, "Pick a search result or paste some lyrics.")
    except (ly.LyricsError, SongError) as e:
        raise HTTPException(400, str(e))
    return {"found": True, **doc}


class OffsetIn(BaseModel):
    offset: float


@app.put("/api/songs/{song_id}/lyrics/offset")
def put_lyrics_offset(song_id: str, body: OffsetIn):
    _ready_or_409(song_id)
    try:
        return {"found": True, **get_store().set_lyrics_offset(song_id, body.offset)}
    except SongError as e:
        raise HTTPException(404, str(e))


@app.delete("/api/songs/{song_id}/lyrics")
def delete_lyrics(song_id: str):
    _ready_or_409(song_id)
    get_store().remove_lyrics(song_id)
    return {"ok": True}


@app.post("/api/songs/{song_id}/score")
async def score_song(song_id: str, audio: UploadFile = File(...), offset: float = Form(0.0),
                     sung_until: float | None = Form(None), sung_from: float = Form(0.0), key: int = Form(0),
                     free_key: bool = Form(False)):
    _check_key(key)
    meta = _song_or_404(song_id)
    if meta.get("status") != "ready":
        raise HTTPException(409, "This song is still being prepared.")
    data = await _read_upload(audio)
    melody = get_store().melody(song_id)

    def work():
        strictness = read_settings(get_store().db)["strictness"]
        report = compare_to_song(melody, _track_from_bytes(data), offset_s=offset, sung_until_s=sung_until,
                                 sung_from_s=sung_from, hit_cents=HIT_CENTS[strictness], key_shift=key, free_key=free_key)
        name, by = display_names(meta)
        song = {"id": song_id, "name": name, "by": by, "thumbnail": meta.get("thumbnail"), "note_count": meta.get("note_count")}
        return {**report, "take": get_takes().add("song", report, data, song=song)}

    try:
        return await asyncio.to_thread(work)
    except AnalysisError as e:
        raise HTTPException(422, str(e))


# ---------- your voice ----------

@app.get("/api/voice")
def get_voice():
    return {"voice": get_takes().voice()}


@app.post("/api/voice")
async def test_voice(audio: UploadFile = File(...), marks: str = Form("[]")):
    """The guided voice test. marks: JSON list of the seconds at which its second and third part began."""
    data = await _read_upload(audio)
    try:
        parts = [float(m) for m in json.loads(marks)]
    except (ValueError, TypeError):
        raise HTTPException(400, "The voice test sent something unreadable. Try it again.")
    try:
        profile = await asyncio.to_thread(lambda: profile_from_test(_track_from_bytes(data), parts))
    except AnalysisError as e:
        raise HTTPException(422, str(e))
    get_takes().set_voice(profile)
    return {"voice": get_takes().voice()}


@app.delete("/api/voice")
def forget_voice():
    get_takes().set_voice(None)
    return {"voice": get_takes().voice()}


# ---------- your takes ----------

def _take_or_404(take_id: int) -> dict:
    t = get_store().db.take(take_id)
    if not t:
        raise HTTPException(404, "That take isn't there any more.")
    return t


@app.get("/api/takes")
def list_takes(song_id: str | None = None, limit: int = 40, before: float | None = None):
    return get_store().db.takes(song_id, max(1, min(limit, 200)), before)


@app.get("/api/takes/{take_id}")
def get_take(take_id: int):
    """A take with its full report, and the song's lyrics if it is still in the library."""
    t = _take_or_404(take_id)
    db = get_store().db
    lyrics = db.lyrics(t["song_id"]) if t["song_id"] else None
    song = db.song(t["song_id"]) if t["song_id"] else None
    return {**t, "report": db.take_report(take_id), "lyrics": {"found": True, **lyrics} if lyrics else {"found": False},
            "song_ready": bool(song and song.get("status") == "ready"), "song_duration": (song or {}).get("duration")}


@app.get("/api/takes/{take_id}/audio")
def get_take_audio(take_id: int):
    _take_or_404(take_id)
    path = get_takes().audio_path(take_id)
    if not path:
        raise HTTPException(404, "There is no recording of this take.")
    return FileResponse(path, media_type="audio/ogg")


class TakeIn(BaseModel):
    starred: bool


@app.put("/api/takes/{take_id}")
def change_take(take_id: int, body: TakeIn):
    _take_or_404(take_id)
    get_store().db.star_take(take_id, body.starred)
    return _take_or_404(take_id)


@app.delete("/api/takes/{take_id}")
def delete_take(take_id: int):
    _take_or_404(take_id)
    get_takes().delete(take_id)
    return {"ok": True}


@app.get("/api/progress")
def get_progress():
    db = get_store().db
    return {**db.progress(), "goal_minutes": read_settings(db)["goal_minutes"]}


# ---------- settings and your data ----------

@app.get("/api/settings")
def get_settings():
    return read_settings(get_store().db)


@app.put("/api/settings")
def put_settings(values: dict):
    try:
        return change_settings(get_store().db, values)
    except SettingError as e:
        raise HTTPException(400, str(e))


@app.get("/api/storage")
def get_storage():
    def size(folder: Path) -> int:
        return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) if folder.exists() else 0
    db = get_store().db
    recordings = db.row("SELECT COUNT(*) AS n, COALESCE(SUM(audio_bytes), 0) AS b FROM takes WHERE audio IS NOT NULL")
    return {"songs": len(get_store().list()), "songs_bytes": size(get_store().dir), "recordings": recordings["n"],
            "recordings_bytes": recordings["b"], "takes": db.row("SELECT COUNT(*) AS n FROM takes")["n"],
            "folder": str(db.path.parent.resolve())}


@app.get("/api/history.csv")
def get_history_csv():
    # the byte order mark makes Excel read Hindi titles correctly
    return Response("\ufeff" + get_takes().csv(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="singit-history.csv"'})


@app.delete("/api/recordings")
def delete_recordings():
    return {"deleted": get_takes().delete_recordings()}


@app.delete("/api/takes")
def delete_all_takes():
    return {"deleted": get_takes().delete_all()}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000)
