import csv
import json
import os
from pathlib import Path
from datetime import datetime, timedelta


def _validate_output_path(path: str) -> bool:
    if not path:
        return False
    try:
        real_path = os.path.realpath(path)
        return True
    except (OSError, ValueError):
        return False


def _format_srt_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    td = timedelta(seconds=seconds)
    total_seconds = int(td.total_seconds())
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    secs = total_seconds % 60
    millis = int((seconds - int(seconds)) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def export_srt(timeline: list, script_text: str, output_path: str) -> str:
    if not _validate_output_path(output_path):
        raise ValueError(f"Invalid output path: {output_path}")
    lines = script_text.split("\n")
    lines = [l.strip() for l in lines if l.strip()]

    segments = []
    for seg in timeline:
        start = seg.get("start_sec", 0)
        end = seg.get("end_sec", 0)
        text = seg.get("segment", "")
        if text:
            segments.append((start, end, text))

    if not segments and lines:
        total_chars = sum(len(l) for l in lines)
        if total_chars == 0:
            total_chars = 1
        cumul = 0.0
        for line in lines:
            char_ratio = len(line) / total_chars
            dur = max(1.0, char_ratio * 60)
            segments.append((cumul, cumul + dur, line))
            cumul += dur

    srt_lines = []
    for i, (start, end, text) in enumerate(segments, 1):
        srt_lines.append(str(i))
        srt_lines.append(f"{_format_srt_time(start)} --> {_format_srt_time(end)}")
        srt_lines.append(text)
        srt_lines.append("")

    content = "\n".join(srt_lines)
    Path(output_path).write_text(content, encoding="utf-8")
    return content


def export_text_report(topic: dict, script: str, seo: dict, timeline: list, output_path: str) -> str:
    if not _validate_output_path(output_path):
        raise ValueError(f"Invalid output path: {output_path}")
    lines = []
    lines.append("=" * 60)
    lines.append("CONTENTFORGE - CONTENT PRODUCTION REPORT")
    lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append("=" * 60)

    lines.append("\n--- TOPIC ---")
    lines.append(f"Title: {topic.get('title', '-')}")
    lines.append(f"Summary: {topic.get('summary', '-')}")
    lines.append(f"Reason: {topic.get('reason', '-')}")
    lines.append(f"Viral Score: {topic.get('viral_score', '-')}")
    lines.append(f"Category: {topic.get('category', '-')}")
    lines.append(f"Emotion: {topic.get('emotion_trigger', '-')}")
    lines.append(f"Angle: {topic.get('angle', '-')}")

    lines.append("\n--- SCRIPT ---")
    lines.append(script if script else "(no script)")
    lines.append(f"\nCharacter count: {len(script)}")
    lines.append(f"Estimated duration: {len(script) // 150} min {len(script) % 150 // 3} sec")

    if seo:
        lines.append("\n--- SEO ---")
        lines.append("Titles:")
        for t in seo.get("titles", []):
            lines.append(f"  - {t}")
        lines.append(f"Description: {seo.get('description', '-')}")
        lines.append(f"Keywords: {', '.join(seo.get('keywords', []))}")
        lines.append(f"Hashtags: {' '.join('#' + h for h in seo.get('hashtags', []))}")

    if timeline:
        lines.append("\n--- TIMELINE ---")
        for seg in timeline:
            kw = ", ".join(seg.get("keywords_en", []))
            lines.append(f"[{seg.get('start_sec', 0)}s - {seg.get('end_sec', 0)}s] {seg.get('footage_description', '')}")
            lines.append(f"  Keywords: {kw}")

    lines.append("\n" + "=" * 60)

    content = "\n".join(lines)
    Path(output_path).write_text(content, encoding="utf-8")
    return content


def export_csv_timeline(timeline: list, output_path: str) -> str:
    if not _validate_output_path(output_path):
        raise ValueError(f"Invalid output path: {output_path}")
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Start (s)", "End (s)", "Duration (s)", "Type", "Description", "Keywords (EN)", "Keywords (ID)"])
        for seg in timeline:
            writer.writerow([
                seg.get("start_sec", 0),
                seg.get("end_sec", 0),
                seg.get("duration_sec", 0),
                seg.get("footage_type", ""),
                seg.get("footage_description", ""),
                ", ".join(seg.get("keywords_en", [])),
                ", ".join(seg.get("keywords_id", [])),
            ])
    return output_path


def export_edl(timeline: list, output_path: str) -> str:
    if not _validate_output_path(output_path):
        raise ValueError(f"Invalid output path: {output_path}")
    lines = []
    lines.append("TITLE: ContentForge Timeline")
    lines.append("FCM: NON-DROP FRAME")
    lines.append("")

    fps = 30
    for i, seg in enumerate(timeline):
        start_sec = seg.get("start_sec", 0)
        end_sec = seg.get("end_sec", 0)
        duration_sec = seg.get("duration_sec", 0)
        description = seg.get("footage_description", "")
        footage_type = seg.get("footage_type", "stock footage")

        start_tc = _sec_to_edl_tc(start_sec, fps)
        end_tc = _sec_to_edl_tc(end_sec, fps)

        src_in = _sec_to_edl_tc(0, fps)
        src_out = _sec_to_edl_tc(duration_sec, fps)

        record_event = "V" if footage_type in ("stock footage", "b-roll", "real footage") else "C"

        lines.append(f"{i + 1:03d}  001  V  C        {start_tc} {end_tc} {src_in} {src_out}")
        lines.append(f"* FROM CLIP NAME: {description[:60] if description else f'Segment {i+1}'}")
        lines.append(f"* KEYWORDS: {', '.join(seg.get('keywords_en', []))}")
        lines.append("")

    content = "\n".join(lines)
    Path(output_path).write_text(content, encoding="utf-8")
    return content


def _sec_to_edl_tc(seconds: float, fps: int = 30) -> str:
    total_frames = int(seconds * fps)
    frames = total_frames % fps
    total_seconds = total_frames // fps
    secs = total_seconds % 60
    minutes = (total_seconds // 60) % 60
    hours = total_seconds // 3600
    return f"{hours:02d}:{minutes:02d}:{secs:02d}:{frames:02d}"


def export_seo_for_paste(seo: dict) -> dict:
    if not seo:
        return {"titles": "", "description": "", "keywords": "", "hashtags": ""}

    titles_text = "\n".join(seo.get("titles", []))
    desc_text = seo.get("description", "")
    kw_text = ", ".join(seo.get("keywords", []))
    ht_text = " ".join("#" + h for h in seo.get("hashtags", []))

    return {
        "titles": titles_text,
        "description": desc_text,
        "keywords": kw_text,
        "hashtags": ht_text,
    }


def export_all_json(topic: dict, script: str, seo: dict, timeline: list, keywords: dict, output_path: str) -> str:
    if not _validate_output_path(output_path):
        raise ValueError(f"Invalid output path: {output_path}")
    data = {
        "exported_at": datetime.now().isoformat(),
        "topic": topic,
        "script": script,
        "seo": seo,
        "timeline": timeline,
        "keywords": keywords,
    }
    Path(output_path).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return output_path


def export_chapter_markers(timeline: list, output_path: str) -> str:
    """Export YouTube chapter markers in timestamp format for video description."""
    if not _validate_output_path(output_path):
        raise ValueError(f"Invalid output path: {output_path}")
    chapters = []
    seen_chapters = set()

    for seg in timeline:
        chapter_name = seg.get("chapter", "")
        if chapter_name and chapter_name not in seen_chapters:
            start_sec = seg.get("start_sec", 0)
            timestamp = _format_youtube_timestamp(start_sec)
            chapters.append((timestamp, chapter_name))
            seen_chapters.add(chapter_name)

    if not chapters:
        cumul = 0
        for i, seg in enumerate(timeline):
            chapter_name = seg.get("chapter", f"Segment {i+1}")
            if chapter_name not in seen_chapters:
                timestamp = _format_youtube_timestamp(cumul)
                chapters.append((timestamp, chapter_name))
                seen_chapters.add(chapter_name)
            cumul += seg.get("duration_sec", 10)

    lines = ["=== YouTube Chapter Markers ===", ""]
    lines.append("Copy timestamps below into your YouTube video description:")
    lines.append("")
    for timestamp, name in chapters:
        lines.append(f"{timestamp} {name}")
    lines.append("")
    lines.append("=== Raw Timestamps (for description) ===")
    lines.append("")
    for timestamp, name in chapters:
        lines.append(f"{timestamp} {name}")

    content = "\n".join(lines)
    Path(output_path).write_text(content, encoding="utf-8")
    return content


def _format_youtube_timestamp(seconds: float) -> str:
    """Format seconds to YouTube timestamp (H:MM:SS or MM:SS)."""
    total_seconds = int(seconds)
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    secs = total_seconds % 60
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def export_srt_long(timeline: list, script_text: str, output_path: str) -> str:
    """Export SRT for long-form video with proportional timing."""
    if not _validate_output_path(output_path):
        raise ValueError(f"Invalid output path: {output_path}")
    import re

    chapter_pattern = re.compile(r"\[(?:HOOK|INTRO|CHAPTER \d+:.*?|OUTRO.*?|CTA)\]", re.IGNORECASE)
    parts = chapter_pattern.split(script_text)
    parts = [p.strip() for p in parts if p.strip()]

    if not parts:
        lines = [l.strip() for l in script_text.split("\n") if l.strip()]
        parts = lines

    total_chars = sum(len(p) for p in parts)
    if total_chars == 0:
        total_chars = 1

    total_duration = sum(seg.get("duration_sec", 10) for seg in timeline) if timeline else max(60, len(script_text) // 10)

    srt_lines = []
    cumul = 0.0
    for i, part in enumerate(parts, 1):
        char_ratio = len(part) / total_chars
        dur = max(2.0, char_ratio * total_duration)
        start = cumul
        end = cumul + dur

        srt_lines.append(str(i))
        srt_lines.append(f"{_format_srt_time(start)} --> {_format_srt_time(end)}")
        srt_lines.append(part)
        srt_lines.append("")

        cumul = end

    content = "\n".join(srt_lines)
    Path(output_path).write_text(content, encoding="utf-8")
    return content
