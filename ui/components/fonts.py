import os
from pathlib import Path
from PyQt6.QtGui import QFontDatabase, QFont

FONTS_DIR = Path(__file__).parent.parent.parent / "assets" / "fonts"

FONT_FAMILY_INTER = "Inter"
FONT_FAMILY_JETBRAINS = "JetBrains Mono"
FALLBACK_SANS = "Segoe UI"
FALLBACK_MONO = "Consolas"

_fonts_loaded = False


def load_fonts():
    global _fonts_loaded
    if _fonts_loaded:
        return

    if not FONTS_DIR.exists():
        _fonts_loaded = True
        return

    for font_file in FONTS_DIR.glob("*.ttf"):
        font_id = QFontDatabase.addApplicationFont(str(font_file))
        if font_id != -1:
            families = QFontDatabase.applicationFontFamilies(font_id)
            if families:
                pass

    _fonts_loaded = True


def font_sans(size: int = 11, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    load_fonts()
    font = QFont(FONT_FAMILY_INTER, size)
    font.setWeight(weight)
    if not QFontDatabase.families() or FONT_FAMILY_INTER not in QFontDatabase.families():
        font.setFamily(FALLBACK_SANS)
    return font


def font_mono(size: int = 11, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    load_fonts()
    font = QFont(FONT_FAMILY_JETBRAINS, size)
    font.setWeight(weight)
    if not QFontDatabase.families() or FONT_FAMILY_JETBRAINS not in QFontDatabase.families():
        font.setFamily(FALLBACK_MONO)
    return font


def style_sans(size: int = 11, weight: int = 500) -> str:
    w = "bold" if weight >= 600 else "normal"
    return f'font-family: "{FONT_FAMILY_INTER}", "{FALLBACK_SANS}"; font-size: {size}px; font-weight: {w};'


def style_mono(size: int = 11, weight: int = 500) -> str:
    w = "bold" if weight >= 600 else "normal"
    return f'font-family: "{FONT_FAMILY_JETBRAINS}", "{FALLBACK_MONO}"; font-size: {size}px; font-weight: {w};'
