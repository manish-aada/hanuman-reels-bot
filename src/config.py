from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
STATE_DIR = ROOT_DIR / "state"
STATE_FILE = STATE_DIR / "used_topics.json"
ASSETS_DIR = ROOT_DIR / "assets"
HANUMAN_IMAGES_DIR = ASSETS_DIR / "hanuman"
OUTPUT_DIR = ROOT_DIR / "output"
TEMPLATE_PATH = ROOT_DIR / "src" / "template.html"

IST = timezone(timedelta(hours=5, minutes=30))


def _load_dotenv(env_path: Path) -> None:
    """Minimal .env loader (no extra dependency needed)."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


_load_dotenv(ROOT_DIR / ".env")


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _env_bool(name: str, default: bool = False) -> bool:
    raw = _env(name, str(default)).lower()
    return raw in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = _env(name, str(default))
    try:
        return int(raw)
    except ValueError:
        return default


def resolve_slot(configured: str) -> str:
    val = configured.lower().strip()
    if val in {"morning", "evening"}:
        return val
    hour_ist = datetime.now(IST).hour
    return "morning" if hour_ist < 14 else "evening"


@dataclass(frozen=True)
class Config:
    publish_mode: str
    slot: str
    brand_handle: str
    brand_tagline: str
    tts_voice: str
    tts_rate: str
    tts_pitch: str
    video_width: int
    video_height: int
    video_fps: int
    video_crf: int
    gemini_api_key: str
    gemini_model: str
    host_provider: str
    github_pages_base_url: str
    github_repository: str
    cloudinary_cloud_name: str
    cloudinary_api_key: str
    cloudinary_api_secret: str
    cloudflare_account_id: str
    cloudflare_api_token: str
    cloudflare_image_model: str
    ig_api_version: str
    ig_user_id: str
    ig_access_token: str
    share_to_feed: bool

    @property
    def has_instagram_creds(self) -> bool:
        return bool(self.ig_user_id and self.ig_access_token)

    @property
    def has_cloudflare_creds(self) -> bool:
        return bool(self.cloudflare_account_id and self.cloudflare_api_token)

    @property
    def has_cloudinary_creds(self) -> bool:
        return bool(
            self.cloudinary_cloud_name
            and self.cloudinary_api_key
            and self.cloudinary_api_secret
        )

    @property
    def resolved_pages_base_url(self) -> str:
        if self.github_pages_base_url:
            return self.github_pages_base_url.rstrip("/")
        if "/" in self.github_repository:
            owner, repo = self.github_repository.split("/", 1)
            if repo.lower() == f"{owner.lower()}.github.io":
                return f"https://{owner}.github.io"
            return f"https://{owner}.github.io/{repo}"
        return ""


def load_config() -> Config:
    slot = resolve_slot(_env("REEL_SLOT", "auto"))
    publish_mode = _env("PUBLISH_MODE", "dry_run").lower()
    if publish_mode not in {"dry_run", "live"}:
        publish_mode = "dry_run"

    host_provider = _env("HOST_PROVIDER", "github_pages").lower()
    cloudinary_cloud = _env("CLOUDINARY_CLOUD_NAME")
    cloudinary_key = _env("CLOUDINARY_API_KEY")
    cloudinary_secret = _env("CLOUDINARY_API_SECRET")
    if host_provider == "auto":
        host_provider = (
            "cloudinary"
            if (cloudinary_cloud and cloudinary_key and cloudinary_secret)
            else "github_pages"
        )

    return Config(
        publish_mode=publish_mode,
        slot=slot,
        brand_handle=_env("BRAND_HANDLE", "@jai_hanuman_reels"),
        brand_tagline=_env("BRAND_TAGLINE", "जय श्री राम • संकटमोचन कृपा"),
        tts_voice=_env("TTS_VOICE", "hi-IN-MadhurNeural"),
        tts_rate=_env("TTS_RATE", "-6%"),
        tts_pitch=_env("TTS_PITCH", "-4Hz"),
        video_width=_env_int("VIDEO_WIDTH", 1080),
        video_height=_env_int("VIDEO_HEIGHT", 1920),
        video_fps=_env_int("VIDEO_FPS", 24),
        video_crf=_env_int("VIDEO_CRF", 23),
        gemini_api_key=_env("GEMINI_API_KEY"),
        gemini_model=_env("GEMINI_MODEL", "gemini-2.5-flash"),
        host_provider=host_provider,
        github_pages_base_url=_env("GITHUB_PAGES_BASE_URL"),
        github_repository=_env("GITHUB_REPOSITORY"),
        cloudinary_cloud_name=cloudinary_cloud,
        cloudinary_api_key=cloudinary_key,
        cloudinary_api_secret=cloudinary_secret,
        cloudflare_account_id=_env("CLOUDFLARE_ACCOUNT_ID"),
        cloudflare_api_token=_env("CLOUDFLARE_API_TOKEN"),
        cloudflare_image_model=_env("CLOUDFLARE_IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell"),
        ig_api_version=_env("IG_API_VERSION", "v26.0"),
        ig_user_id=_env("IG_USER_ID"),
        ig_access_token=_env("IG_ACCESS_TOKEN"),
        share_to_feed=_env_bool("SHARE_TO_FEED", True),
    )
