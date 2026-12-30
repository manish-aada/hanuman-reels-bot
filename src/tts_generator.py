"""Free Hindi TTS voiceover (edge-tts) + exact scene/word timing + copyright-free ambient music."""

from __future__ import annotations

import asyncio
import json
import subprocess
import time
from pathlib import Path
from typing import Any

import edge_tts
from gtts import gTTS

from src.config import ASSETS_DIR, Config


def _probe_duration(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(result.stdout.strip())


def _create_communicate(text: str, voice: str, rate: str, pitch: str) -> edge_tts.Communicate:
    """Supports both edge-tts v7+ (boundary arg) and older versions."""
    try:
        return edge_tts.Communicate(
            text=text,
            voice=voice,
            rate=rate,
            pitch=pitch,
            boundary="WordBoundary",
        )
    except TypeError:
        return edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)


async def _synthesize_segment(
    text: str,
    out_mp3: Path,
    voice: str,
    rate: str,
    pitch: str,
) -> list[dict[str, Any]]:
    words: list[dict[str, Any]] = []
    communicate = _create_communicate(text, voice, rate, pitch)

    with out_mp3.open("wb") as audio_file:
        async for chunk in communicate.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                audio_file.write(chunk["data"])
            elif ctype == "WordBoundary":
                offset_s = float(chunk.get("offset", 0)) / 10_000_000.0
                dur_s = float(chunk.get("duration", 0)) / 10_000_000.0
                word_text = str(chunk.get("text", "")).strip()
                if word_text:
                    words.append(
                        {
                            "text": word_text,
                            "start": round(offset_s, 3),
                            "end": round(offset_s + max(dur_s, 0.08), 3),
                        }
                    )

    return words


def _fallback_words(text: str, duration: float) -> list[dict[str, Any]]:
    tokens = [t for t in text.replace("—", " ").split() if t.strip()]
    if not tokens:
        return []
    total_chars = sum(max(len(t), 1) for t in tokens)
    cursor = 0.05
    usable = max(duration - 0.15, 0.3)
    out = []
    for token in tokens:
        share = usable * (max(len(token), 1) / total_chars)
        out.append(
            {
                "text": token,
                "start": round(cursor, 3),
                "end": round(cursor + share, 3),
            }
        )
        cursor += share
    return out


