"""Main orchestrator: Script -> Hindi Voiceover -> Animated Reel -> Free Host -> Instagram Live."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from typing import Any

from src.config import IST, OUTPUT_DIR, STATE_DIR, STATE_FILE, load_config
from src.instagram import publish_reel
from src.renderer import render_reel_video
from src.script_generator import generate_script
from src.tts_generator import build_voice_and_timeline
from src.uploader import upload_video_publicly


def _load_state() -> dict[str, Any]:
    if not STATE_FILE.exists():
        return {"used_topics": [], "used_fallback_ids": [], "history": []}
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        data.setdefault("used_topics", [])
        data.setdefault("used_fallback_ids", [])
        data.setdefault("history", [])
        return data
    except Exception as exc:
        print(f"[state] Failed to parse state file ({exc}); resetting safely.")
        return {"used_topics": [], "used_fallback_ids": [], "history": []}


def _save_state(state: dict[str, Any]) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    config = load_config()
    now_ist = datetime.now(IST)
    print(
        f"=== Hindi Motivational Reels Bot ===\n"
        f"Time (IST): {now_ist.strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"Slot:       {config.slot}\n"
        f"Mode:       {config.publish_mode}\n"
        f"Voice:      {config.tts_voice}\n"
        f"Host:       {config.host_provider}\n"
        f"===================================="
    )

    state = _load_state()
    script = generate_script(config, state)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    audio_path, timeline = build_voice_and_timeline(script, config, OUTPUT_DIR)

    reel_mp4 = OUTPUT_DIR / "reel.mp4"
    render_reel_video(timeline, audio_path, reel_mp4, config)

    metadata: dict[str, Any] = {
        "created_at_ist": now_ist.isoformat(),
        "slot": config.slot,
        "publish_mode": config.publish_mode,
        "topic": script["topic"],
        "source": script.get("source", "unknown"),
        "theme": script["theme"],
        "duration_seconds": timeline["total_duration"],
        "caption": script["caption"],
        "public_url": None,
        "instagram_media_id": None,
    }

    if config.publish_mode == "live":
        if not config.has_instagram_creds:
            print(
                "[warn] PUBLISH_MODE=live hai par IG_USER_ID / IG_ACCESS_TOKEN missing hain.\n"
                "       Video ban kar output/reel.mp4 mein save ho gaya hai. Secrets add karke dubara chalao."
            )
            metadata["publish_mode"] = "dry_run_missing_creds"
        else:
            public_url = upload_video_publicly(reel_mp4, config)
            metadata["public_url"] = public_url
            media_id = publish_reel(public_url, script["caption"], config)
            metadata["instagram_media_id"] = media_id
    else:
        print("[mode] dry_run active — video generated safely without posting to Instagram.")

    # Save run metadata for GitHub Actions Artifact inspection
    (OUTPUT_DIR / "reel_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # Persist topic so it never repeats in future runs
    if script["topic"] not in state["used_topics"]:
        state["used_topics"].append(script["topic"])
        state["used_topics"] = state["used_topics"][-200:]

    if script.get("source") == "fallback":
        fid = script.get("id")
        if fid and fid not in state["used_fallback_ids"]:
            state["used_fallback_ids"].append(fid)

    state["history"].append(
        {
            "timestamp_ist": now_ist.strftime("%Y-%m-%d %H:%M"),
            "slot": config.slot,
            "topic": script["topic"],
            "source": script.get("source", "unknown"),
            "mode": metadata["publish_mode"],
            "instagram_media_id": metadata["instagram_media_id"],
        }
    )
    state["history"] = state["history"][-100:]
    _save_state(state)

    print("[done] Pipeline finished successfully!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
