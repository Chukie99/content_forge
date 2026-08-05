# ContentForge UI Redesign — Studio Dashboard

**Date:** 2026-08-05
**Status:** Approved
**Priority:** Functional (workflow efficiency)

---

## Overview

Redesign ContentForge UI dari tab-based layout ke **Studio Dashboard** layout dengan sidebar navigation, visual progress indicator, dan fitur baru untuk efisiensi workflow.

## Goals

1. **Fungsional** — Workflow lebih cepat, kurangi klik & copy-paste
2. **Visual** — Tampilan premium/profesional untuk content creator
3. **Skalabilitas** — Mudah tambah fitur baru tanpa UI berantakan

---

## Architecture

### Layout Structure

```
┌─────────────────────────────────────────────────────────────┐
│  ◆ ContentForge                              [Settings] [?] │  Header (40px)
├──────────┬──────────────────────────────────────────────────┤
│          │                                                  │
│  ◉ Riset │   ┌─ Area Konten ─────────────────────────────┐ │
│  ✓ Riset │   │                                           │ │
│          │   │  (Konten tab aktif)                       │ │
│  ○ Naskah│   │                                           │ │
│          │   │                                           │
│  ○ Video │   │                                           │ │
│          │   │                                           │
│  ○ SEO   │   └───────────────────────────────────────────┘ │
│          │                                                  │
│  ─────── │                                                  │
│  History │                                                  │
│  Batch   │                                                  │
│  Trending│                                                  │
│  Compete │                                                  │
│          │                                                  │
├──────────┴──────────────────────────────────────────────────┤
│  ● Provider: OpenRouter  │  ● API Key  │  Ready            │  Status Bar (28px)
└─────────────────────────────────────────────────────────────┘
```

### Dimensions

| Elemen | Lebar/Tinggi | Warna |
|--------|-------------|-------|
| Sidebar | 180px fixed | #0D1117 |
| Area konten | Sisa lebar | #12181F |
| Header | 40px | #0D141B |
| Status bar | 28px | #0E141B |

---

## Sidebar Navigation

### Workflow Items (bagian atas)

| Item | Icon | Status States |
|------|------|---------------|
| 1. Riset Topik | ○/◉/✓ | ○ pending, ◉ active, ✓ done |
| 2. Buat Naskah | ○/◉/✓ | Same |
| 3. Cari Video | ○/◉/✓ | Same |
| 4. SEO & Tags | ○/◉/✓ | Same |

**Status Logic:**

| Tahap | ✓ (done) ketika |
|-------|------------------|
| Riset | `topic_selected` signal ter-trigger |
| Naskah | `script_edit.toPlainText()` tidak kosong |
| Video | `_timeline_data` tidak kosong |
| SEO | `titles` list tidak kosong |

**Interaction:**
- Klik = switch ke tab tersebut
- Hover: background #1A2330
- Active: amber dot #F5A623
- Done: green checkmark #4FBF8B

### Tools Items (bagian bawah)

| Item | Icon |
|------|------|
| History | 📋 |
| Batch Mode | 📦 |
| Trending | 📈 |
| Competitor | 🎯 |
| Settings (pinned bawah) | ⚙ |

### Inline Status Badges

| Badge | Arti |
|-------|------|
| `—` | Belum mulai |
| `● Generating...` | AI sedang proses |
| `✓ 5 topik` | Selesai + jumlah |
| `✓ 342 chars` | Naskah + karakter |
| `✓ 12 video` | Footage ditemukan |
| `✓ Ready` | SEO siap |

---

## Area Konten — Layout per Tahap

### Tahap 1: Riset Topik

**Layout: 2 kolom** (parameter 40%, hasil 60%)

- Kiri: Parameter Riset (niche, mode, bahasa, jumlah, kategori checkboxes) + Generate button
- Kanan: Hasil Riset (table dengan topik, badge viral score, tombol "Gunakan")

### Tahap 2: Buat Naskah

**Layout: Single column, stacked sections**

1. Topik Terpilih (card: judul, ringkasan, skor)
2. Naskah (style dropdown + Generate button + text editor + char count/duration)
3. Voice Over TTS (voice dropdown + Generate/Play/Save)
4. Translate (language dropdown + Auto Detect + Translate)

### Tahap 3: Cari Video

**Layout: 2 kolom** (timeline 35%, hasil 65%)

- Kiri: Timeline Footage (segment cards dengan timing, stage badge, footage type)
- Kanan: Hasil Pencarian (video grid cards dengan thumbnail, title, platform badge, download)

### Tahap 4: SEO & Tags

