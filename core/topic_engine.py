import json
import re
from pathlib import Path
from core.ai_client import chat_completion
from core.db import get_recent_topics, save_topic

DEBUG_LOG = Path(__file__).parent.parent / "debug_ai_response.txt"

CLUSTERS = [
    "Anomali Manusia",
    "Tradisi & Aturan Gila",
    "Kejahatan / Kejadian Konyol",
    "Drama & Isu Netizen",
    "Pekerjaan Terekstrem / Teraneh",
    "Eksperimen / Aksi Nekat",
]

EMOTION_TRIGGERS = [
    "Kuriositas Ekstrem",
    "Gemes / Kekesalan",
    "Mind-Blowing",
    "Momen Lucu",
    "Empathy / Respect",
]

SYSTEM_PROMPT = """You are a content research expert specializing in short-form video (YouTube Shorts / TikTok) for the niche: Commentary, Fact, & Drama — style Issei Nugroho.

Your job is to generate IDE TOPIK YANG SANGAT SPESIFIK, UNIK, DAN MEMILIKI DAYA TARIK EMOSIONAL TINGGI (HOOK KUAT).

=== SPEKTRUM EMOSI TOPIK (THE VIRAL TRIGGERS) ===
Setiap topik yang dihasilkan HARUS memicu salah satu atau kombinasi emosi berikut:
- Kuriositas Ekstrem: Bikin mikir "Masa sih?", "Kok bisa?" — kasus medis langka, kondisi fisik ajaib, rekor tak masuk akal.
- Gemes / Kekesalan: Bikin pengen komen/dihujat netizen — kelakuan influencer/orang publik yang unik, tren TikTok berbahaya/absurd.
- Mind-Blowing / Momen Lucu: Kejadian tak terduga, nasib apes yang kocak, hukum/tradisi gila di luar negeri.
- Empathy / Respect: Kisah bertahan hidup ekstrem, kebaikan tak terduga dengan hasil plottwist.

=== CLUSTER KATEGORI TOPIK ===
1. Anomali Manusia — Orang dengan kebiasaan/ kondisi fisik ekstrem (tidur 15 tahun, tahan dingin, alergi aneh)
2. Tradisi & Aturan Gila — Hukum/norma/kebiasaan absurd dari suku/negara tertentu yang bikin audiens kaget
3. Kejahatan / Kejadian Konyol — Kasus kriminal/peristiwa hukum yang gagal total karena kecerobohan pelaku yang kocak
4. Drama & Isu Netizen — Fenomena media sosial, perdebatan viral, konten settingan yang ketahuan
5. Pekerjaan Terekstrem / Teraneh — Profesi tak biasa dengan gaji fantastis atau risiko absurd
6. Eksperimen / Aksi Nekat — Orang yang melakukan hal konyol demi membuktikan sesuatu/konten, lalu dapat konsekuensi

=== FORMAT OUTPUT (WAJIB) ===
Reply with ONLY a valid JSON array. Each element MUST have these exact fields:
[
  {
    "title": "Judul Hook max 5-7 kata, kontras/provokatif/angka ekstrem, BAHASA INDONESIA",
    "summary": "Ringkasan konsep 2-3 kalimat, penjelasan detail inti cerita",
    "viral_score": "S+ atau S atau A atau B atau C (S+=paling viral, C=paling rendah)",
    "emotion_trigger": "salah satu: Kuriositas Ekstrem / Gemes / Mind-Blowing / Momen Lucu / Empathy",
    "angle": "salah satu: Sarcastic/Lucu / Ilmiah/Fakta / Mengkritik / Storytelling",
    "reason": "Alasan viral: kenapa audiens bakal nonton sampai habis dan komen"
  }
]

=== ATURAN PENTING ===
- Topik harus dalam BAHASA INDONESIA.
- Kombinasikan EVERGREEN dan TOPIC TRENDING.
- JANGAN generik — harus spesifik, ada nama tempat/orang/angka konkret.
- Hook harus bikin orang GAK BISA skip kalau lihat di FYP.
- Setiap topik harus unik, jangan ada yang mirip satu sama lain.
- HANYA balas JSON array. Tanpa teks lain, tanpa markdown, tanpa penjelasan."""

