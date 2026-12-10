# Singit developer guide

For anyone who changes the code. The pictures are in [Singit flows](flows.md), the reasons behind the choices in *Singit decisions*.

## The big picture

Singit is two programs on one computer:

- **Engine** (`ai_engine/`): Python 3.13 with FastAPI, at `127.0.0.1:8000`. Prepares songs, scores takes, keeps the data.
- **Web page** (`frontend/`): Vue 2.7 with Vite 7, at `localhost:8080`. Records, shows the live note, plays and draws everything. It passes all `/api` calls on to the engine.

| Job | Tool |
|---|---|
| Splitting voice and music | Demucs `htdemucs`, on the processor with PyTorch |
| Moving a song to another key | Signalsmith Stretch (`python-stretch`) for the music, Rubber Band in ffmpeg for the singer |
| Finding notes in a recording | pYIN from librosa, with our own faster decoder |
| Finding your note live | YIN, our own JavaScript |
| Reading and writing audio | PyAV, soundfile, ffmpeg (through imageio-ffmpeg) |
| YouTube | yt-dlp, which uses the installed Node.js |
| Lyrics | lrclib.net |
| Data | SQLite |
| Drawing | Canvas 2D, and WebGL for the background |

## Run it

First time:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

Every time:

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

For development, start the two parts in separate windows to see their messages. The engine, from `ai_engine`:

```powershell
.\venv\Scripts\python.exe main.py
```

The page, from `frontend`:

```powershell
npm run dev
```

The page updates by itself when you save a file. The engine doesn't: stop it with Ctrl+C and start it again.

### Run the tests

From `ai_engine`:

```powershell
.\venv\Scripts\python.exe -m pytest -p no:anyio
```

There are 82 tests. They sing with computer-made voices (`tests/synth.py`), so no microphone is needed. The frontend has no automated tests, so check it by hand in the browser.

### Run a second copy for experiments

This keeps your real songs and takes safe. Set these before starting:

| Variable | For | Meaning |
|---|---|---|
| `SINGIT_CACHE` | engine | Folder for prepared songs |
| `SINGIT_DATA` | engine | Folder for the database and recordings |
| `SINGIT_PORT` | page | Port of the page |
| `SINGIT_ENGINE` | page | Address of the engine to use |

The engine's own port is fixed in the last line of `main.py`. To run a second engine, start it with uvicorn and another port.

## The engine, file by file

| File | What it does |
|---|---|
| `main.py` | All API routes. Refuses requests that don't come from this computer |
| `songs.py` | The song library: download, split, find the melody, resume after a restart |
| `pitch.py` | Audio to pitch (50 values per second), and pitch to notes |
| `fast_viterbi.py` | Makes pYIN about 15 times faster with the same result |
| `compare.py` | Scores a take against a song, and writes the advice |
| `freestyle.py` | Scores a freestyle take: range, key, vibrato, breath |
| `lyrics.py` | Searches lyrics and lines them up with the singing |
| `db.py` | The database: tables, upgrades, backups, progress numbers |
| `takes.py` | Saves takes and recordings, checks the settings, and works out your voice profile |
| `voice.py` | The voice test, your range, how well each key suits you, and which key you sang in |
| `transpose.py` | Moves the music and the singer of a song to another key, and keeps the last three keys |
| `audio_io.py` | Reads any audio format, saves recordings as Opus |
| `music.py` | Note names and key detection |

## The page, file by file

`App.vue` holds the menu and switches pages. The main components:

| Component | What it shows |
|---|---|
| `FreestyleMode`, `FreestyleReport` | Freestyle, and its result |
| `SongMode`, `SongList`, `AddSongs`, `SongPending` | The library |
| `SingAlong` | The song page and the stage. The largest component |
| `SongReport`, `ListenBack` | The result of a song, and listening back |
| `ProgressPage`, `TakeView` | History, and one old take |
| `SettingsPage` | Settings |
| `VoiceTest` | The one-minute voice test, over any page |
| `KeyStylePicker` | The six key styles, each with a live preview |

The logic that isn't a screen is in `src/lib/`:

