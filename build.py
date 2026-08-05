"""
ContentForge Build Script
Builds a single-file Windows executable using PyInstaller.

Usage:
    python build.py

Requirements:
    pip install pyinstaller

Output:
    dist/ContentForge.exe
"""

import subprocess
import sys
import os
from pathlib import Path


def build():
    root = Path(__file__).parent
    dist = root / "dist"
    build_dir = root / "build"

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--windowed",
        "--name", "ContentForge",
        "--distpath", str(dist),
        "--workpath", str(build_dir),
        "--clean",
        "--noconfirm",
        "--hidden-import", "core.db",
        "--hidden-import", "core.secure_store",
        "--hidden-import", "core.ai_client",
        "--hidden-import", "core.topic_engine",
        "--hidden-import", "core.script_engine",
        "--hidden-import", "core.seo_engine",
        "--hidden-import", "core.video_scraper",
        "--hidden-import", "core.timeline_engine",
        "--hidden-import", "core.export_engine",
        "--hidden-import", "core.translate_engine",
        "--hidden-import", "core.trending_engine",
        "--hidden-import", "core.competitor_engine",
        "--hidden-import", "core.tts_engine",
        "--hidden-import", "ui.tab_topic",
        "--hidden-import", "ui.tab_script",
        "--hidden-import", "ui.tab_video",
        "--hidden-import", "ui.tab_seo",
        "--hidden-import", "ui.tab_history",
        "--hidden-import", "ui.tab_trending",
        "--hidden-import", "ui.tab_competitor",
        "--hidden-import", "ui.tab_batch",
        "--hidden-import", "ui.settings_dialog",
        "--hidden-import", "ui.niche_dialog",
        "--hidden-import", "ui.components.spinner",
        "--hidden-import", "ui.components.badge",
        "--hidden-import", "ui.components.card",
        "--hidden-import", "ui.components.fonts",
        "--hidden-import", "PyQt6",
        "--hidden-import", "PyQt6.QtWidgets",
        "--hidden-import", "PyQt6.QtCore",
        "--hidden-import", "PyQt6.QtGui",
        "--hidden-import", "requests",
        "--hidden-import", "bs4",
        "--hidden-import", "keyring",
        "--hidden-import", "yt_dlp",
        "--hidden-import", "json",
        "--hidden-import", "sqlite3",
        "--hidden-import", "csv",
        "--hidden-import", "re",
        "--hidden-import", "logging",
        "--collect-data", "PyQt6",
        "--icon", str(root / "assets" / "icon.ico") if (root / "assets" / "icon.ico").exists() else "NONE",
        str(root / "main.py"),
    ]

    print("=" * 60)
    print("ContentForge Builder")
    print("=" * 60)
    print(f"Building from: {root}")
    print(f"Output: {dist / 'ContentForge.exe'}")
    print("=" * 60)

    result = subprocess.run(cmd, cwd=str(root))

    if result.returncode == 0:
        exe = dist / "ContentForge.exe"
        if exe.exists():
            size_mb = exe.stat().st_size / (1024 * 1024)
            print(f"\n✓ Build successful!")
            print(f"  Output: {exe}")
            print(f"  Size: {size_mb:.1f} MB")
        else:
            print("\n✗ Build completed but exe not found")
    else:
        print(f"\n✗ Build failed with exit code {result.returncode}")
        sys.exit(1)


if __name__ == "__main__":
    build()
