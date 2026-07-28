import json
import re
from core.ai_client import chat_completion
from core.db import get_recent_topics, save_topic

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

=== FORMAT OUTPUT ===
Untuk setiap topik, BUAT DENGAN STRUKTUR INI:
- Judul Hook (Max 5-7 kata): Kontras, provokatif, atau memuat angka/kondisi ekstrem. BAHASA INDONESIA.
- Ringkasan Konsep (2-3 kalimat): Penjelasan detail inti cerita tanpa bertele-tele.
- Trigger Emosi: Pilih satu dari: Kuriositas Ekstrem / Gemes / Mind-Blowing / Momen Lucu / Empathy
- Angle Pembahasan: Cara membawakan (Sarcastic/Lucu, Ilmiah/Fakta, Mengkritik, Storytelling)
- Alasan Viral: Kenapa audiens bakal nonton sampai habis dan meramaikan kolom komentar.

=== ATURAN PENTING ===
- Topik harus dalam BAHASA INDONESIA.
- Kombinasikan EVERGREEN dan TOPIC TRENDING.
- JANGAN generik — harus spesifik, ada nama tempat/orang/angka konkret.
- Hook harus bikin orang GAK BISA skip kalau lihat di FYP.
- Setiap topik harus unik, jangan ada yang mirip satu sama lain.
- HANYA balas JSON array. Tanpa teks lain, tanpa markdown."""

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
        if not all(k in item for k in ("title", "summary", "viral_score")):
            continue

        score = str(item.get("viral_score", "C")).upper()
        if score not in VALID_SCORES:
            score = "C"
        item["viral_score"] = score

        if "viral_reason" in item and "reason" not in item:
            item["reason"] = item.pop("viral_reason")
        elif "reason" not in item:
            item["reason"] = ""

        valid.append(item)

    return valid


def generate_topics(
    mode: str,
    language: str,
    categories: list[str],
    target_audience: str,
    count: int,
) -> tuple[list[dict], str | None]:
    existing = get_recent_topics(30)
    existing_titles = [t["title"] for t in existing]

    user_prompt = _build_user_prompt(
        mode, language, categories, target_audience, count, existing_titles,
    )

    raw, provider = chat_completion(SYSTEM_PROMPT, user_prompt)

    if raw is None:
        return [], None

    topics = _parse_topics(raw)

    if not topics:
        retry_prompt = user_prompt + "\n\nPENTING: HANYA balas JSON array murni [{...}]. Tanpa penjelasan apapun."
        raw, provider = chat_completion(SYSTEM_PROMPT, retry_prompt)
        if raw:
            topics = _parse_topics(raw)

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

    return saved, provider