| File | What it does |
|---|---|
| `recorder.js` | Microphone, recording and live pitch |
| `pitch.js` | Finds the note in a short piece of sound |
| `takePlayer.js` | Plays your recording and the song exactly together |
| `stage.js` | Draws the sing-along view: the keyboard, the notes, the line of now |
| `voiceKeys.js` | Draws the keys in freestyle and in the voice test |
| `keys.js` | The six key styles. Only looks: geometry and judging stay in `stage.js` |
| `voice.js` | Your voice profile, shared by all pages |
| `compass.js` | Draws the note circle |
| `pianoRoll.js` | Draws the charts |
| `ambience.js` | The living background |
| `themes.js`, `prefs.js` | Themes and settings |
| `api.js` | Every call to the engine, in one place |

Colors, spacing and buttons are in `src/assets/main.css`.

## How a song gets ready

1. `POST /api/songs/youtube`, `/playlist` or `/upload` creates the song and puts it in line.
2. The download worker fetches the sound. The preparation worker takes the next finished download. They run side by side.
3. Demucs splits the voice from the rest. The rest becomes `instrumental.mp3`.
4. `track_pitch` reads the voice, and `segment_notes` turns it into notes. The result is `melody.json`.
5. The lyrics are looked up and lined up with the singing.

The status goes `queued`, `downloading`, `waiting`, `separating`, `analyzing`, `ready`, or `error` with a message the user can read. An uploaded file skips the downloading steps.

Preparing takes about 0.65 times the length of the song. Nearly all of it is Demucs.

> **When you change how melodies are made**
>
> Raise `MELODY_VERSION` in `songs.py`. At the next start, all songs get a new melody from the saved voice, without running Demucs again.

## How a song take is scored

`compare_to_song` in `compare.py`:

1. Move the singer's notes by the song's key (`key_shift`), if it was moved.
2. Line up the recording with the song, using the start time the page measured.
3. Find the remaining delay, up to 0.75 seconds either way, and remove it.
4. Find the key you sang in (`find_key` in `voice.py`). Without music (`free_key`), judge in that key. With music, keep the music's key, and if you followed the tune in another key, add `own_key` with the score you would have had there.
5. Find whole-octave differences and remove them.
6. Judge each note of the singer. Sung for less than 30% of its length means *missed*. Otherwise the middle pitch decides: *hit*, *flat* or *sharp*. The limit is `HIT_CENTS` in `takes.py` (70, 50 or 30).
7. Work out the scores:

```text
overall = 0.40 pitch + 0.25 notes hit + 0.15 timing + 0.10 completion + 0.10 steadiness
```

- **Pitch:** 100 for 10 cents off or less, falling to 0 at 200 cents.
- **Timing:** the share of notes that start within 0.15 seconds of the singer.
- Scoring begins about one second before your first sound, so staying silent in the intro costs nothing.

Freestyle: `0.6 accuracy + 0.3 steadiness + 0.1 notes in tune`.

## The API

| Route | What it does |
|---|---|
| `GET /api/health` | Is the engine there, and which version? |
| `POST /api/freestyle` | Score a freestyle recording |
| `GET /api/songs` | The library |
| `POST /api/songs/youtube`, `/playlist`, `/upload` | Add songs |
| `GET`, `DELETE /api/songs/{id}` | One song |
| `GET /api/songs/{id}/melody` | The singer's notes |
| `GET /api/songs/{id}/audio/{original or instrumental}` | The music. `?key=-3` gives it in another key |
| `GET`, `PUT`, `DELETE /api/songs/{id}/lyrics` | Lyrics |
| `PUT /api/songs/{id}/lyrics/offset` | Move the lyrics earlier or later |
| `GET /api/lyrics/search` | Search for other lyrics |
| `POST /api/songs/{id}/score` | Score a take. `key` and `free_key` say how it was sung |
| `GET`, `PUT /api/songs/{id}/key` | The song's key, and how well each key suits your voice |
| `POST /api/songs/{id}/key/prepare` | Move the music to a key, about 20 seconds the first time |
| `GET`, `POST`, `DELETE /api/voice` | Your voice profile. `POST` takes the voice test recording |
| `GET`, `DELETE /api/takes` | All takes |
| `GET`, `PUT`, `DELETE /api/takes/{id}` | One take. `PUT` changes its star |
| `GET /api/takes/{id}/audio` | Its recording |
| `GET /api/progress` | Streak, goal and calendar |
| `GET`, `PUT /api/settings` | Settings |
| `GET /api/storage` | Space used |
| `GET /api/history.csv` | Scores as a table |
| `DELETE /api/recordings` | Delete recordings, keep the scores |

