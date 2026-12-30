"""100% Free public HTTPS video hosting for Instagram Graph API (GitHub Pages or Cloudinary)."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
import time
from datetime import datetime
from pathlib import Path

import requests

from src.config import IST, Config


def _run_git(args: list[str], cwd: Path) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def _wait_for_url(url: str, expected_size: int, timeout_seconds: int = 240) -> None:
    print(f"[upload] Waiting for public URL to go live: {url}")
    deadline = time.time() + timeout_seconds
    attempt = 0
    while time.time() < deadline:
        attempt += 1
        try:
            resp = requests.head(url, timeout=15, allow_redirects=True)
            if resp.status_code == 200:
                content_len = resp.headers.get("Content-Length")
                if not content_len or int(content_len) == expected_size:
                    print(f"[upload] Public URL is live (attempt {attempt}, HTTP 200).")
                    return
                print(
                    f"[upload] URL returned HTTP 200 but size mismatch "
                    f"({content_len} != {expected_size}), retrying..."
                )
            else:
                print(f"[upload] Waiting... HTTP {resp.status_code} (attempt {attempt})")
        except requests.RequestException as exc:
            print(f"[upload] Waiting... {exc} (attempt {attempt})")
        time.sleep(10)

    raise TimeoutError(
        f"GitHub Pages URL did not become ready within {timeout_seconds}s: {url}\n"
        "Check Repo Settings -> Pages -> Source: 'Deploy from a branch' -> Branch: 'gh-pages' (/ root)."
    )


def _upload_to_github_pages(video_path: Path, config: Config) -> str:
    base_url = config.resolved_pages_base_url
    if not base_url:
        raise ValueError(
            "GITHUB_PAGES_BASE_URL (or GITHUB_REPOSITORY) is required for github_pages hosting."
        )

    github_token = os.environ.get("GITHUB_TOKEN", "").strip()
    repo_slug = config.github_repository
    if github_token and repo_slug:
        remote_url = f"https://x-access-token:{github_token}@github.com/{repo_slug}.git"
    else:
        remote_url = _run_git(["remote", "get-url", "origin"], video_path.parent)

    stamp = datetime.now(IST).strftime("%Y%m%d_%H%M%S")
    filename = f"reel_{stamp}.mp4"
    expected_size = video_path.stat().st_size

    with tempfile.TemporaryDirectory(prefix="gh_pages_") as tmp_dir:
        stage_dir = Path(tmp_dir)
        reels_dir = stage_dir / "reels"
        reels_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(video_path, reels_dir / filename)
        (stage_dir / ".nojekyll").write_text("", encoding="utf-8")
        (stage_dir / "index.html").write_text(
            f"""<!doctype html>
<html lang="hi">
<head><meta charset="utf-8"><title>Latest Hindi Reel</title></head>
<body style="background:#0b0714;color:#fff;font-family:sans-serif;text-align:center;padding:40px;">
  <h2>Latest Auto-Generated Hindi Motivational Reel</h2>
  <video src="./reels/{filename}" controls playsinline style="max-height:80vh;border-radius:16px;"></video>
</body>
</html>
""",
            encoding="utf-8",
        )

        # Single-commit orphan branch keeps repo size minimal forever (~1 reel at a time)
        _run_git(["init", "-b", "gh-pages"], stage_dir)
        _run_git(["config", "user.name", "github-actions[bot]"], stage_dir)
        _run_git(
            ["config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"],
            stage_dir,
        )
        _run_git(["add", "."], stage_dir)
        _run_git(["commit", "-m", f"chore(pages): publish {filename}"], stage_dir)
        _run_git(["remote", "add", "origin", remote_url], stage_dir)
        _run_git(["push", "--force", "origin", "gh-pages"], stage_dir)

    public_url = f"{base_url}/reels/{filename}"
    _wait_for_url(public_url, expected_size=expected_size)
    return public_url


def _upload_to_cloudinary(video_path: Path, config: Config) -> str:
    if not config.has_cloudinary_creds:
        raise ValueError(
            "CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET are required."
        )

    timestamp = str(int(time.time()))
    public_id = f"hindi_reels/reel_{datetime.now(IST).strftime('%Y%m%d_%H%M%S')}"
    params_to_sign = f"public_id={public_id}&timestamp={timestamp}{config.cloudinary_api_secret}"
    signature = hashlib.sha1(params_to_sign.encode("utf-8")).hexdigest()

    url = f"https://api.cloudinary.com/v1_1/{config.cloudinary_cloud_name}/video/upload"
    print(f"[upload] Uploading {video_path.name} to Cloudinary...")
    with video_path.open("rb") as f:
        resp = requests.post(
            url,
            data={
                "api_key": config.cloudinary_api_key,
                "timestamp": timestamp,
                "public_id": public_id,
                "signature": signature,
            },
            files={"file": (video_path.name, f, "video/mp4")},
            timeout=120,
        )
    resp.raise_for_status()
    secure_url = resp.json().get("secure_url", "")
    if not secure_url:
        raise RuntimeError(f"Cloudinary response missing secure_url: {resp.text}")
    print(f"[upload] Uploaded to Cloudinary: {secure_url}")
    return secure_url


def upload_video_publicly(video_path: Path, config: Config) -> str:
    if config.host_provider == "cloudinary":
        return _upload_to_cloudinary(video_path, config)
    return _upload_to_github_pages(video_path, config)
