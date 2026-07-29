import csv
import json
from pathlib import Path
from datetime import datetime


def export_text_report(topic: dict, script: str, seo: dict, timeline: list, output_path: str) -> str:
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
