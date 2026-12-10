"""Move a prepared song into another key without changing its speed.

The music and the singer are moved separately. Music goes through Signalsmith Stretch, which keeps drums crisp. The
singer goes through Rubber Band (part of ffmpeg) with the sound of the mouth kept in place, otherwise a lowered singer
sounds like a giant and a raised one like a chipmunk.
"""
import subprocess
import tempfile
import threading
from pathlib import Path

import numpy as np

from audio_io import load_audio

SR = 44100
KEEP = 3  # keys kept ready per song; older ones are made again when needed
TRACKS = ("original", "instrumental")

_locks: dict[str, threading.Lock] = {}
_guard = threading.Lock()


def moved_file(folder: Path, track: str, shift: int) -> Path:
    return folder / (f"{track}.key{shift:+d}.mp3" if shift else f"{track}.mp3")


def is_ready(folder: Path, shift: int) -> bool:
    return all(moved_file(folder, t, shift).exists() for t in TRACKS)


def move_song(folder: Path, shift: int) -> None:
    """Make both tracks in this key, if they aren't there yet. Takes about 10 seconds."""
    if shift == 0:
        return
    with _guard:
        lock = _locks.setdefault(str(folder), threading.Lock())
    with lock:  # the page may ask for the same key twice
        if not is_ready(folder, shift):
            _make(folder, shift)
        _tidy(folder, shift)


def _make(folder: Path, shift: int) -> None:
    from songs import _write_mp3
    full = load_audio(str(folder / "original.mp3"), sr=SR, mono=False)
    music = load_audio(str(folder / "instrumental.mp3"), sr=SR, mono=False)
    n = min(full.shape[1], music.shape[1])
    full, music = full[:, :n], music[:, :n]
    gain = _music_gain(full, music)
    singer: dict = {}

    def voice():
        try:
            singer["moved"] = move_voice((full - gain * music).mean(axis=0), shift)
        except Exception as e:  # noqa: BLE001
            singer["error"] = e

    other = threading.Thread(target=voice)
    other.start()
    moved = move_music(music, shift)
    other.join()
    if "moved" in singer:
        both = gain * moved + singer["moved"][None, :]
    else:
        print(f"Moving the singer separately failed, moving the whole mix instead: {singer['error']}")
        both = move_music(full, shift)

    def save(track, audio, like):
        target = moved_file(folder, track, shift)
        part = target.with_name(f"part-{target.name}")
        _write_mp3(_as_loud_as(audio, like), SR, part)
        part.replace(target)

    other = threading.Thread(target=save, args=("instrumental", moved, music))
    other.start()
    save("original", both, full)
    other.join()


def _as_loud_as(audio: np.ndarray, like: np.ndarray) -> np.ndarray:
    """Moving changes the peaks of a sound but not its loudness. Keep the loudness, and round off the few peaks that
    now go over the top instead of turning everything down."""
    audio = audio * (float(np.sqrt(np.mean(like ** 2))) / max(1e-9, float(np.sqrt(np.mean(audio ** 2)))))
    knee, top = 0.8, 0.94  # mp3 adds a little overshoot of its own
    over = np.abs(audio) > knee
    return np.where(over, np.sign(audio) * (knee + (top - knee) * np.tanh((np.abs(audio) - knee) / (top - knee))), audio)


def _music_gain(full: np.ndarray, music: np.ndarray) -> float:
    """The saved music may be quieter than it is in the song (it is turned down when it would clip). Compare them where
    the singer pauses: there, the song is only music."""
    size = SR // 2
    n = full.shape[1] // size
    a = full[:, : n * size].reshape(2, n, size)
    b = music[:, : n * size].reshape(2, n, size)
    power = np.einsum("cns,cns->n", b, b)
    loud = power > np.percentile(power, 30)
    if not loud.any():
        return 1.0
    g = np.einsum("cns,cns->n", a, b)[loud] / power[loud]
    left = np.einsum("cns,cns->n", a, a)[loud] - g * g * power[loud]
    purest = np.argsort(left / power[loud])[: max(3, int(loud.sum() * 0.1))]
    return float(np.clip(np.median(g[purest]), 0.8, 2.5))


def move_music(audio: np.ndarray, shift: float) -> np.ndarray:
    """audio: (channels, n) at 44.1 kHz. Same shape back, in time with the input."""
    from python_stretch import Signalsmith
    n = audio.shape[1]
    stretch = Signalsmith.Stretch()
    stretch.preset(audio.shape[0], SR)
    stretch.setTransposeSemitones(float(shift), 8000 / SR)  # above 8 kHz it's mostly breath and cymbals: move those less
    out = np.asarray(stretch.process(np.ascontiguousarray(np.pad(audio, ((0, 0), (0, SR // 4))), dtype=np.float32)))
    return np.pad(out[:, :n], ((0, 0), (0, max(0, n - out.shape[1]))))


def move_voice(audio: np.ndarray, shift: float) -> np.ndarray:
    """audio: mono, at 44.1 kHz. A lead singer sits in the middle, so one channel is enough, and twice as fast."""
    import soundfile as sf
    from songs import ffmpeg_exe
    n = len(audio)
    with tempfile.TemporaryDirectory(prefix="singit-") as d:
        src, dst = Path(d) / "in.wav", Path(d) / "out.wav"
        sf.write(str(src), audio.T, SR, subtype="FLOAT")
        r = subprocess.run([ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(src), "-af",
                            f"rubberband=pitch={2 ** (shift / 12):.8f}:formant=preserved:pitchq=quality",
                            "-c:a", "pcm_f32le", str(dst)], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(r.stderr[-300:])
        out, _ = sf.read(str(dst), dtype="float32")
    return np.pad(out[:n], (0, max(0, n - len(out))))


def _tidy(folder: Path, current: int) -> None:
    """Moved music can always be made again, so keep only the keys used last."""
    moved_file(folder, "original", current).touch()
    ages: dict[str, float] = {}
    for f in folder.glob("*.key*.mp3"):
        key = f.name.split(".key")[1]
        ages[key] = max(ages.get(key, 0), f.stat().st_mtime)
    for key in sorted(ages, key=ages.get, reverse=True)[KEEP:]:
        for t in TRACKS:
            try:
                (folder / f"{t}.key{key}").unlink(missing_ok=True)
            except PermissionError:  # still playing on Windows
                pass
