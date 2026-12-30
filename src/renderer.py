"""Renders Animated Shree Hanuman Ji Reels from:
1) Moving video clips (assets/hanuman/*.mp4|webm) with transparent caption/rays overlay, OR
2) Cloudflare AI generated images (optional free tier), OR
3) Bundled/custom artworks (assets/hanuman/*.png|jpg|webp) with Ken Burns + divine rays/embers, OR
4) Built-in sacred Surya Mandala + Golden Gada animated canvas fallback.
"""

from __future__ import annotations

import base64
import subprocess
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

from src.config import HANUMAN_IMAGES_DIR, OUTPUT_DIR, TEMPLATE_PATH, Config
from src.image_generator import generate_cloudflare_scene_images

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov"}


def _list_media(exts: set[str]) -> list[Path]:
    if not HANUMAN_IMAGES_DIR.exists():
        return []
    return sorted(
        p for p in HANUMAN_IMAGES_DIR.iterdir() if p.is_file() and p.suffix.lower() in exts
    )


def _attach_hanuman_images(timeline: dict[str, Any], config: Config) -> dict[str, Any]:
    """Resolves scene artworks (Cloudflare AI first if enabled, then assets/hanuman/ images)."""
    enriched = dict(timeline)
    segments = [dict(s) for s in timeline.get("segments", [])]

    ai_images = generate_cloudflare_scene_images(timeline, config, OUTPUT_DIR)
    local_images = _list_media(IMAGE_EXTENSIONS)

    by_name = {p.name.lower(): p for p in local_images}
    by_stem = {p.stem.lower(): p for p in local_images}

    if ai_images:
        print(f"[render] Using {len(ai_images)} fresh Cloudflare AI Hanuman Ji artwork(s).")
    if local_images:
        print(f"[render] Found {len(local_images)} local Hanuman Ji artwork(s) in assets/hanuman/.")
    if not ai_images and not local_images:
        print(
            "[render] No custom artworks found in assets/hanuman/ — "
            "using built-in animated Surya Mandala + Golden Gada sacred background."
        )

    for idx, seg in enumerate(segments):
        ai_path = ai_images.get(str(seg.get("index", idx)))
        if ai_path and Path(ai_path).exists():
            seg["image_url"] = Path(ai_path).resolve().as_uri()
            continue

        requested = str(seg.get("image", "")).strip().lower()
        chosen: Path | None = None
        if requested and local_images:
            chosen = by_name.get(requested) or by_stem.get(Path(requested).stem)
        if chosen is None and local_images:
            chosen = local_images[idx % len(local_images)]
        seg["image_url"] = chosen.resolve().as_uri() if chosen else ""

    enriched["overlay_mode"] = False
    enriched["segments"] = segments
    return enriched


def _build_looped_base_video(video_clips: list[Path], total_duration: float, config: Config, out_path: Path) -> Path:
    """Scales, crops (9:16), and loops user-supplied Hanuman Ji MP4/WEBM clips seamlessly."""
    clip_list = out_path.parent / "video_clips_concat.txt"
    norm_dir = out_path.parent / "norm_clips"
    norm_dir.mkdir(parents=True, exist_ok=True)

    normalized: list[Path] = []
    for i, clip in enumerate(video_clips):
        norm = norm_dir / f"clip_{i:02d}.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(clip),
                "-an",
                "-vf",
                (
                    f"scale={config.video_width}:{config.video_height}:force_original_aspect_ratio=increase,"
                    f"crop={config.video_width}:{config.video_height},"
                    f"fps={config.video_fps},format=yuv420p"
                ),
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "20",
                str(norm),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        normalized.append(norm)

    # Repeat list enough times to cover duration
    entries = [f"file '{p.as_posix()}'" for p in normalized]
    clip_list.write_text("\n".join(entries) + "\n", encoding="utf-8")

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-stream_loop",
            "-1",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(clip_list),
            "-t",
            f"{total_duration:.3f}",
            "-c:v",
            "copy",
            str(out_path),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    return out_path


def _render_with_video_clips(
    video_clips: list[Path],
    timeline: dict[str, Any],
    audio_path: Path,
    output_mp4: Path,
    config: Config,
) -> Path:
    fps = max(15, min(60, config.video_fps))
    total_duration = float(timeline["total_duration"])
    total_frames = max(1, int(round(total_duration * fps)))
    print(f"[render] Using {len(video_clips)} moving video clip(s) from assets/hanuman/!")

    base_mp4 = output_mp4.parent / "base_loop.mp4"
    _build_looped_base_video(video_clips, total_duration, config, base_mp4)

    ffmpeg_cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(base_mp4),
        "-f",
        "image2pipe",
        "-c:v",
        "png",
        "-r",
        str(fps),
        "-i",
        "-",
        "-i",
        str(audio_path),
        "-filter_complex",
        "[0:v][1:v]overlay=0:0:shortest=1[v]",
        "-map",
        "[v]",
        "-map",
        "2:a",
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

    overlay_timeline = dict(timeline)
    overlay_timeline["overlay_mode"] = True
    overlay_timeline["segments"] = [{**s, "image_url": ""} for s in timeline.get("segments", [])]

    file_url = TEMPLATE_PATH.resolve().as_uri()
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
            page.evaluate("data => window.setTimeline(data)", overlay_timeline)
            page.wait_for_timeout(150)

            cdp = page.context.new_cdp_session(page)
            cdp.send(
                "Emulation.setDefaultBackgroundColorOverride",
                {"color": {"r": 0, "g": 0, "b": 0, "a": 0}},
            )

            for frame_idx in range(total_frames):
                t = frame_idx / fps
                page.evaluate(f"window.renderAt({t:.4f});")
                shot = cdp.send(
                    "Page.captureScreenshot",
                    {"format": "png", "fromSurface": True},
                )
                ffmpeg_proc.stdin.write(base64.b64decode(shot["data"]))

                if (frame_idx + 1) % (fps * 5) == 0 or frame_idx == total_frames - 1:
                    pct = ((frame_idx + 1) / total_frames) * 100
                    print(f"[render] Overlay progress: {frame_idx + 1}/{total_frames} ({pct:.0f}%)")

            browser.close()
    finally:
        if ffmpeg_proc.stdin:
            ffmpeg_proc.stdin.close()

    stderr_output = ffmpeg_proc.stderr.read().decode("utf-8", errors="ignore") if ffmpeg_proc.stderr else ""
    ret = ffmpeg_proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg video-clip composite failed (exit {ret}):\n{stderr_output[-1500:]}")

    size_mb = output_mp4.stat().st_size / (1024 * 1024)
    print(f"[render] Moving-video Reel saved: {output_mp4} ({size_mb:.2f} MB)")
    return output_mp4


def render_reel_video(
    timeline: dict[str, Any],
    audio_path: Path,
    output_mp4: Path,
    config: Config,
) -> Path:
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    video_clips = _list_media(VIDEO_EXTENSIONS)
    if video_clips:
        return _render_with_video_clips(video_clips, timeline, audio_path, output_mp4, config)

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
    enriched_timeline = _attach_hanuman_images(timeline, config)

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
