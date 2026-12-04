"""Regenerate draft Listening audio from data/bank/listening.json with offline Windows TTS.

Run from repository root on Windows:
    uv run --with lameenc python scripts/generate_listening_audio.py [item_id ...]

Each script that has an `audio_file` and a voice entry in VOICES is rendered from its
`transcript` ("SPEAKER: text" turns separated by blank lines) with Windows SAPI 5 voices
(scripts/render_listening_tts.ps1), then encoded to 40 kbps mono MP3 at `audio_file`.
Nothing is sent over the network. The output is draft TTS for trial runs, not a human recording.
"""

import json
import re
import subprocess
import sys
import tempfile
import unicodedata
import wave
from pathlib import Path

import lameenc

ROOT = Path(__file__).resolve().parents[1]
BANK = ROOT / "data" / "bank" / "listening.json"
RENDERER = ROOT / "scripts" / "render_listening_tts.ps1"
ZIRA, DAVID = "Microsoft Zira Desktop", "Microsoft David Desktop"
VOICES = {
    "ls-cooking-class": {"RECEPTIONIST": ZIRA, "DANIEL": DAVID},
    "ls-river-volunteers": {"LINH": ZIRA},
    "ls-metro-project": {"JAKE": DAVID, "HOA": ZIRA},
    "ls-urban-heat": {"LECTURER": DAVID},
    "ls-campus-bikes": {"NINA": ZIRA, "OWEN": DAVID},
    "ls-language-course": {"ADVISER": ZIRA, "TOM": DAVID},
    "ls-library-reopening": {"LIBRARIAN": DAVID},
    "ls-lotus-biomimicry": {"LECTURER": ZIRA},
    "ls-sports-centre": {"RECEPTIONIST": DAVID, "SOPHIE": ZIRA},
    "ls-farm-stay": {"HOST": ZIRA},
    "ls-canteen-waste": {"THAO": ZIRA, "LUCAS": DAVID},
    "ls-bamboo-building": {"LECTURER": DAVID},
}
SPELLED = re.compile(r"\b[A-Z](?:, [A-Z]){2,}\b")  # "T, R, A, N" is read letter by letter
TURN_PAUSE_MS = 700


def fold(text):
    """English voices cannot read Vietnamese diacritics; 'Hội An' is spoken as 'Hoi An'."""
    text = text.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def segments(item_id, transcript):
    voices, out = VOICES[item_id], []
    for turn in transcript.split("\n\n"):
        label, text = turn.split(": ", 1)
        if label not in voices:
            raise ValueError(f"{item_id}: no voice for speaker {label!r}")
        voice, text, pos = voices[label], fold(text), 0
        for match in SPELLED.finditer(text):
            if text[pos:match.start()].strip():
                out.append({"voice": voice, "text": text[pos:match.start()], "spell": False})
            out.append({"voice": voice, "text": match.group().replace(", ", ""), "spell": True})
            pos = match.end()
        if text[pos:].strip():
            out.append({"voice": voice, "text": text[pos:], "spell": False})
        out.append({"pause_ms": TURN_PAUSE_MS})
    return out


def encode(wav_path, mp3_path):
    with wave.open(str(wav_path), "rb") as source:
        rate, frames = source.getframerate(), source.readframes(source.getnframes())
        seconds = source.getnframes() / rate
    encoder = lameenc.Encoder()
    encoder.set_bit_rate(40)
    encoder.set_in_sample_rate(rate)
    encoder.set_channels(1)
    encoder.set_quality(2)
    mp3_path.write_bytes(encoder.encode(frames) + encoder.flush())
    return seconds


def main(selected):
    scripts = [s for s in json.loads(BANK.read_text(encoding="utf-8"))
               if s.get("audio_file") and s["item_id"] in VOICES]
    if selected:
        unknown = set(selected) - {s["item_id"] for s in scripts}
        if unknown:
            sys.exit(f"No renderable script for: {', '.join(sorted(unknown))}")
        scripts = [s for s in scripts if s["item_id"] in selected]
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for script in scripts:
            data = json.dumps(segments(script["item_id"], script["transcript"]))
            (work / f"{script['item_id']}.json").write_text(data, encoding="utf-8")
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                        "-File", str(RENDERER), "-Dir", str(work)], check=True)
        for script in scripts:
            target = ROOT / script["audio_file"]
            target.parent.mkdir(parents=True, exist_ok=True)
            seconds = encode(work / f"{script['item_id']}.wav", target)
            print(f"{target.relative_to(ROOT)}: {seconds:.0f}s, {target.stat().st_size / 1024:.0f} KiB")


if __name__ == "__main__":
    main(sys.argv[1:])
