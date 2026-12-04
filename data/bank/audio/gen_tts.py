import asyncio
import json
import os
import re
import tempfile
from pathlib import Path
import edge_tts

# Thử import pydub để tạo khoảng nghỉ tự nhiên giữa các lượt nói
try:
    from pydub import AudioSegment
    HAS_PYDUB = True
except ImportError:
    HAS_PYDUB = False

# Cấu hình đường dẫn
INPUT_JSON = "../listening.json"
OUTPUT_DIR = Path("output_audio")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Danh sách giọng đọc chia theo giới tính (Anh-Mỹ, Anh-Anh, Anh-Úc)
FEMALE_VOICES = [
    "en-GB-SoniaNeural",     # Nữ Anh
    "en-US-AriaNeural",      # Nữ Mỹ
    "en-AU-NatashaNeural",   # Nữ Úc
    "en-US-JennyNeural",     # Nữ Mỹ 2
]

MALE_VOICES = [
    "en-GB-RyanNeural",      # Nam Anh
    "en-US-GuyNeural",       # Nam Mỹ
    "en-AU-WilliamNeural",   # Nam Úc
    "en-US-ChristopherNeural", # Nam Mỹ 2
]

# Gợi ý giới tính theo tên/vai trò thường gặp trong transcript
FEMALE_HINTS = {"EMMA", "HOA", "MAI", "LINH", "RECEPTIONIST", "LIBRARIAN"}
MALE_HINTS = {"DANIEL", "JAKE", "BEN", "KHOA", "GUIDE", "DR NGUYEN", "LECTURER"}

SPEECH_RATE = "+0%"
PAUSE_MS = 450  # Khoảng nghỉ giữa 2 lượt nói (mili-giây, chỉ áp dụng khi có pydub)

# Regex nhận diện nhãn nhân vật ở đầu đoạn, ví dụ: "DR NGUYEN: ...", "DANIEL: ..."
SPEAKER_PATTERN = re.compile(r"^([A-Z][A-Z0-9\s\.\-]{1,25}):\s*(.+)$", re.DOTALL)


def parse_transcript(transcript: str) -> list[tuple[str | None, str]]:
    """
    Tách transcript thành danh sách các cặp (speaker, text).
    Nếu không có nhãn nhân vật, speaker sẽ là None.
    """
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", transcript.strip()) if p.strip()]
    segments: list[tuple[str | None, str]] = []

    for p in paragraphs:
        match = SPEAKER_PATTERN.match(p)
        if match:
            speaker = match.group(1).strip().upper()
            text = match.group(2).strip()
            segments.append((speaker, text))
        else:
            # Nếu đoạn không có nhãn nhưng đoạn trước có, gộp hoặc giữ nguyên speaker None
            segments.append((None, p))

    return segments


def assign_voices(speakers: list[str], item_idx: int) -> dict[str, str]:
    """
    Gán giọng đọc riêng biệt cho từng nhân vật trong bài, ưu tiên đúng giới tính
    và đảm bảo các nhân vật trong cùng một bài không bị trùng giọng.
    """
    voice_map: dict[str, str] = {}
    used_voices: set[str] = set()

    f_idx = item_idx % len(FEMALE_VOICES)
    m_idx = item_idx % len(MALE_VOICES)

    def pick_voice(pool: list[str], start_idx: int) -> tuple[str, int]:
        for offset in range(len(pool)):
            v = pool[(start_idx + offset) % len(pool)]
            if v not in used_voices:
                used_voices.add(v)
                return v, (start_idx + offset + 1) % len(pool)
        # Nếu hết giọng chưa dùng thì xoay vòng
        v = pool[start_idx % len(pool)]
        return v, (start_idx + 1) % len(pool)

    for i, spk in enumerate(speakers):
        if spk in FEMALE_HINTS:
            voice, f_idx = pick_voice(FEMALE_VOICES, f_idx)
        elif spk in MALE_HINTS:
            voice, m_idx = pick_voice(MALE_VOICES, m_idx)
        else:
            # Không rõ giới tính -> xen kẽ Nữ / Nam
            if i % 2 == 0:
                voice, f_idx = pick_voice(FEMALE_VOICES, f_idx)
            else:
                voice, m_idx = pick_voice(MALE_VOICES, m_idx)
        voice_map[spk] = voice

    return voice_map


