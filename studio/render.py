"""Dựng MP4 minh họa bằng thẻ cảnh, KHÔNG sinh cảnh video bằng AI."""
from __future__ import annotations

from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import textwrap
from PIL import Image, ImageDraw, ImageFont
from .contracts import export_filename


def _font():
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]
    for location in candidates:
        if Path(location).is_file():
            return ImageFont.truetype(location, 37)
    return ImageFont.load_default()


def _still(scene: dict, path: Path):
    image = Image.new("RGB", (1280, 720), (19, 31, 52))
    draw = ImageDraw.Draw(image)
    draw.text((82, 90), scene.get("title", "Cảnh phim"), fill=(255, 199, 108), font=_font())
    text = scene.get("description", "")
    rows = textwrap.wrap(text, width=48)[:8]
    for idx, row in enumerate(rows):
        draw.text((82, 190 + 52 * idx), row, fill="white", font=_font())
    image.save(path)


def render(project: dict) -> Path:
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("Máy chưa có FFmpeg trong PATH")
    scenes = project.get("scenes", [])
    if not scenes:
        raise ValueError("Chưa có phân cảnh")
    out_dir = Path(os.getenv("STUDIO_HOME", "./data")).resolve() / "renders"
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / export_filename(project, "preview")
    with tempfile.TemporaryDirectory(dir=out_dir) as tmp:
        folder = Path(tmp)
        clips = []
        for i, scene in enumerate(scenes):
            seconds = max(1.0, min(float(scene.get("duration", 5)), 30.0))
            still = folder / f"scene_{i:04}.png"
            clip = folder / f"clip_{i:04}.mp4"
            _still(scene, still)
            args = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-loop", "1", "-framerate", "24", "-i", str(still),
                    "-t", str(seconds), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-vf", "scale=1280:720", str(clip)]
            subprocess.run(args, check=True, timeout=180)
            clips.append(clip)
        concat = folder / "concat.txt"
        concat.write_text("".join(f"file '{clip.name}'\n" for clip in clips), encoding="ascii")
        staged = folder / "preview.mp4"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
                        "-f", "concat", "-safe", "1", "-i", str(concat),
                        "-c", "copy", "-movflags", "+faststart", str(staged)], check=True, timeout=600)
        if not staged.is_file() or not staged.stat().st_size:
            raise RuntimeError("Không có dữ liệu MP4 sau khi xuất")
        os.replace(staged, target)
    return target


def srt_for_scenes(scenes: list[dict]) -> str:
    """Keep silent scenes in the timeline and round cumulative times to milliseconds."""
    from decimal import Decimal

    def stamp(seconds):
        ms = round(seconds * 1000)
        hours, ms = divmod(ms, 3600000)
        minutes, ms = divmod(ms, 60000)
        seconds, ms = divmod(ms, 1000)
        return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"

    start = Decimal(0)
    cues = []
    for scene in scenes:
        end = start + Decimal(str(scene.get("duration", 5)))
        text = "\n".join(line.strip() for line in scene.get("dialogue", "").splitlines() if line.strip())
        if text:
            cues.append(f"{len(cues)+1}\n{stamp(start)} --> {stamp(end)}\n{text}\n\n")
        start = end
    return "".join(cues)