VALID_SCORES = {"S+", "S", "A", "B", "C"}


def _build_user_prompt(
    mode: str,
    language: str,
    categories: list[str],
    target_audience: str,
    count: int,
    existing_titles: list[str],
) -> str:
    parts = [
        f"Generate {count} video topic ideas for YouTube Shorts / TikTok.",
        f"Mode: {mode} {'(fokus topik yang sedang trending/hot saat ini)' if mode == 'Trending' else '(fokus topik evergreen/berlaku kapan saja)'}",
    ]

    if categories:
        parts.append(f"Kategori: {', '.join(categories)}")

    if target_audience:
        parts.append(f"Target audiens: {target_audience}")

    if existing_titles:
        titles_str = "; ".join(existing_titles[:20])
        parts.append(f"\nJANGAN buat topik yang mirip dengan daftar berikut:\n{titles_str}")

    parts.append("\nHANYA balas JSON array murni. Tanpa penjelasan apapun.")
    return "\n".join(parts)


def _parse_topics(raw: str) -> list[dict]:
    cleaned = raw.strip()

    code_block = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", cleaned, re.DOTALL)
    if code_block:
        cleaned = code_block.group(1)
    else:
        match = re.search(r"\[.*\]", cleaned, re.DOTALL)
        if match:
            cleaned = match.group(0)

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        return []

    if not isinstance(data, list):
        return []

    valid = []
    for item in data:
        if not isinstance(item, dict):
            continue
        if "title" not in item:
            continue

        score = str(item.get("viral_score", "C")).upper()
        if score not in VALID_SCORES:
            score = "C"
        item["viral_score"] = score

        item.setdefault("summary", "")
        item.setdefault("reason", "")
        item.setdefault("emotion_trigger", "")
        item.setdefault("angle", "")

        if "viral_reason" in item and "reason" not in item:
            item["reason"] = item.pop("viral_reason")

        valid.append(item)

    return valid


def generate_topics(
    mode: str,
    language: str,
    categories: list[str],
    target_audience: str,
    count: int,
) -> tuple[list[dict], str | None, str | None]:
    existing = get_recent_topics(30)
    existing_titles = [t["title"] for t in existing]

    user_prompt = _build_user_prompt(
        mode, language, categories, target_audience, count, existing_titles,
    )

    raw, provider, error = chat_completion(SYSTEM_PROMPT, user_prompt)

    if raw is None:
        return [], None, error

    topics = _parse_topics(raw)

    if not topics:
        retry_prompt = user_prompt + "\n\nPENTING: HANYA balas JSON array murni [{...}]. Tanpa penjelasan apapun."
        raw, provider, error = chat_completion(SYSTEM_PROMPT, retry_prompt)
        if raw:
            topics = _parse_topics(raw)

    if not topics:
        try:
            DEBUG_LOG.write_text(
                f"=== PROVIDER: {provider} ===\n\n=== RAW RESPONSE ===\n{raw or '(empty)'}\n\n=== ERROR: {error}\n",
                encoding="utf-8",
            )
        except Exception:
            pass
        return [], provider, error or "Response AI tidak menghasilkan topik yang valid. Cek debug_ai_response.txt"

    saved = []
    for t in topics[:count]:
        record = {
            "title": t["title"],
            "summary": t.get("summary", ""),
            "reason": t.get("reason", ""),
            "viral_score": t.get("viral_score", "C"),
            "category": ", ".join(categories) if categories else "",
            "language": language,
            "is_used": 0,
            "emotion_trigger": t.get("emotion_trigger", ""),
            "angle": t.get("angle", ""),
            "viral_reason": t.get("viral_reason", t.get("reason", "")),
        }
        topic_id = save_topic(record)
        record["id"] = topic_id
        saved.append(record)

    return saved, provider, None
