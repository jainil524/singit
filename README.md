# Singit

Singit listens while you sing, shows every note live, and tells you what to practice. Everything runs on your own computer.

- **Freestyle:** sing anything. A circle of the 12 notes shows where your voice is, then you get a score, your range,
  key, steadiness, vibrato, breath length and advice.
- **Songs:** add a song and sing along. Singit lifts the singer's voice out of the music, turns it into notes, and
  draws your voice against them with the lyrics. Afterwards you see every note you hit, missed or sang too high or low,
  and the parts worth practicing.

- **Progress:** every take is kept with its score, full report and recording, plus your streak, daily goal and practice calendar.
- **Settings:** five themes, effects, microphone test, how strict the scoring is, your daily goal, and control over your data.

In every screen **gold is the song and bright light is you**. Notes off pitch are red, and a note you didn't sing is hollow.

More to read: the [user guide](docs/user-guide.md), [how it works in pictures](docs/flows.md) and the [developer guide](docs/developer-guide.md).

## First-time setup

You need [Python 3.11+](https://www.python.org/downloads/) and [Node.js LTS](https://nodejs.org/). Then, in this folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

## Start the app

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

Your browser opens at http://localhost:8080. Allow the microphone when asked, and **wear headphones** when you sing along,
otherwise the mic hears the song too.

## Adding songs

- **One song:** paste a YouTube link.
- **A playlist:** paste its link and choose **Add whole playlist** (up to 50 songs, each up to 12 minutes).
- **Your own files:** choose them, or drop them anywhere on the Songs page.

Each song is prepared once and then kept in `ai_engine/cache/`. Songs wait in line and download while another one is being
prepared. You can close the app at any time; unfinished songs continue the next time you start it.

## Listening back

After singing, the **Overview** shows what you sang, line by line. Play your recording with the music, with the singer or alone,
or compare one line with the **Singer** and **You** buttons. Older takes are under **Progress**.

## Your data

Everything stays on this computer, in `ai_engine/data/`:

- `singit.db` is the database (SQLite): songs, lyrics, scores, reports and settings.
- `recordings/` holds your takes as small audio files (about 0.7 MB per minute).
- `backups/` keeps a copy of the database for each of the last 5 days you used Singit.

To move to another computer, copy `ai_engine/data/` and `ai_engine/cache/`.

## Good to know

- Click the gold melody on a song's page to start from that point. During a long intro, use **Skip to the singing**.
- Singing an octave lower or higher than the singer is fine. You're scored in your own octave.
- A take counts as your best score when it covers at least half of the song.
- Lyrics come from lrclib.net (only the song's title and artist are sent). If they're wrong, use **Change**; if they run
  early or late, use **Earlier** and **Later**.
- YouTube downloading is for personal practice only.

## For developers

- `ai_engine/`: Python, FastAPI. Pitch tracking (pYIN with a faster decoder in `fast_viterbi.py`), Demucs separation,
  scoring. `db.py` is the database, `takes.py` your takes and settings. Tests: `venv\Scripts\python -m pytest -p no:anyio` from `ai_engine/`.
- `frontend/`: Vue 2 and Vite. Design tokens are in `src/assets/main.css`; the drawing code is in `src/lib/`
  (`compass.js` for the note circle, `stage.js` for the sing-along view, `pianoRoll.js` for charts, `ambience.js` for the
  living background). Themes are in `src/lib/themes.js`; to add one, also allow its name in `ai_engine/takes.py`.
- Design notes: `docs/superpowers/specs/`.
