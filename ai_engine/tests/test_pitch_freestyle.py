import numpy as np
import pytest

from audio_io import load_audio
from freestyle import AnalysisError, analyze_freestyle
from music import detect_key, midi_to_name
from pitch import segment_notes, track_pitch
from tests.synth import tone, wav_bytes

C_MAJOR = [60, 62, 64, 65, 67]


def test_notes_detected_within_10_cents():
    y = tone([(m, 0.6) for m in C_MAJOR], gap=0.15)
    tr = track_pitch(y)
    notes = segment_notes(tr.times, tr.midi)
    assert [round(n.midi) for n in notes] == C_MAJOR
    for n, m in zip(notes, C_MAJOR):
        assert abs(n.midi - m) * 100 < 10


def test_low_and_high_voice():
    y = tone([(45, 0.8), (None, 0.2), (81, 0.8)])  # A2 and A5
    tr = track_pitch(y)
    notes = segment_notes(tr.times, tr.midi)
    assert [midi_to_name(n.midi) for n in notes] == ["A2", "A5"]


def test_silence_has_no_notes_and_raises():
    y = np.random.default_rng(1).normal(0, 0.001, 16000 * 3).astype(np.float32)
    tr = track_pitch(y)
    assert segment_notes(tr.times, tr.midi) == []
    with pytest.raises(AnalysisError):
        analyze_freestyle(tr)


def test_decode_wav_bytes():
    y = tone([(69, 1.0)])
    back = load_audio(wav_bytes(y), sr=16000)
    assert abs(len(back) - len(y)) < 400


def test_key_detection():
    melody = [60, 62, 64, 65, 67, 69, 71, 72, 67, 64, 60]
    name, scale, conf = detect_key(np.array(melody, dtype=float))
    assert name in ("C major", "A minor")


def test_in_tune_scores_high():
    seq = [(m, 0.7) for m in C_MAJOR + C_MAJOR[::-1]]
    r = analyze_freestyle(track_pitch(tone(seq, gap=0.1)))
    assert r["scores"]["accuracy"] >= 90
    assert r["range"]["low"] == "C4" and r["range"]["high"] == "G4"
    assert not any("flat" in t["title"].lower() for t in r["tips"])


def test_flat_singer_gets_flat_tip():
    seq = [(m, 0.7) for m in C_MAJOR + C_MAJOR[::-1]]
    r = analyze_freestyle(track_pitch(tone(seq, gap=0.1, cents_off=-30)))
    assert r["scores"]["accuracy"] < 70
    assert r["intonation"]["tendency_cents"] < -20
    assert any("flat" in t["title"].lower() for t in r["tips"])


def test_vibrato_detected():
    seq = [(64, 2.0), (None, 0.2), (67, 2.0), (None, 0.2), (60, 2.0)]
    r = analyze_freestyle(track_pitch(tone(seq, vibrato_hz=5.5, vibrato_cents=40)))
    assert r["vibrato"]["present_pct"] >= 60
    assert 5.0 <= r["vibrato"]["rate_hz"] <= 6.0
    assert r["scores"]["stability"] >= 70  # vibrato is not counted as shakiness


@pytest.mark.parametrize("level", [0.003, 0.02, 0.06])
def test_room_noise_is_not_singing(level):
    from scipy.signal import lfilter
    white = np.random.default_rng(2).normal(0, 1, 16000 * 8)
    fan = lfilter([1], [1, -0.97], white)
    tr = track_pitch((fan / fan.std() * level).astype(np.float32))
    assert tr.voiced_seconds < 0.3


def test_breathy_voice_is_still_heard():
    """A weak tone under a lot of breath has low confidence, but it is singing."""
    y = tone([(m, 0.7) for m in C_MAJOR], gap=0.1, amp=0.12)
    y = y + np.random.default_rng(3).normal(0, 0.02, y.shape).astype(np.float32)
    tr = track_pitch(y)
    assert tr.voiced_seconds > 0.85 * 0.7 * len(C_MAJOR)
