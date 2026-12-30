"""Optional 100% FREE daily Hanuman Ji artwork generation via Cloudflare Workers AI."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

import requests

from src.config import Config

DEFAULT_SCENE_PROMPTS = {
    "hanuman_sunrise_meditation.png": (
        "Respectful 3D animated cinema style vertical portrait of Hindu deity Lord Hanuman "
        "meditating peacefully on a Himalayan peak at golden sunrise, saffron dhoti, rudraksha mala, "
        "golden gada mace beside him, warm divine sunbeams behind his serene face in the upper half, "
        "atmospheric misty lower third, rich painterly lighting, no text, no watermark"
    ),
    "hanuman_cliff_strength.png": (
        "Respectful 3D animated cinema style vertical portrait of Lord Hanuman standing heroically "
        "on a mountain cliff at dawn holding his shining golden gada mace, saffron cape flowing in wind, "
        "warm amber crimson sky halo behind upper half, misty clouds in lower third, no text, no watermark"
    ),
    "hanuman_sanjeevani_flight.png": (
        "Respectful 3D animated cinema style vertical portrait of Lord Hanuman flying majestically across "
        "a starry twilight sky carrying the glowing Sanjeevani mountain in one palm and golden gada in the other, "
        "royal indigo clouds, warm saffron divine aura, darker sky in lower third, no text, no watermark"
    ),
    "hanuman_temple_bhakti.png": (
        "Respectful 3D animated cinema style vertical portrait of Lord Hanuman with hands folded in namaste "
        "inside an ancient stone temple lit by floating warm oil diyas and soft incense smoke, radiant golden "
        "light rays from above, dark warm shadows in lower third, no text, no watermark"
    ),
    "hanuman_ocean_leap.png": (
        "Respectful 3D animated cinema style vertical portrait of Lord Hanuman leaping boldly across a glowing "
        "golden-blue ocean at dawn with flowing saffron cape, radiant sunrise horizon behind upper half, "
        "deep twilight waves in lower third, no text, no watermark"
    ),
    "hanuman_evening_blessing.png": (
        "Respectful 3D animated cinema style vertical portrait of Lord Hanuman seated serenely under a glowing "
        "banyan tree at twilight beneath a crescent moon and starry sky, blessing with raised palm, floating "
        "marigold petals, peaceful dark shadows in lower third, no text, no watermark"
    ),
}


def generate_cloudflare_scene_images(
    timeline: dict[str, Any],
    config: Config,
    output_dir: Path,
) -> dict[str, str]:
    """Generates fresh AI Hanuman Ji images via Cloudflare Workers AI free tier (10k neurons/day).

    Returns a mapping of segment index string -> local file path string.
    Falls back cleanly (empty/partial map) if credentials are unset or API fails.
    """
    if not config.has_cloudflare_creds:
        return {}

    ai_dir = output_dir / "ai_art"
    ai_dir.mkdir(parents=True, exist_ok=True)
    endpoint = (
        f"https://api.cloudflare.com/client/v4/accounts/"
        f"{config.cloudflare_account_id}/ai/run/{config.cloudflare_image_model}"
    )
    headers = {
        "Authorization": f"Bearer {config.cloudflare_api_token}",
        "Content-Type": "application/json",
    }

    generated: dict[str, str] = {}
    cache_by_key: dict[str, str] = {}

    for seg in timeline.get("segments", []):
        key = str(seg.get("image") or f"scene_{seg.get('index', 0)}").strip()
        if key in cache_by_key:
            generated[str(seg["index"])] = cache_by_key[key]
            continue

        prompt = DEFAULT_SCENE_PROMPTS.get(
            key,
            (
                "Respectful 3D animated cinema style vertical portrait of Hindu deity Lord Hanuman "
                "with warm divine golden aura, saffron attire, golden gada mace, glowing sky rays, "
                "no text, no watermark"
            ),
        )
        out_path = ai_dir / f"{Path(key).stem}.png"
        try:
            print(f"[ai-art] Generating via Cloudflare Workers AI: {key}")
            payload = {"prompt": prompt, "num_steps": 6}
            if "stable-diffusion" in config.cloudflare_image_model:
                payload = {
                    "prompt": prompt,
                    "width": 768,
                    "height": 1344,
                    "num_steps": 18,
                }
            resp = requests.post(endpoint, headers=headers, json=payload, timeout=90)
            resp.raise_for_status()

            content_type = resp.headers.get("Content-Type", "").lower()
            if "image/" in content_type:
                img_bytes = resp.content
            else:
                body = resp.json()
                b64 = body.get("result", {}).get("image", "")
                if not b64:
                    raise ValueError(f"Unexpected Cloudflare response: {str(body)[:240]}")
                img_bytes = base64.b64decode(b64)

            if len(img_bytes) < 10_000:
                raise ValueError(f"Generated image unexpectedly small ({len(img_bytes)} bytes).")

            out_path.write_bytes(img_bytes)
            cache_by_key[key] = str(out_path)
            generated[str(seg["index"])] = str(out_path)
            print(f"[ai-art] Saved {out_path.name} ({len(img_bytes) // 1024} KB)")
        except Exception as exc:
            print(f"[ai-art] Cloudflare generation failed for {key} ({exc}); falling back to assets/hanuman/.")

    return generated
