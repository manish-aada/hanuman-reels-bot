"""Official Meta Instagram Graph API Reels publisher."""

from __future__ import annotations

import time
from typing import Any

import requests

from src.config import Config


def _graph_url(config: Config, path: str) -> str:
    return f"https://graph.facebook.com/{config.ig_api_version}/{path.lstrip('/')}"


def _check_error(resp: requests.Response, step: str) -> dict[str, Any]:
    try:
        data = resp.json()
    except ValueError:
        resp.raise_for_status()
        raise RuntimeError(f"Unexpected non-JSON response during {step}: {resp.text}")

    if resp.status_code >= 400 or "error" in data:
        err = data.get("error", data)
        raise RuntimeError(f"Instagram API error during {step}: {err}")
    return data


def publish_reel(video_url: str, caption: str, config: Config) -> str:
    if not config.has_instagram_creds:
        raise ValueError("IG_USER_ID and IG_ACCESS_TOKEN are required for live publishing.")

    # Step 1: Create Reels media container
    print("[ig] Step 1/3: Creating Reels container...")
    create_resp = requests.post(
        _graph_url(config, f"{config.ig_user_id}/media"),
        data={
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption,
            "share_to_feed": "true" if config.share_to_feed else "false",
            "access_token": config.ig_access_token,
        },
        timeout=60,
    )
    creation_data = _check_error(create_resp, "create_container")
    creation_id = creation_data.get("id")
    if not creation_id:
        raise RuntimeError(f"Container ID missing from response: {creation_data}")
    print(f"[ig] Container created: {creation_id}")

    # Step 2: Poll processing status until FINISHED
    print("[ig] Step 2/3: Waiting for Instagram to process video...")
    deadline = time.time() + 300
    status_code = ""
    while time.time() < deadline:
        status_resp = requests.get(
            _graph_url(config, creation_id),
            params={
                "fields": "status_code,status",
                "access_token": config.ig_access_token,
            },
            timeout=30,
        )
        status_data = _check_error(status_resp, "check_status")
        status_code = str(status_data.get("status_code", "")).upper()
        print(f"[ig] Container status: {status_code or 'UNKNOWN'}")

        if status_code == "FINISHED":
            break
        if status_code in {"ERROR", "EXPIRED"}:
            raise RuntimeError(f"Instagram rejected/failed video processing: {status_data}")
        time.sleep(8)
    else:
        raise TimeoutError(f"Instagram processing timed out (last status: {status_code}).")

    # Step 3: Publish Reels container
    print("[ig] Step 3/3: Publishing Reel live...")
    publish_resp = requests.post(
        _graph_url(config, f"{config.ig_user_id}/media_publish"),
        data={
            "creation_id": creation_id,
            "access_token": config.ig_access_token,
        },
        timeout=60,
    )
    publish_data = _check_error(publish_resp, "media_publish")
    media_id = str(publish_data.get("id", ""))
    if not media_id:
        raise RuntimeError(f"Published media ID missing from response: {publish_data}")
    print(f"[ig] SUCCESS! Reel is LIVE on Instagram! Media ID: {media_id}")
    return media_id
