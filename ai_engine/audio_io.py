"""Decode any audio/video file (webm, mp3, m4a, wav, ...) into a numpy array."""
import io

import av
import librosa
import numpy as np


class AudioDecodeError(Exception):
    pass


def load_audio(src, sr: int = 16000, mono: bool = True) -> np.ndarray:
    """Decode `src` (path, bytes or file object) to float32 at `sr`.

    Returns shape (n,) when mono, else (channels, n).
    """
    if isinstance(src, (bytes, bytearray)):
        src = io.BytesIO(src)
    try:
        container = av.open(src)
    except Exception as e:  # noqa: BLE001
        raise AudioDecodeError("This file couldn't be read as audio. Try an MP3, WAV or M4A file.") from e
    try:
        streams = [s for s in container.streams if s.type == "audio"]
        if not streams:
            raise AudioDecodeError("This file has no audio track.")
        stream = streams[0]
        layout = "mono" if mono else "stereo"
        resampler = av.AudioResampler(format="fltp", layout=layout, rate=sr)
        chunks = []
        for frame in container.decode(stream):
            for out in resampler.resample(frame):
                chunks.append(out.to_ndarray())
        for out in resampler.resample(None):
            chunks.append(out.to_ndarray())
    except AudioDecodeError:
        raise
    except Exception as e:  # noqa: BLE001
        raise AudioDecodeError(f"Couldn't decode the audio: {e}") from e
    finally:
        container.close()

    if not chunks:
        raise AudioDecodeError("The audio file is empty.")
    data = np.concatenate(chunks, axis=-1).astype(np.float32)
    if mono:
        data = data.reshape(-1)
    return data


def save_voice(y: np.ndarray, dst, sr: int = 48000) -> None:
    """Save a mono recording (48 kHz) as a small Opus file, evened out to a comfortable volume.

    Microphones are recorded without automatic gain, so a raw take can be very quiet.
    """
    frame = sr // 50
    n = len(y) // frame
    if n:
        rms = np.sqrt(np.mean(y[: n * frame].reshape(n, frame) ** 2, axis=1))
        loud = float(np.percentile(rms, 90))
        if loud > 1e-5:
            y = y * min(40.0, 0.13 / loud)
            over = np.abs(y) > 0.7  # soft limit instead of clipping
            y = np.where(over, np.sign(y) * (0.7 + 0.28 * np.tanh((np.abs(y) - 0.7) / 0.28)), y)
    y = np.pad(y, (0, -len(y) % 960))
    pcm = (np.clip(y, -1, 1) * 32767).astype(np.int16)
    with av.open(str(dst), "w", format="ogg") as out:
        stream = out.add_stream("libopus", rate=sr, layout="mono")
        stream.bit_rate = 96000
        for i in range(0, len(pcm), 960):
            f = av.AudioFrame.from_ndarray(pcm[i:i + 960].reshape(1, -1), format="s16", layout="mono")
            f.sample_rate, f.pts = sr, i
            out.mux(stream.encode(f))
        out.mux(stream.encode(None))


def resample(y: np.ndarray, orig_sr: int, sr: int) -> np.ndarray:
    if orig_sr == sr:
        return y
    return librosa.resample(y, orig_sr=orig_sr, target_sr=sr)