While the engine runs, `http://localhost:8000/docs` lists all routes and lets you try them.

## The data

```mermaid
erDiagram
    SONGS ||--o{ TAKES : "is sung in"
    SONGS {
        text id PK
        text status
        real created
        real updated
        json meta "title, length, range, progress"
        json lyrics
    }
    TAKES {
        int id PK
        text kind "song or freestyle"
        text song_id "kept when the song is removed"
        real at
        real seconds
        int overall
        real coverage
        json scores
        int starred
        text audio "file name of the recording"
        blob report "full report, compressed"
        int key_shift "steps the music was moved"
        json pitches "seconds sung on each note"
    }
    SETTINGS {
        text key PK
        json value
    }
```

This shows the main columns. All of them are in `SCHEMA` in `db.py`.

| Folder | Content |
|---|---|
| `ai_engine/data/singit.db` | The database |
| `ai_engine/data/recordings/` | Your takes, as small `.ogg` files |
| `ai_engine/data/backups/` | A copy of the database for each of the last 5 days of use |
| `ai_engine/cache/` | One folder per song: `source.*`, `original.mp3`, `instrumental.mp3`, `vocals.wav`, `melody.json`, and moved keys like `original.key-3.mp3` |

## How to make common changes

**Change the database.** Add a new script at the end of the `SCHEMA` list in `db.py`. Never edit an old one, because existing databases have already run it.

**Add a setting.** Add it to `SETTINGS` in `takes.py` with its default and allowed values, to the defaults in `lib/prefs.js`, and to `SettingsPage.vue`.

**Add a theme.** Add it to `lib/themes.js`, and allow its name in `SETTINGS` in `takes.py`.

**Change what the page expects from the engine.** Raise `VERSION` in `main.py` and `ENGINE` in `App.vue` together. The page then tells people to restart an old engine.

**Add a key style.** Add it to `KEY_STYLES` and `STYLES` in `lib/keys.js`, drawing every state of a note and a key, and allow its name for `key_style` in `takes.py`. Follow the game UI skill in `.claude/skills/game-ui-ux`.

**Change the scoring.** Change `compare.py` and run the tests. Then score a few real songs with the singer's own voice, which should stay above 90.

## How keys work

The research is in *Singing in your own key*. In the code:

| Where | What happens |
|---|---|
| `voice.py` | The profile comes from the voice test (kept in the settings table as `voice_test`), or is guessed from your takes. `grow` adds notes you held in at least two takes |
| `voice.py`, `fits` | For each key from -6 to 6 and each octave: how much of the song is inside your range, and how much strain it would be. `suggest` picks the easiest, preferring small moves |
| `songs` meta | The chosen key is `key_shift` in the song's details |
| `transpose.py` | Makes `original.key+3.mp3` and `instrumental.key+3.mp3` on first request, in about 20 seconds, keeping the loudness and the timing |
| `compare.py` | Scores in the chosen key, or in the key you sang without music |
| `SingAlong.vue` | The key panel, the moved notes on the stage, and the octave you sing in, known from your profile before you start |
| `takePlayer.js` | Plays the music back in the key you sang in |

## The look while singing

The stage and the keys follow the game UI skill in `.claude/skills/game-ui-ux`: the world holds still, every action gets an answer where you are looking, and everything is made of one material. In practice:

- The range of the stage is fixed once per song (`rangeOf` in `stage.js`). Notes outside it are pinned to the edge.
- Texts that change while you sing sit in boxes of fixed size.
- A style in `keys.js` only decides how a state looks. It can never move a note or change a score.

## Known limits

- It follows one voice. Duets, rap and thick harmonies work less well.
- Vue 2 no longer gets updates. It works, but plan a move to Vue 3 before the app grows a lot.
- No automated tests for the page.
- Moved music is made on the computer that plays it, so the first use of each key takes about 20 seconds.

## Rules worth keeping

- Every error message says what to do next.
- Nothing leaves the computer, except YouTube downloads and the title and artist for lyrics.
- Echo cancellation, noise suppression and automatic gain stay **off** for the microphone. They bend the pitch.
- Sounds that must fit together use one audio clock. Never start them with timers.

## See also

[Singit user guide](user-guide.md), *Singit roadmap*, *Singit on Windows*, *Singit on Android*

Names in *italics* under "See also" and in the text are notes in the Singit folder of the Obsidian vault.
