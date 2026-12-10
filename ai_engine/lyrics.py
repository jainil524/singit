"""Lyrics: fetch timed lyrics from LRCLIB (free, no key), parse LRC, and line them up with the song's vocals."""
import json
import re
import urllib.parse
import urllib.request

import numpy as np

LRCLIB = "https://lrclib.net/api"
USER_AGENT = "Singit/1.0 (personal singing practice app)"

_TS = re.compile(r"\[(\d+):(\d+(?:[.:]\d+)?)\]")
_NOISE = re.compile(
    r"\((?:[^)]*?(?:official|video|audio|lyric|lyrics|visualizer|remaster|hd|4k|live|mv|music)[^)]*)\)"
    r"|\[(?:[^\]]*?(?:official|video|audio|lyric|lyrics|visualizer|remaster|hd|4k|live|mv|music)[^\]]*)\]",
    re.IGNORECASE,
)


class LyricsError(Exception):
    pass


# ---------- parsing ----------

def parse_lrc(text: str) -> list[dict]:
    """'[mm:ss.xx] words' lines -> [{"start": seconds, "text": str}] sorted. Lines may carry several stamps."""
    out = []
    for raw in (text or "").splitlines():
        stamps = list(_TS.finditer(raw))
        if not stamps:
            continue
        words = _TS.sub("", raw).strip()
        for m in stamps:
            sec = float(m.group(2).replace(":", "."))
            out.append({"start": int(m.group(1)) * 60 + sec, "text": words})
    out.sort(key=lambda x: x["start"])
    return out


def is_lrc(text: str) -> bool:
    return len(_TS.findall(text or "")) >= 3


_BARE_NOISE = re.compile(
    r"\b(?:official\s+)?(?:lyrical|lyric|lyrics)(?:\s+(?:video|song))?\b"
    r"|\b(?:official\s+(?:music\s+)?|music\s+)video\b"
    r"|\b(?:full\s+)?(?:video|audio)\s+songs?\b|\bfull\s+songs?\b"
    r"|\bfull\s+(?:video|audio)\b"
    r"|\b(?:with\s+lyrics|official|remastered|remaster|hd|4k)\b",
    re.IGNORECASE,
)


def _clean(part: str) -> str:
    part = _NOISE.sub("", part)
    part = re.sub(r"\s*(?:ft\.?|feat\.?)\s.*$", "", part, flags=re.IGNORECASE)
    part = _BARE_NOISE.sub("", part)
    part = re.sub(r"[\(\)\[\]]", " ", part)
    return re.sub(r"\s+", " ", part).strip(" -|:,")


def quoted_name(title: str) -> str:
    """Many labels put the song in quotes: '"Tum Hi Ho" Aashiqui 2 Full Video | ...' -> 'Tum Hi Ho'"""
    m = re.match(r'\s*["\u201c]([^"\u201d]{2,60})["\u201d]', title or "")
    return _clean(m.group(1)) if m else ""


def singer_colon_song(text: str) -> tuple[str, str] | None:
    """'Guru Randhawa: Lahore' -> ('Guru Randhawa', 'Lahore')"""
    parts = [p.strip() for p in (text or "").split(":")]
    if len(parts) == 2 and all(parts) and len(parts[0].split()) <= 4 and not parts[0].isdigit():
        return _clean(parts[0]), _clean(parts[1])
    return None


