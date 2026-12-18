from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import textwrap
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from openai import OpenAI
from PIL import Image, ImageDraw, ImageFont

WIDTH = 1080
HEIGHT = 1920
ALLOWED_DURATIONS = {30, 45, 60}
YOUTUBE_SCOPE = "https://www.googleapis.com/auth/youtube.upload"


def require_program(name: str) -> str:
    path = shutil.which(name)
    if path is None:
        raise RuntimeError(f"Required program not found on PATH: {name}")
    return path


def create_script(client: OpenAI, topic: str, duration: int) -> dict:
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": (
                    "Write an original, concise YouTube Short script. Do not invent sources, "
                    "quotes, or precise facts. Return only a JSON object with title (string), "
                    "description (string), and scenes (array of 4 to 8 objects). Each scene "
                    "must have narration (spoken sentence or two) and caption (2 to 8 words). "
                    "Keep the total narration appropriate for the requested runtime at a "
                    "natural speaking pace, with a clear hook and a useful ending."
                ),
            },
            {
                "role": "user",
                "content": f"Topic: {topic}\nTarget runtime: about {duration} seconds.",
            },
        ],
        max_completion_tokens=1400,
    )
    content = response.choices[0].message.content
    if not content:
        raise RuntimeError("OpenAI returned an empty script")
    try:
        script = json.loads(content)
    except json.JSONDecodeError as exc:
        raise RuntimeError("OpenAI returned invalid JSON for the script") from exc

    title = script.get("title")
    description = script.get("description")
    scenes = script.get("scenes")
    if not isinstance(title, str) or not title.strip():
        raise RuntimeError("Generated script is missing a title")
    if not isinstance(description, str):
        raise RuntimeError("Generated script is missing a description")
    if not isinstance(scenes, list) or not 4 <= len(scenes) <= 8:
        raise RuntimeError("Generated script must contain 4 to 8 scenes")

    cleaned_scenes = []
    for scene in scenes:
        if not isinstance(scene, dict):
            raise RuntimeError("Generated scene has an invalid format")
        narration = scene.get("narration")
        caption = scene.get("caption")
        if not isinstance(narration, str) or not narration.strip():
            raise RuntimeError("Generated scene is missing narration")
        if not isinstance(caption, str) or not caption.strip():
            raise RuntimeError("Generated scene is missing a caption")
        cleaned_scenes.append({"narration": narration.strip(), "caption": caption.strip()})

    script["title"] = title.strip()[:100]
    script["description"] = description.strip()
    script["scenes"] = cleaned_scenes
    return script


def create_card(caption: str, index: int, total: int, destination: Path) -> None:
    image = Image.new("RGB", (WIDTH, HEIGHT))
    pixels = image.load()
    start = (17 + index * 23 % 45, 30 + index * 11 % 35, 67 + index * 17 % 55)
    end = (31 + index * 19 % 65, 87 + index * 13 % 55, 119 + index * 7 % 65)
    for y in range(HEIGHT):
        ratio = y / (HEIGHT - 1)
        color = tuple(int(start[c] * (1 - ratio) + end[c] * ratio) for c in range(3))
        ImageDraw.Draw(image).line((0, y, WIDTH, y), fill=color)

    draw = ImageDraw.Draw(image)
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    try:
        font = ImageFont.truetype(font_path, 72)
        small_font = ImageFont.truetype(font_path, 32)
    except OSError:
        font = ImageFont.load_default()
        small_font = ImageFont.load_default()

    draw.rounded_rectangle((72, 90, 1008, 166), radius=28, fill=(255, 255, 255, 35))
    draw.text((108, 108), "QUICK FACTS  •  SHORTS", font=small_font, fill=(225, 235, 250))
    lines = textwrap.wrap(caption, width=20) or [caption]
    line_heights = [draw.textbbox((0, 0), line, font=font)[3] for line in lines]
    total_height = sum(line_heights) + (len(lines) - 1) * 28
    y = (HEIGHT - total_height) // 2
    for line, line_height in zip(lines, line_heights):
        box = draw.textbbox((0, 0), line, font=font)
        x = (WIDTH - (box[2] - box[0])) // 2
        draw.text((x, y), line, font=font, fill="white", stroke_width=2, stroke_fill=(10, 20, 35))
        y += line_height + 28

    progress_width = int(800 * (index + 1) / total)
    draw.rounded_rectangle((140, 1770, 940, 1790), radius=10, fill=(255, 255, 255, 70))
    draw.rounded_rectangle((140, 1770, 140 + progress_width, 1790), radius=10, fill=(255, 205, 87))
    image.save(destination)


