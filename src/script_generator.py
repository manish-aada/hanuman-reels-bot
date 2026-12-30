"""Generates unique Hindi Shree Hanuman Ji devotional-motivational scripts (Gemini Free API + fallback bank)."""

from __future__ import annotations

import json
import random
import re
from datetime import datetime
from typing import Any

import requests

from src.config import IST, Config
from src.fallback_scripts import FALLBACK_SCRIPTS

THEMES = [
    "golden_dawn",
    "cosmic_indigo",
    "ember_sunset",
    "emerald_calm",
    "royal_crimson",
    "midnight_cyan",
]

HANUMAN_IMAGES = [
    "hanuman_sunrise_meditation.png",
    "hanuman_cliff_strength.png",
    "hanuman_sanjeevani_flight.png",
    "hanuman_temple_bhakti.png",
    "hanuman_ocean_leap.png",
    "hanuman_evening_blessing.png",
]

MORNING_THEMES = ["golden_dawn", "ember_sunset", "royal_crimson", "emerald_calm"]
EVENING_THEMES = ["cosmic_indigo", "midnight_cyan", "royal_crimson", "emerald_calm"]


def _extract_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", cleaned)
        if not match:
            raise ValueError("No JSON object found in Gemini response.")
        return json.loads(match.group(0))


def _validate_script(data: dict[str, Any], slot: str) -> dict[str, Any]:
    topic = str(data.get("topic", "")).strip()
    hook = str(data.get("hook", "")).strip()
    caption = str(data.get("caption", "")).strip()
    scenes = data.get("scenes", [])

    if not topic or not hook or not isinstance(scenes, list) or len(scenes) < 3:
        raise ValueError("Generated script missing required fields (topic/hook/scenes).")

    used_imgs: list[str] = []
    clean_scenes = []
    for scene in scenes[:5]:
        text = str(scene.get("text", "")).strip()
        if not text:
            continue
        headline = str(scene.get("headline", "")).strip() or "जय श्री राम"
        highlight = str(scene.get("highlight", "")).strip()
        image = str(scene.get("image", "")).strip()
        if image not in HANUMAN_IMAGES:
            available = [img for img in HANUMAN_IMAGES if img not in used_imgs] or HANUMAN_IMAGES
            image = random.choice(available)
        used_imgs.append(image)
        clean_scenes.append(
            {
                "headline": headline,
                "text": text,
                "highlight": highlight,
                "image": image,
            }
        )

    if len(clean_scenes) < 3:
        raise ValueError("Not enough valid scenes in generated script.")

    theme_pool = MORNING_THEMES if slot == "morning" else EVENING_THEMES
    theme = str(data.get("theme", "")).strip().lower()
    if theme not in THEMES:
        theme = random.choice(theme_pool)

    badge_default = "जय श्री राम • सुबह" if slot == "morning" else "शुभ संध्या • भक्ति"
    badge = str(data.get("badge", badge_default)).strip() or badge_default

    if not caption:
        caption = (
            f"{hook}\n\n"
            f"कमेंट में लिखो: जय श्री राम! 🙏🚩\n"
            f"रोज़ सुबह-शाम हनुमान जी के दर्शन और प्रेरणा के लिए फॉलो करें!\n\n"
            f"#hanumanji #jaishreeram #bajrangbali #sankatmochan #jaihanuman #bhaktireels #hindiquotes #reelsindia"
        )

    return {
        "id": data.get("id", f"ai_{datetime.now(IST).strftime('%Y%m%d_%H%M')}"),
        "slot": slot,
        "topic": topic,
        "theme": theme,
        "badge": badge,
        "hook": hook,
        "scenes": clean_scenes,
        "caption": caption,
        "source": data.get("source", "gemini"),
    }


