"""Renders the HTML5/Canvas Hindi motivational Reel deterministically via Playwright + FFmpeg."""

from __future__ import annotations

import base64
import subprocess
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

from src.config import HANUMAN_IMAGES_DIR, TEMPLATE_PATH, Config

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


def _attach_hanuman_images(timeline: dict[str, Any]) -> dict[str, Any]:
    """Resolves scene images from assets/hanuman/ into file:// URLs (with graceful fallback)."""
    enriched = dict(timeline)
    segments = [dict(s) for s in timeline.get("segments", [])]

    available: list[Path] = []
    if HANUMAN_IMAGES_DIR.exists():
        available = sorted(
            p for p in HANUMAN_IMAGES_DIR.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
        )

    if not available:
        print(
            "[render] No custom artworks found in assets/hanuman/ yet — "
            "using built-in animated Surya Mandala + Golden Gada sacred background."
        )
        for seg in segments:
            seg["image_url"] = ""
        enriched["segments"] = segments
        return enriched

    by_name = {p.name.lower(): p for p in available}
    by_stem = {p.stem.lower(): p for p in available}
    print(f"[render] Found {len(available)} Hanuman Ji artwork(s) in assets/hanuman/.")

    for idx, seg in enumerate(segments):
        requested = str(seg.get("image", "")).strip().lower()
        chosen: Path | None = None
        if requested:
            chosen = by_name.get(requested) or by_stem.get(Path(requested).stem)
        if chosen is None:
            chosen = available[idx % len(available)]
        seg["image_url"] = chosen.resolve().as_uri()

    enriched["segments"] = segments
    return enriched


def render_reel_video(
    timeline: dict[str, Any],
    audio_path: Path,
    output_mp4: Path,
    config: Config,
) -> Path:
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    fps = max(15, min(60, config.video_fps))
    total_duration = float(timeline["total_duration"])
    total_frames = max(1, int(round(total_duration * fps)))

    print(
        f"[render] Rendering {config.video_width}x{config.video_height} @ {fps}fps "
        f"({total_frames} frames, {total_duration:.2f}s)..."
    )

    ffmpeg_cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "image2pipe",
        "-c:v",
        "mjpeg",
        "-r",
        str(fps),
        "-i",
        "-",
        "-i",
        str(audio_path),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        str(config.video_crf),
        "-pix_fmt",
        "yuv420p",
        "-profile:v",
        "high",
        "-level",
        "4.1",
        "-movflags",
        "+faststart",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-shortest",
        str(output_mp4),
    ]

    ffmpeg_proc = subprocess.Popen(
        ffmpeg_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    assert ffmpeg_proc.stdin is not None

    file_url = TEMPLATE_PATH.resolve().as_uri()
    enriched_timeline = _attach_hanuman_images(timeline)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu-sandbox",
                ]
            )
            page = browser.new_page(
                viewport={"width": config.video_width, "height": config.video_height},
                device_scale_factor=1,
            )
            page.goto(file_url, wait_until="load")
            page.evaluate("data => window.setTimeline(data)", enriched_timeline)
            # Preload all scene artworks so crossfade frames never flicker
            image_urls = sorted({s["image_url"] for s in enriched_timeline["segments"] if s.get("image_url")})
            if image_urls:
                page.evaluate(
                    """async (urls) => {
                        await Promise.all(urls.map(u => new Promise((res) => {
                            const img = new Image();
                            img.onload = res;
                            img.onerror = res;
                            img.src = u;
                        })));
                    }""",
                    image_urls,
                )
            page.wait_for_timeout(200)

            cdp = page.context.new_cdp_session(page)

            for frame_idx in range(total_frames):
                t = frame_idx / fps
                page.evaluate(f"window.renderAt({t:.4f});")
                shot = cdp.send(
                    "Page.captureScreenshot",
                    {
                        "format": "jpeg",
                        "quality": 90,
                        "fromSurface": True,
                    },
                )
                ffmpeg_proc.stdin.write(base64.b64decode(shot["data"]))

                if (frame_idx + 1) % (fps * 5) == 0 or frame_idx == total_frames - 1:
                    pct = ((frame_idx + 1) / total_frames) * 100
                    print(f"[render] Progress: {frame_idx + 1}/{total_frames} frames ({pct:.0f}%)")

            browser.close()
    finally:
        if ffmpeg_proc.stdin:
            ffmpeg_proc.stdin.close()

    stderr_output = ffmpeg_proc.stderr.read().decode("utf-8", errors="ignore") if ffmpeg_proc.stderr else ""
    ret = ffmpeg_proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg encoding failed (exit {ret}):\n{stderr_output[-1500:]}")

    size_mb = output_mp4.stat().st_size / (1024 * 1024)
    print(f"[render] Reel saved: {output_mp4} ({size_mb:.2f} MB)")
    return output_mp4