def candidate_queries(meta: dict) -> list[tuple[str, str]]:
    """Possible (artist, track) pairs for a song, most likely first. artist may be ''."""
    out: list[tuple[str, str]] = []

    def add(artist, track):
        pair = ((artist or "").strip(), (track or "").strip())
        if pair[1] and pair not in out:
            out.append(pair)

    if meta.get("track"):
        add(meta.get("artist_name") or "", meta["track"])
    title = meta.get("title") or ""
    uploader = re.sub(r"\s*(?:-\s*Topic|VEVO|Official)$", "", meta.get("artist") or "", flags=re.IGNORECASE).strip()

    if quoted_name(title):
        add("", quoted_name(title))
    if singer_colon_song(title.split("|")[0]):
        add(*singer_colon_song(title.split("|")[0]))
    if "|" in title:  # common for Indian music channels: "Song | Movie | Singers | Actors"
        parts = [_clean(p) for p in title.split("|")]
        parts = [p for p in parts if p]
        if parts:
            singers = next((p for p in parts[1:] if "," in p or "&" in p), "")
            first_singer = re.split(r"[,&]", singers)[0].strip() if singers else ""
            add(first_singer, parts[0])
            add("", parts[0])
    for sep in (" - ", " – ", " — "):
        if sep in title:
            a, t = title.split(sep, 1)
            add(_clean(a), _clean(t))
            add(_clean(t), _clean(a))  # some channels put the song first
            break
    cleaned = _clean(title.split("|")[0])
    add(uploader if uploader and "series" not in uploader.lower() else "", cleaned)
    add("", cleaned)
    return out


def guess_query(meta: dict) -> tuple[str, str]:
    """Most likely (artist, track), e.g. 'Rick Astley - Never Gonna Give You Up (Official Video)'."""
    c = candidate_queries(meta)
    return c[0] if c else ("", meta.get("title") or "")


# ---------- LRCLIB ----------

def _get(path: str, params: dict):
    url = f"{LRCLIB}/{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:  # noqa: BLE001
        raise LyricsError("Couldn't reach the lyrics service (lrclib.net). Check your internet connection.") from e


def search(query: str = "", artist: str = "", track: str = "") -> list[dict]:
    params = {"q": query} if query else {"track_name": track, **({"artist_name": artist} if artist else {})}
    results = _get("search", params) or []
    out = []
    for r in results[:20]:
        if r.get("instrumental"):
            continue
        out.append({
            "id": r["id"], "artist": r.get("artistName"), "track": r.get("trackName"), "album": r.get("albumName"),
            "duration": r.get("duration"), "synced": bool(r.get("syncedLyrics")),
            "preview": ((r.get("plainLyrics") or "").strip().splitlines() or [""])[0][:80],
        })
    return out


def get_by_id(lrclib_id: int) -> dict:
    r = _get(f"get/{int(lrclib_id)}", {})
    if not r or not (r.get("syncedLyrics") or r.get("plainLyrics")):
        raise LyricsError("Those lyrics are empty. Pick another result.")
    return r


def best_match(meta_or_artist, track: str | None = None, duration: float = 0.0) -> dict | None:
    """Best LRCLIB record: prefer synced lyrics with a duration close to the song's.

    Accepts a song meta dict (tries several guessed queries) or (artist, track, duration).
    """
    if isinstance(meta_or_artist, dict):
        queries = candidate_queries(meta_or_artist)
        duration = meta_or_artist.get("duration") or 0.0
    else:
        queries = [(meta_or_artist or "", track or "")]
    for artist, trk in queries[:4]:
        found = _get("search", {"track_name": trk, **({"artist_name": artist} if artist else {})}) or []
        if not found:
            found = _get("search", {"q": f"{artist} {trk}".strip()}) or []
        rec = _pick(found, artist, trk, duration)
        if rec:
            return rec
    return None


def _pick(found: list, artist: str, track: str, duration: float) -> dict | None:
    best, best_score = None, -1e9
    for r in found:
        if r.get("instrumental") or not (r.get("syncedLyrics") or r.get("plainLyrics")):
            continue
        if duration and r.get("duration") and abs(r["duration"] - duration) > 45:
            continue  # very different length: probably a different song or version
        score = 50.0 if r.get("syncedLyrics") else 0.0
        if r.get("duration") and duration:
            score -= abs(r["duration"] - duration)
        if artist and artist.lower() in (r.get("artistName") or "").lower():
            score += 10
        if track.lower() == (r.get("trackName") or "").lower():
            score += 10
        if score > best_score:
            best, best_score = r, score
    return best


# ---------- timing ----------

def _voiced(melody: dict) -> np.ndarray:
    return np.array([v is not None for v in melody["curve"]], dtype=bool)