def _generate_with_gemini(config: Config, used_topics: list[str]) -> dict[str, Any]:
    slot_label_hi = (
        "सुबह की भक्ति और शक्ति (Morning devotion, courage, discipline, fearless start, Jai Shree Ram)"
        if config.slot == "morning"
        else "शाम की शांति और कृपा (Evening bhakti, Sankatmochan peace, faith, patience, gratitude)"
    )
    avoid_list = ", ".join(used_topics[-40:]) if used_topics else "कोई नहीं"
    theme_choices = MORNING_THEMES if config.slot == "morning" else EVENING_THEMES

    prompt = f"""
तुम एक श्रद्धेय, मर्यादित और वायरल हिंदी **श्री हनुमान जी** भक्ति-मोटिवेशनल Instagram Reels स्क्रिप्ट राइटर हो।
इस समय की रील का भाव: {slot_label_hi}

नीचे दिए गए विषयों को दोबारा बिल्कुल मत दोहराना:
[{avoid_list}]

बिल्कुल नया, सम्मानजनक, दिल को छू लेने वाला और प्रेरणादायक आसान हिंदी (Devanagari script) में 25-35 सेकंड का **हनुमान जी** पर आधारित Reel स्क्रिप्ट बनाओ।
भाषा शुद्ध, सरल, आदरपूर्ण और भक्तिमय हिंदी (Devanagari) होनी चाहिए।

सिर्फ और सिर्फ valid JSON लौटाओ (बिना किसी अतिरिक्त टेक्स्ट के):
{{
  "topic": "छोटा विषय नाम (3-7 शब्द)",
  "theme": "{theme_choices[0]} या {theme_choices[1]} या {theme_choices[2]} या {theme_choices[3]}",
  "badge": "2-3 शब्द का लेबल (जैसे जय श्री राम • सुबह / संकटमोचन विचार)",
  "hook": "पहली धमाकेदार भक्तिमय लाइन जो स्क्रॉल रोक दे (9-14 शब्द)",
  "scenes": [
    {{
      "headline": "2-3 शब्द का शीर्षक",
      "text": "एक छोटा प्रभावशाली भक्ति-मोटिवेशनल वाक्य (12-18 शब्द)",
      "highlight": "उस वाक्य का 1-2 सबसे महत्वपूर्ण शब्द",
      "image": "इनमें से सबसे उपयुक्त चित्र चुनें: {', '.join(HANUMAN_IMAGES)}"
    }}
  ],
  "caption": "Instagram कैप्शन हिंदी में (जय श्री राम / CTA सहित) और अंत में 7-8 relevant hashtags (#hanumanji #jaishreeram #bajrangbali आदि)"
}}

नियम:
- `scenes` में ठीक 4 सीन रखो, और जहाँ तक हो सके चारों में अलग-अलग `image` नाम चुनो।
- हर वाक्य बोलने में स्वाभाविक और आदरपूर्ण लगे (Text-to-Speech के लिए)।
- कोई emoji वाक्य `hook` या `scenes.text` में मत डालो। (Emoji केवल `caption` में रख सकते हो।)
""".strip()

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{config.gemini_model}:generateContent"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.92,
            "topP": 0.95,
            "responseMimeType": "application/json",
        },
    }

    resp = requests.post(
        url,
        params={"key": config.gemini_api_key},
        json=payload,
        timeout=45,
    )
    resp.raise_for_status()
    body = resp.json()
    raw_text = (
        body.get("candidates", [{}])[0]
        .get("content", {})
        .get("parts", [{}])[0]
        .get("text", "")
    )
    if not raw_text:
        raise ValueError("Gemini returned empty text.")
    data = _extract_json(raw_text)
    data["source"] = "gemini"
    return _validate_script(data, config.slot)


def _pick_fallback_script(slot: str, used_fallback_ids: list[str]) -> dict[str, Any]:
    slot_matches = [s for s in FALLBACK_SCRIPTS if s["slot"] == slot]
    unused_slot = [s for s in slot_matches if s["id"] not in used_fallback_ids]
    if unused_slot:
        chosen = random.choice(unused_slot)
    else:
        unused_any = [s for s in FALLBACK_SCRIPTS if s["id"] not in used_fallback_ids]
        if unused_any:
            chosen = random.choice(unused_any)
        else:
            chosen = random.choice(slot_matches or FALLBACK_SCRIPTS)
    data = dict(chosen)
    data["source"] = "fallback"
    return _validate_script(data, slot)


def generate_script(config: Config, state: dict[str, Any]) -> dict[str, Any]:
    used_topics = state.get("used_topics", [])
    used_fallback_ids = state.get("used_fallback_ids", [])

    if config.gemini_api_key:
        try:
            script = _generate_with_gemini(config, used_topics)
            print(f"[script] Generated fresh Hanuman Ji script via Gemini: {script['topic']}")
            return script
        except Exception as exc:
            print(f"[script] Gemini API failed ({exc}); using built-in Hanuman Ji script bank.")
    else:
        print("[script] GEMINI_API_KEY not set; using built-in Hanuman Ji script bank.")

    script = _pick_fallback_script(config.slot, used_fallback_ids)
    print(f"[script] Selected built-in Hanuman Ji script [{script['id']}]: {script['topic']}")
    return script