async def generate_single_audio(text: str, output_path: Path, voice: str):
    communicate = edge_tts.Communicate(text, voice, rate=SPEECH_RATE)
    await communicate.save(str(output_path))


async def generate_dialogue_audio(
    segments: list[tuple[str | None, str]],
    voice_map: dict[str, str],
    default_voice: str,
    output_path: Path,
):
    """Sinh từng lượt nói rồi ghép lại thành 1 file MP3 hoàn chỉnh."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_files: list[Path] = []

        for seg_idx, (speaker, text) in enumerate(segments):
            voice = voice_map.get(speaker, default_voice) if speaker else default_voice
            part_path = Path(tmp_dir) / f"part_{seg_idx:03d}.mp3"
            await generate_single_audio(text, part_path, voice)
            tmp_files.append(part_path)

        # Ghép file
        if HAS_PYDUB:
            try:
                combined = AudioSegment.empty()
                pause = AudioSegment.silent(duration=PAUSE_MS)
                for i, part in enumerate(tmp_files):
                    combined += AudioSegment.from_mp3(part)
                    if i < len(tmp_files) - 1:
                        combined += pause
                combined.export(output_path, format="mp3", bitrate="48k")
                return
            except Exception as e:
                print(f"  [Cảnh báo] Lỗi pydub/ffmpeg ({e}), chuyển sang ghép nối trực tiếp...")

        # Fallback: ghép byte MP3 trực tiếp (Edge TTS xuất cùng chuẩn 24kHz mono nên ghép ổn)
        with open(output_path, "wb") as out_f:
            for part in tmp_files:
                out_f.write(part.read_bytes())


async def main():
    with open(INPUT_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)

    items = data if isinstance(data, list) else data.get("items", data.get("data", []))

    for idx, item in enumerate(items):
        transcript = item.get("transcript", "").strip()
        raw_path = item.get("audio_file") or item.get("audio_url") or f"audio_{idx}.mp3"
        filename = os.path.basename(raw_path)
        output_path = OUTPUT_DIR / filename

        if not transcript:
            print(f"[Bỏ qua] Không có transcript cho {filename}")
            continue

        if output_path.exists():
            print(f"[Đã tồn tại] {filename}")
            continue

        segments = parse_transcript(transcript)
        # Lấy danh sách các nhân vật duy nhất theo thứ tự xuất hiện
        unique_speakers = list(dict.fromkeys(spk for spk, _ in segments if spk is not None))
        all_voices = FEMALE_VOICES + MALE_VOICES
        default_voice = all_voices[idx % len(all_voices)]

        try:
            if len(unique_speakers) >= 2:
                voice_map = assign_voices(unique_speakers, idx)
                print(f"[Đang tạo hội thoại] {filename} | Giọng: {voice_map}")
                await generate_dialogue_audio(segments, voice_map, default_voice, output_path)
            else:
                # Độc thoại (1 nhân vật hoặc không có nhãn) -> gộp lại thành 1 đoạn sạch nhãn
                clean_text = "\n\n".join(text for _, text in segments)
                voice = assign_voices(unique_speakers, idx)[unique_speakers[0]] if unique_speakers else default_voice
                print(f"[Đang tạo độc thoại] {filename} | Giọng: {voice}")
                await generate_single_audio(clean_text, output_path, voice)
        except Exception as e:
            print(f"[Lỗi] {filename}: {e}")

    print("Hoàn tất sinh toàn bộ audio!")


if __name__ == "__main__":
    asyncio.run(main())