**Layout: Single column, stacked sections**

1. SEO YouTube (judul variants, deskripsi, keywords chips, hashtags chips)
2. Export buttons (Copy All for YouTube, Report, SRT, EDL, Chapters)

---

## New Features

### 1. Auto-Navigate (Continue Flow)

- Klik "Gunakan Topik" → Status Riset ✓ → Auto-pindah Tahap 2
- Generate Script selesai → Status Naskah ✓ → Tombol "Lanjut Tahap 3" muncul
- User tidak perlu klik sidebar manual

### 2. "Copy All for YouTube" Button

Satu klik copy format siap paste:

```
Judul: [judul SEO]

Deskripsi:
[deskripsi SEO]

[keywords]
#hashtag1 #hashtag2 #hashtag3
```

### 3. Empty State Guidance

Saat tahap belum ada data, tampilkan:
- Ikon + pesan informatif
- Tombol shortcut ke tahap sebelumnya

### 4. Keyboard Shortcuts

| Shortcut | Fungsi |
|----------|--------|
| `Ctrl+1/2/3/4` | Switch tahap |
| `Ctrl+Enter` | Jalankan aksi utama (Generate) |
| `Ctrl+Shift+C` | Copy All for YouTube |
| `Esc` | Batal / tutup dialog |

### 5. Settings Access dari Header

Tombol ⚙ di header kanan atas → langsung buka Settings dialog.

---

## Color Palette — Dark Mode

| Token | Hex | Penggunaan |
|-------|-----|------------|
| `bg-primary` | `#0D1117` | Sidebar, header |
| `bg-secondary` | `#12181F` | Area konten |
| `bg-tertiary` | `#1A2330` | Card, groupbox |
| `bg-input` | `#0E141B` | Text input |
| `border` | `#2D2D30` | Default border |
| `border-focus` | `#F5A623` | Focus border |
| `text-primary` | `#E8EAED` | Teks utama |
| `text-secondary` | `#8B95A1` | Label |
| `text-muted` | `#4A5561` | Disabled |
| `accent` | `#F5A623` | Primary button, active |
| `accent-hover` | `#FFB940` | Hover state |
| `success` | `#4FBF8B` | Checkmark, done |
| `error` | `#E55A5A` | Error |
| `surface-hover` | `#263040` | Hover states |

---

## Typography

| Elemen | Font | Size | Weight |
|--------|------|------|--------|
| Body | Inter / Segoe UI | 11px | 400 |
| Group title | Inter / Segoe UI | 11px | 600 |
| Sidebar label | Inter / Segoe UI | 12px | 500 |
| Heading | Inter / Segoe UI | 14px | 600 |
| Badge/status | JetBrains Mono | 10px | 500 |

---

## Design Tokens

### Border Radius

| Elemen | Radius |
|--------|--------|
| Button, Input | 4px |
| Card, GroupBox | 6px |
| Badge, Chip | 10px |
| Status circle | 50% |

### Spacing

| Token | Value |
|-------|-------|
| `xs` | 4px |
| `sm` | 8px |
| `md` | 12px |
| `lg` | 16px |
| `xl` | 24px |

---

## New Components to Build

| Komponen | File | Fungsi |
|----------|------|--------|
| `SidebarNav` | `ui/components/sidebar.py` | Sidebar widget |
| `StatusIndicator` | `ui/components/status_indicator.py` | Circle icon status |
| `ContentArea` | `main.py` | QStackedWidget (upgrade) |

---

## Files to Modify

| File | Perubahan |
|------|-----------|
| `main.py` | Replace QStackedWidget dengan sidebar + content area |
| `style/theme.qss` | Update untuk sidebar styling |
| `ui/components/sidebar.py` | NEW — SidebarNav widget |
| `ui/components/status_indicator.py` | NEW — StatusIndicator widget |
| `ui/tab_topic.py` | Layout 2 kolom |
| `ui/tab_script.py` | Layout stacked sections |
| `ui/tab_video.py` | Layout 2 kolom (timeline + grid) |
| `ui/tab_seo.py` | Tambah "Copy All for YouTube" button |
| `ui/components/pipeline_stepper.py` | REMOVE (replaced by sidebar) |

---

## Testing

- Semua test existing harus tetap pass
- Manual testing: navigasi sidebar, status indicator update, keyboard shortcuts
- Visual testing: dark mode, light mode, responsive (min 960x640)

---

## Out of Scope

- Light mode redesign (hanya update color tokens, tidak refactor)
- Mobile/responsive layout
- Animasi transisi antar tahap (bisa ditambah nanti)