def _generate_silence(out_wav: Path, duration: float) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=mono",
            "-t",
            f"{duration:.3f}",
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _convert_to_wav(in_mp3: Path, out_wav: Path) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(in_mp3),
            "-ar",
            "44100",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _generate_ambient_music(out_wav: Path, total_duration: float, slot: str) -> None:
    """Synthesizes a warm, copyright-free ambient motivational pad using FFmpeg."""
    custom_music = ASSETS_DIR / "bg_music.mp3"
    if custom_music.exists():
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-stream_loop",
                "-1",
                "-i",
                str(custom_music),
                "-t",
                f"{total_duration:.3f}",
                "-af",
                f"volume=0.14,afade=t=in:st=0:d=1.2,afade=t=out:st={max(total_duration - 2.0, 0.5):.3f}:d=2.0",
                "-ar",
                "44100",
                "-ac",
                "2",
                str(out_wav),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return

    # Gentle sacred Tanpura-style Sa-Pa harmonic drone (100% copyright-free)
    if slot == "morning":
        expr = (
            "0.26*sin(2*PI*130.81*t)"
            "+0.20*sin(2*PI*196.00*t)"
            "+0.12*sin(2*PI*261.63*t)"
            "+0.08*sin(2*PI*392.00*t)*(0.55+0.45*sin(2*PI*0.18*t))"
            "+0.06*sin(2*PI*329.63*t)*(0.5+0.5*sin(2*PI*0.09*t))"
        )
    else:
        expr = (
            "0.28*sin(2*PI*110.00*t)"
            "+0.20*sin(2*PI*164.81*t)"
            "+0.12*sin(2*PI*220.00*t)"
            "+0.07*sin(2*PI*329.63*t)*(0.55+0.45*sin(2*PI*0.14*t))"
            "+0.05*sin(2*PI*277.18*t)*(0.5+0.5*sin(2*PI*0.08*t))"
        )

    fade_out_start = max(total_duration - 2.4, 0.5)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"aevalsrc={expr}:s=44100:d={total_duration:.3f}",
            "-af",
            (
                "lowpass=f=680,"
                "aecho=0.8:0.88:60|120:0.25|0.15,"
                "volume=0.22,"
                f"afade=t=in:st=0:d=1.6,"
                f"afade=t=out:st={fade_out_start:.3f}:d=2.4"
            ),
            "-ac",
            "2",
            str(out_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _synthesize_with_retries(
    text: str,
    out_mp3: Path,
    voice: str,
    rate: str,
    pitch: str,
) -> list[dict[str, Any]]:
    """Retries edge-tts with backoff, alternates Hindi neural voice, and falls back to free gTTS."""
    alt_voice = "hi-IN-SwaraNeural" if "Madhur" in voice else "hi-IN-MadhurNeural"
    attempts = [
        (voice, rate, pitch, 2.0),
        (voice, rate, pitch, 4.0),
        (voice, "+0%", "+0Hz", 6.0),
        (alt_voice, "+0%", "+0Hz", 8.0),
    ]

    last_err: Exception | None = None
    for idx, (try_voice, try_rate, try_pitch, wait_s) in enumerate(attempts, start=1):
        try:
            words = asyncio.run(
                _synthesize_segment(
                    text=text,
                    out_mp3=out_mp3,
                    voice=try_voice,
                    rate=try_rate,
                    pitch=try_pitch,
                )
            )
            if out_mp3.exists() and out_mp3.stat().st_size > 1000:
                if idx > 1:
                    print(f"[tts] edge-tts succeeded on retry {idx} ({try_voice}).")
                return words
            raise RuntimeError("edge-tts produced empty/tiny audio file.")
        except Exception as exc:
            last_err = exc
            print(f"[tts] edge-tts attempt {idx}/{len(attempts)} ({try_voice}) failed: {exc}")
            if out_mp3.exists():
                out_mp3.unlink(missing_ok=True)
            time.sleep(wait_s)

    # Ultimate 100% free fallback: Google Translate Hindi TTS (never breaks workflow!)
    print(f"[tts] Falling back to gTTS (hi) after edge-tts failures ({last_err})...")
    tts = gTTS(text=text, lang="hi", slow=False)
    tts.save(str(out_mp3))
    if not out_mp3.exists() or out_mp3.stat().st_size < 1000:
        raise RuntimeError(f"Both edge-tts and gTTS failed for segment: {text[:40]}")
    return []


def build_voice_and_timeline(
    script: dict[str, Any],
    config: Config,
    work_dir: Path,
) -> tuple[Path, dict[str, Any]]:
    """Generates Hindi voiceover, mixes subtle ambient pad, and returns (audio_path, timeline)."""
    work_dir.mkdir(parents=True, exist_ok=True)
    audio_tmp = work_dir / "audio_parts"
    audio_tmp.mkdir(parents=True, exist_ok=True)

    segments_spec: list[dict[str, Any]] = [
        {
            "kind": "hook",
            "index": 0,
            "headline": script["badge"],
            "text": script["hook"],
            "highlight": "",
            "image": script["scenes"][0].get("image", "hanuman_sunrise_meditation.png") if script["scenes"] else "",
            "lead_in": 0.45,
            "tail_pause": 0.50,
        }
    ]
    for idx, scene in enumerate(script["scenes"], start=1):
        segments_spec.append(
            {
                "kind": "scene",
                "index": idx,
                "headline": scene["headline"],
                "text": scene["text"],
                "highlight": scene.get("highlight", ""),
                "image": scene.get("image", ""),
                "lead_in": 0.0,
                "tail_pause": 0.48 if idx < len(script["scenes"]) else 0.95,
            }
        )

    concat_list_path = audio_tmp / "concat.txt"
    concat_entries: list[str] = []
    timeline_segments: list[dict[str, Any]] = []
    cursor = 0.0

    for i, seg in enumerate(segments_spec):
        if seg["lead_in"] > 0:
            lead_wav = audio_tmp / f"lead_{i:02d}.wav"
            _generate_silence(lead_wav, seg["lead_in"])
            concat_entries.append(f"file '{lead_wav.as_posix()}'")
            cursor += seg["lead_in"]

        mp3_path = audio_tmp / f"seg_{i:02d}.mp3"
        wav_path = audio_tmp / f"seg_{i:02d}.wav"
        print(f"[tts] Synthesizing segment {i + 1}/{len(segments_spec)} ({config.tts_voice})...")
        if i > 0:
            # Small polite pause reduces edge-tts rate-limiting on shared CI runners
            time.sleep(1.2)
        raw_words = _synthesize_with_retries(
            text=seg["text"],
            out_mp3=mp3_path,
            voice=config.tts_voice,
            rate=config.tts_rate,
            pitch=config.tts_pitch,
        )
        _convert_to_wav(mp3_path, wav_path)
        speech_dur = _probe_duration(wav_path)

        if not raw_words:
            raw_words = _fallback_words(seg["text"], speech_dur)

        shifted_words = [
            {
                "text": w["text"],
                "start": round(cursor + w["start"], 3),
                "end": round(cursor + min(w["end"], speech_dur), 3),
            }
            for w in raw_words
        ]

        seg_start = cursor
        cursor += speech_dur
        seg_end = cursor

        concat_entries.append(f"file '{wav_path.as_posix()}'")

        if seg["tail_pause"] > 0:
            pause_wav = audio_tmp / f"pause_{i:02d}.wav"
            _generate_silence(pause_wav, seg["tail_pause"])
            concat_entries.append(f"file '{pause_wav.as_posix()}'")
            cursor += seg["tail_pause"]

        timeline_segments.append(
            {
                "kind": seg["kind"],
                "index": seg["index"],
                "headline": seg["headline"],
                "text": seg["text"],
                "highlight": seg["highlight"],
                "image": seg.get("image", ""),
                "start": round(seg_start, 3),
                "speech_end": round(seg_end, 3),
                "end": round(cursor, 3),
                "words": shifted_words,
            }
        )

    concat_list_path.write_text("\n".join(concat_entries) + "\n", encoding="utf-8")
    voice_wav = audio_tmp / "voice_full.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list_path),
            "-c",
            "copy",
            str(voice_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    total_duration = round(_probe_duration(voice_wav), 3)
    bg_wav = audio_tmp / "ambient_bg.wav"
    _generate_ambient_music(bg_wav, total_duration, config.slot)

    final_audio = work_dir / "final_audio.m4a"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(voice_wav),
            "-i",
            str(bg_wav),
            "-filter_complex",
            (
                "[0:a]pan=stereo|c0=c0|c1=c0,highpass=f=80,acompressor=threshold=-18dB:ratio=3:attack=10:release=120,volume=1.18[v];"
                "[1:a]volume=0.85[bg];"
                "[v][bg]amix=inputs=2:duration=first:dropout_transition=2,alimiter=limit=0.95[out]"
            ),
            "-map",
            "[out]",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-ar",
            "44100",
            str(final_audio),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    timeline = {
        "topic": script["topic"],
        "theme": script["theme"],
        "badge": script["badge"],
        "slot": config.slot,
        "brand_handle": config.brand_handle,
        "brand_tagline": config.brand_tagline,
        "total_duration": total_duration,
        "total_scenes": len(script["scenes"]),
        "segments": timeline_segments,
    }
    timeline_path = work_dir / "timeline.json"
    timeline_path.write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[tts] Audio ready: {final_audio.name} ({total_duration:.2f}s)")
    return final_audio, timeline
