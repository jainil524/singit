<div align="center">

<img src="frontend/public/mark.svg" width="88" alt="" />

# Singit

**Learn to sing with a golden instrument that listens.**
Singit shows every note you sing as it happens, scores you against real songs, and tells you exactly what to practice.
It fits songs to your voice, and everything runs on your own computer.

<img src="docs/images/stage.gif" width="880" alt="Singing along: notes travel toward a golden keyboard, held notes fill with light, and the lyrics stay in place above." />

</div>

## What it does

| | |
|---|---|
| <img src="docs/images/freestyle.webp" alt="Freestyle: a golden note circle and a keyboard with the voice rising from the key being sung" /> | **Freestyle.** Sing anything. A circle of the 12 notes and a keyboard show where your voice is, to the cent. Afterwards you get a score, your range, key, steadiness, vibrato and breath, with advice. |
| <img src="docs/images/song-key.webp" alt="The key panel of a song: three steps higher is best for this voice, with bars for every key" /> | **Songs in your key.** Add a song from YouTube or your own files. Singit lifts the singer's voice out of the music and turns it into notes. A one-minute voice test finds your range, and every song suggests the key that suits you. The music, the notes and your score move together. |
| <img src="docs/images/stage.webp" alt="The sing-along stage with a fixed keyboard, the note to sing lit, and the lyrics" /> | **Sing along.** The notes travel toward a fixed keyboard. The key to sing lights up, your voice glows on the line of now, and held notes fill with light. Nothing on the screen moves while you sing. |
| <img src="docs/images/own-key.webp" alt="A result that says: right tune, other key, with a button to move the song" /> | **Fair results.** Every note you hit, missed, or sang too high or low, and the parts worth practicing. Sang the right tune in another key? Singit says so, shows what it was worth in your key, and moves the song for you. Sing with no music at all, and any key counts. |
| <img src="docs/images/key-styles.webp" alt="Six key styles: Gilded, Resonance, Ember, Crystal, Silk and Ink" /> | **Six key styles.** Gilded, Resonance, Ember, Crystal, Silk and Ink. Each one is a complete look for notes, keys and your voice, with a live preview. Only the look changes, never the notes or the score. |
| <img src="docs/images/progress.webp" alt="Progress: days in a row, minutes this week, average score, a practice calendar and a score chart" /> | **Progress.** Every take is kept with its score, full report and recording, plus your streak, daily goal and practice calendar. Listen back line by line, next to the singer, in the key you sang in. |

<details>
<summary>More pictures</summary>

<img src="docs/images/report.webp" alt="A result with the score, grade and measures" />
<img src="docs/images/voice-test.webp" alt="The voice test result: F2 to G4 on a golden keyboard" />
<img src="docs/images/song.webp" alt="A song page" />

The songs in these pictures were composed and synthesized for Singit's demo, so no one else's music, cover art or lyrics appear.
</details>

## Get started

You need Windows, [Python 3.11 or newer](https://www.python.org/downloads/) and [Node.js LTS](https://nodejs.org/). Then, in this folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

Your browser opens Singit. Allow the microphone, and **wear headphones** when you sing along, so the microphone hears only you.

The first setup downloads about 1.3 GB of Python packages and an 84 MB voice-separation model. After that, Singit works offline, except for downloading songs and looking up lyrics.

## How it works

```mermaid
flowchart LR
    Mic((Your voice)) --> Page
    subgraph PC[Your computer]
        Page[Web page<br/>live notes, stage, charts] <-->|/api| Engine[Engine in Python<br/>FastAPI]
        Engine --> Prep[Song preparation<br/>Demucs, pYIN]
        Engine --> Score[Scoring and advice]
        Engine --> Keys[Keys<br/>voice profile, moved music]
        Prep --> Store[(SQLite and files)]
        Score --> Store
        Keys --> Store
    end
```

1. **Preparing a song.** Demucs separates the singer from the music. pYIN, with a decoder about 15 times faster than the original, turns the singer's voice into notes, 50 times a second.
2. **Singing.** The page finds your note live with YIN and draws it on the stage. Song, recording and picture share one audio clock.
3. **Scoring.** The engine removes the sound delay, forgives whole octaves, finds the key you sang in, and judges every note: pitch 40%, notes hit 25%, timing 15%, completion 10%, steadiness 10%.
4. **Keys.** Signalsmith Stretch moves the music, and Rubber Band moves the singer while keeping the voice natural. A key takes about 20 seconds to prepare, once.

| Part | Technology |
|---|---|
| Engine | Python 3.13, FastAPI, librosa, Demucs on PyTorch (CPU), PyAV, python-stretch, yt-dlp |
| Web page | Vue 2.7, Vite 7, Canvas 2D and WebGL, Web Audio with an AudioWorklet |
| Data | SQLite (WAL) with daily backups; songs and recordings as files |
| Tests | 82 engine tests with synthetic singers: `ai_engine\venv\Scripts\python -m pytest -p no:anyio` |

## Documentation

- [User guide](docs/user-guide.md): every screen and setting, how to practice, and what to do when something goes wrong
- [How it works, in pictures](docs/flows.md): flows from adding a song to the score
- [Developer guide](docs/developer-guide.md): files, API, data, how scoring and keys work, and how to make common changes
- [Game UI skill](.claude/skills/game-ui-ux/SKILL.md): the design rules behind the stage and the keys

## Your data stays yours

Your voice, recordings, scores and songs never leave your computer. They are kept in `ai_engine/data` and `ai_engine/cache`, which are not part of this repository. Only two things use the internet: downloading a song you add from YouTube, and looking up its lyrics on lrclib.net, which sends the title and artist.

Downloading from YouTube is meant for personal practice. Please respect the rights of the people who made the music.

## Credits and licenses

Singit is built on open-source work. See [THIRD_PARTY.md](THIRD_PARTY.md) for every project and its license.

This repository has no license yet, so all rights are reserved by its author.