def render_video(script: dict, audio_path: Path, output_path: Path, work_dir: Path) -> None:
    ffmpeg = require_program("ffmpeg")
    ffprobe = require_program("ffprobe")
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path)],
        check=True,
        capture_output=True,
        text=True,
    )
    audio_duration = float(result.stdout.strip())
    if audio_duration <= 0:
        raise RuntimeError("Generated narration has no audio duration")

    scenes = script["scenes"]
    weights = [max(1, len(scene["narration"].split())) for scene in scenes]
    total_words = sum(weights)
    concat_path = work_dir / "slides.txt"
    with concat_path.open("w", encoding="utf-8") as concat_file:
        for index, (scene, weight) in enumerate(zip(scenes, weights)):
            card_path = work_dir / f"slide-{index:02}.png"
            create_card(scene["caption"], index, len(scenes), card_path)
            duration = audio_duration * weight / total_words
            concat_file.write(f"file '{card_path.resolve().as_posix()}'\n")
            concat_file.write(f"duration {duration:.4f}\n")
        concat_file.write(f"file '{(work_dir / f'slide-{len(scenes) - 1:02}.png').resolve().as_posix()}'\n")

    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-v",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_path),
            "-i",
            str(audio_path),
            "-vf",
            f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease,pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2,format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-r",
            "30",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            str(output_path),
        ],
        check=True,
    )


def upload_private_video(video_path: Path, script: dict) -> str:
    client_id = os.environ.get("YOUTUBE_CLIENT_ID")
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET")
    refresh_token = os.environ.get("YOUTUBE_REFRESH_TOKEN")
    if not all((client_id, client_secret, refresh_token)):
        raise RuntimeError("Set YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, and YOUTUBE_REFRESH_TOKEN")

    credentials = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=[YOUTUBE_SCOPE],
    )
    credentials.refresh(Request())
    youtube = build("youtube", "v3", credentials=credentials, cache_discovery=False)
    request = youtube.videos().insert(
        part="snippet,status",
        body={
            "snippet": {
                "title": script["title"],
                "description": script["description"],
                "categoryId": "22",
            },
            "status": {"privacyStatus": "private"},
        },
        media_body=MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True),
    )
    response = request.execute()
    video_id = response.get("id")
    if not video_id:
        raise RuntimeError("YouTube upload finished without returning a video ID")
    return f"https://studio.youtube.com/video/{video_id}/edit"


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a narrated vertical Short and optionally upload it privately.")
    parser.add_argument("--topic", required=True, help="Topic for the Short")
    parser.add_argument("--duration", required=True, type=int, choices=sorted(ALLOWED_DURATIONS))
    parser.add_argument("--upload", action="store_true", help="Upload the finished video as private to YouTube")
    args = parser.parse_args()

    topic = args.topic.strip()
    if not topic or len(topic) > 500:
        raise SystemExit("Topic must contain 1 to 500 characters")
    if not os.environ.get("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY")

    client = OpenAI()
    script = create_script(client, topic, args.duration)
    narration = " ".join(scene["narration"] for scene in script["scenes"])
    if len(narration) > 4000:
        raise RuntimeError("Generated narration is too long for one speech request")

    slug = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:48] or "short"
    work_dir = Path("output") / slug
    work_dir.mkdir(parents=True, exist_ok=True)
    audio_path = work_dir / "narration.mp3"
    video_path = work_dir / "short.mp4"
    client.audio.speech.create(
        model="gpt-4o-mini-tts",
        voice="alloy",
        input=narration,
        instructions="Speak clearly and naturally at a lively but understandable pace.",
    ).stream_to_file(str(audio_path))

    (work_dir / "metadata.json").write_text(json.dumps(script, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    render_video(script, audio_path, video_path, work_dir)
    print(f"Video ready: {video_path}")

    if args.upload:
        studio_url = upload_private_video(video_path, script)
        print(f"Uploaded privately for review: {studio_url}")
    else:
        print("Not uploaded. Add --upload to send it to YouTube as a private video.")


if __name__ == "__main__":
    main()
