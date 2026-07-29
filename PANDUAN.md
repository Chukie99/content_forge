# ContentForge - Panduan Lengkap

## Cara Pakai (Step by Step)

### 1. Setup Awal
```
1. Buka menu File → Settings
2. Pilih provider (OpenRouter atau Groq)
3. Masukkan API Key (gratis dari openrouter.ai atau console.groq.com)
4. Klik "Test Connection" untuk verifikasi key
5. Klik "Refresh" untuk load daftar model tersedia
6. (Opsional) Masukkan Pexels/Pixabay API Key untuk footage gratis
7. Klik Save
```

### 2. Proses Pembuatan Video

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│  1. RISET   │ →  │  2. NASKAH  │ →  │  3. VIDEO   │ →  │  4. SEO     │
│  Topik      │    │  Script     │    │  Footage    │    │  Judul/Tag  │
└─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘
```

---

## Tahap 1: Riset Topik
```
1. Klik "Generate Topics" atau masukkan topik manual
2. Pilih topik dari list (klik untuk pilih)
3. Lihat skor viral (S, A, B, C)
4. Klik topik → otomatis lanjut ke Tahap 2
```

## Tahap 2: Buat Naskah
```
1. Pilih gaya penulisan (Misteri, Bersahabat, Dramatis, Edukatif, Custom)
2. Klik "Generate Script"
3. Naskah akan muncul di textbox
4. Lihat durasi (M:SS) di bawah textbox
5. Copy atau Download hasilnya

TIPS:
- Copy naskah untuk voice over di CapCut/Premiere
- Download .txt untuk disimpan
```

## Tahap 3: Cari Video/Footage
```
1. Masukkan keyword (otomatis dari naskah)
2. Klik "Search Footage"
3. Timeline akan muncul (4-6 scene)
4. Buka URL footage untuk download

Sources:
- Pexels.com (gratis, no credit)
- Pixabay.com (gratis, no credit)
- X/Twitter (cari trending video)
```

## Tahap 4: SEO & Publishing
```
1. Klik "Generate SEO"
2. Dapat:
   - Judul YouTube (5 opsi)
   - Deskripsi
   - Keywords (untuk tags)
   - Hashtags
3. Copy semua untuk paste ke YouTube
```

---

## Fitur Tambahan

### Niche Templates
```
1. Di Tahap 1, pilih "Niche Template" dari dropdown
2. Klik "Manage" untuk buat/edit/delete template
3. Setiap template punya: nama, kategori, emotion triggers, gaya hook
4. Template bawaan: "Commentary & Drama (Issei Nugroho)"
```

### Voice Over (TTS)
```
1. Di Tahap 2, setelah generate naskah
2. Pilih suara dari dropdown (ID/EN/JP/KR/CN/MY/TH/VN)
3. Klik "Generate Voice Over"
4. Klik "▶ Play" untuk preview
5. Klik "Save Audio As..." untuk simpan .mp3
```

### Batch Generation
```
1. Ctrl+B atau View → Batch Mode
2. Atur parameter: mode, jumlah topik, gaya script
3. Centang "Auto-generate script" jika ingin langsung dapat naskah
4. Klik "Start Batch Generation"
5. Progress bar & status per baris akan update
6. Klik "Gunakan" pada baris yang sudah selesai
```

### Export Subtitle (.srt)
```
1. Di Tahap 4 (SEO), scroll ke Export
2. Klik "Export Subtitle (.srt)"
3. Pilih lokasi simpan
4. File .srt siap di-import ke video editor
```

### Export EDL
```
1. Di Tahap 4 (SEO), scroll ke Export
2. Klik "Export EDL"
3. File EDL siap di-import ke CapCut/Premiere/DaVinci
```

### Translate Naskah
```
1. Di Tahap 2, scroll ke bawah
2. Pilih bahasa tujuan
3. Klik "Translate"
4. Naskah berubah ke bahasa pilihan
```

### History / Session
```
- Ctrl+S = Save session saat ini
- Ctrl+H = Buka history
- Klik session untuk load ulang
```

### Trending Topics
```
- Ctrl+T = Buka trending
- Klik "Fetch & Analyze" 
- Lihat ide konten dari trending
```

### Competitor Analysis
```
- Ctrl+M = Buka competitor
- Masukkan query/niche
- Klik "Analyze"
- Lihat kekuatan & kelemahan kompetitor
```

### Dark/Light Mode
```
- File → Settings → Theme
- Pilih Dark atau Light
- Restart app untuk apply
```

---

## Workflow Singkat

```
1. Riset Topik → Generate → Pilih Topik
2. Generate Script → Copy naskah
3. Buka CapCut/Premiere → Rekam voice over
4. Search Footage → Download video
5. Edit di CapCut → Tambah teks & musik
6. SEO → Copy judul & tags → Upload YouTube
```

---

## Troubleshooting

| Masalah | Solusi |
|---------|--------|
| "API Key not valid" | Settings → masukkan key baru, atau klik "Test Connection" |
| "No response from AI" | Coba provider lain (Groq/OpenRouter) |
| Video tidak muncul | Coba keyword berbeda |
| Naskah terlalu panjang | Kurangi jumlah topik di Tahap 1 |
| "Pexels API key belum diisi" | Settings → masukkan Pexels API key |
| "TikTok/Instagram scraping dinonaktifkan" | Settings → centang Enable TikTok/Instagram |
| TTS error | Jalankan: pip install edge-tts |
| Build EXE gagal | Jalankan: pip install pyinstaller, lalu python build.py |