def align_offset(lines: list[dict], melody: dict, max_shift: float = 20.0) -> float:
    """Shift (seconds, added to every line) that best lines the lyrics up with the singing.

    Different uploads of a song start at different times, so the stamps can be off by several seconds.
    A good shift has singing right after each line starts and little just before it, lines that begin
    where phrases begin, and above all a first line that does. Small shifts win when in doubt.
    """
    lines = [ln for ln in lines if ln.get("text")]
    if len(lines) < 3:
        return 0.0
    fps = melody["fps"]
    v = _voiced(melody).astype(float)
    n = len(v)
    cs = np.concatenate([[0.0], np.cumsum(v)])
    starts = np.array([ln["start"] for ln in lines])
    notes = melody["notes"]
    phrases = np.array([nt["start"] for i, nt in enumerate(notes) if i == 0 or nt["start"] - notes[i - 1]["end"] > 0.35])
    after, before = int(1.2 * fps), int(0.4 * fps)

    def score(shift):
        a = np.clip(((starts + shift) * fps).astype(int), 0, n)
        sung_after = np.mean(cs[np.clip(a + after, 0, n)] - cs[a]) / after
        sung_before = np.mean(cs[a] - cs[np.clip(a - before, 0, n)]) / before
        total = sung_after - 0.3 * sung_before - 0.02 * abs(shift)
        if len(phrases):
            gap = np.min(np.abs((starts + shift)[:, None] - phrases[None, :]), axis=1)
            total += 0.5 * np.mean(np.exp(-(gap / 0.3) ** 2)) + 0.2 * np.exp(-(gap[0] / 0.6) ** 2)
        return float(total)

    shifts = np.arange(-max_shift, max_shift + 1e-9, 0.05)
    return round(float(shifts[int(np.argmax([score(x) for x in shifts]))]), 2)


def finish_lines(lines: list[dict], song_duration: float) -> list[dict]:
    """Add an end time to each line (next line's start, capped at 8 s) and drop empty lines."""
    out = []
    for i, ln in enumerate(lines):
        nxt = lines[i + 1]["start"] if i + 1 < len(lines) else song_duration
        end = min(nxt, ln["start"] + 8.0)
        if ln["text"]:
            out.append({"start": round(ln["start"], 2), "end": round(max(end, ln["start"] + 0.5), 2), "text": ln["text"]})
    return out


def spread_plain(text: str, melody: dict) -> list[dict]:
    """Untimed lyrics: give each line the start of a sung phrase, in order (approximate)."""
    words = [ln.strip() for ln in (text or "").splitlines() if ln.strip() and not ln.strip().startswith("[")]
    if not words:
        raise LyricsError("No lyrics text found.")
    notes = melody["notes"]
    phrases = []
    for i, nt in enumerate(notes):
        if i == 0 or nt["start"] - notes[i - 1]["end"] > 0.6:
            phrases.append(nt["start"])
    if not phrases:
        raise LyricsError("Couldn't find sung phrases to place the lyrics on.")
    out = []
    for i, w in enumerate(words):
        k = min(len(phrases) - 1, int(round(i * len(phrases) / len(words))))
        out.append({"start": phrases[k], "text": w})
    # keep strictly increasing
    for i in range(1, len(out)):
        if out[i]["start"] <= out[i - 1]["start"]:
            out[i]["start"] = out[i - 1]["start"] + 1.5
    return out


def build(record_text: str, synced: bool, melody: dict, duration: float, source: dict) -> dict:
    """Turn LRC (synced) or plain text into the stored lyrics document."""
    if synced:
        raw = parse_lrc(record_text)
        if len(raw) < 3:
            raise LyricsError("Those timed lyrics look empty or broken.")
        offset = align_offset(raw, melody)
    else:
        raw = spread_plain(record_text, melody)
        offset = 0.0
    return {
        "synced": synced, "auto_offset": offset, "offset": offset, "source": source,
        "lines": finish_lines(raw, duration),
    }
