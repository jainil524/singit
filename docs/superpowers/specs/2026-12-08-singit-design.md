# Singit — Design

Date: 2026-12-08

## Intent

A personal app for learning to sing. It listens to you, scores you, shows exactly where you
missed notes, and tells you what to improve. The owner is new to this tech, so the app must
start with one command and give clear messages when something goes wrong.

## Goals

1. **Freestyle mode** — sing anything. Live: current note name, how many cents sharp/flat, a
   scrolling pitch line. After you stop: a full report.
2. **Match the Song mode** — pick a song (YouTube link or local file). The app pulls out the
   singer's voice, turns it into a melody line, and plays the song while you sing along
   (karaoke-style). Live: your pitch line drawn over the singer's melody. After: a
   note-by-note report showing hits, flat/sharp notes, and missed notes, plus a score.
3. Clear, specific coaching tips from both modes.

## Non-goals

- User accounts, cloud hosting, sharing, mobile apps.
- Lyrics display (no reliable free source).
- Judging tone quality/timbre ("sounds nice") — not measurable reliably.

## Anti-goals (failure even if it "works")

- Scores that feel random or punish a man singing a woman's song an octave lower.
- The song bleeding through speakers into the mic and being scored as the user's voice.
- Silent failures — every error must say what to do.

## Constraints

- Windows 11, Python 3.13, Node 24. `ffmpeg` and `yt-dlp` are not installed.
- Runs locally on CPU. Vocal separation (Demucs) takes ~1–3 min per song; results are cached.
- YouTube downloading is for personal practice only.

## Approaches considered

| Approach | Trade-off | Verdict |
|---|---|---|
| **A. Demucs vocal separation + pitch tracking (picked)** | Big install (~1–2 GB, PyTorch), slow first load per song; accurate melody | Only option that gives a trustworthy reference melody |
| B. Pitch-track the full song mix directly | Fast, tiny install; instruments confuse the tracker, melody is garbage | Rejected — breaks the core promise |
| C. Use MIDI/karaoke files as reference | Perfect melody; but user wants arbitrary YouTube/local songs | Rejected — doesn't fit the ask |

The owner handed over technical choices; A is Claude's call.

## Architecture (Claude's calls)

- **Frontend:** keep the existing Vue 2 + Vite app and its visual style. Two tabs: Freestyle
  and Match the Song.
- **Engine:** keep the existing Python FastAPI engine; extend it.
- **Drop the Node/Fastify backend.** It only forwards requests to Python and adds a third
  process that can fail. The Vite dev server proxies `/api` to Python instead.
- **One start script** (`start.ps1`) launches both, and a `setup.ps1` installs everything
  (Python deps incl. Demucs CPU, yt-dlp, ffmpeg via `imageio-ffmpeg`, npm packages).

### Live pitch detection (browser)
- Mic via `getUserMedia` with echo cancellation **off** (it mangles pitch), Web Audio
  `AnalyserNode`, YIN-style pitch detector in JS (~40 ms frames), confidence + volume gate so
  silence/noise draws nothing.
- Drawn on a canvas: piano-roll style, note names on the Y axis, time scrolling on X.
- The browser also records the mic (MediaRecorder) for the final, more accurate analysis.

### Final analysis (Python)
- Decode with PyAV, pYIN pitch tracking (librosa) at 22.05 kHz.
- **Freestyle report:** range (lowest/highest note) and likely voice type, detected key,
  list of notes held, pitch accuracy (cents from nearest note within the key), stability on
  held notes, vibrato (rate & depth), longest phrase (breath), volume consistency, tips.
- **Song report:**
  1. Reference melody: Demucs `htdemucs` → vocals stem → pYIN → segment into notes
     (start, end, MIDI pitch; min length ~120 ms).
  2. Align: estimate the user's latency offset by cross-correlating pitch curves within
     ±500 ms, then shift.
  3. Octave-forgiving: if the user's median pitch is ~12 semitones off the singer's, compare
     an octave down/up and say so.
  4. Per note: user's median pitch in that window → **hit** (≤ 50 cents), **flat/sharp**
     (with cents), or **missed** (no voice). Also timing (late/early start).
  5. Scores: pitch accuracy, notes hit %, timing, stability; overall = weighted.
  6. Tips from the patterns (e.g. "you go flat on high notes above A4", "you come in late").
- Song processing results (vocals melody + instrumental track) cached by song id on disk in
  `ai_engine/cache/`.

### Song playback & bleed
- The app plays the song in the browser while recording. A toggle chooses **original** or
  **instrumental only** (the Demucs accompaniment stem — real karaoke).
- A banner asks for headphones. Song timing starts when playback starts, so mic and song stay
  in sync.

## Left to the builder

Exact scoring weights, colors, chart details, tip wording, and file layout inside each app.
