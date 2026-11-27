# -*- coding: utf-8 -*-
"""Fallback font so scripts the box font lacks (Arabic above all) are not drawn as empty boxes.

The bundled DejaVu Sans is registered as a REPLACEMENT font: Enigma2 uses it only for the
glyphs missing in the current skin font, so Latin text and the ★ ♥ ▶ symbols stay as they are.
It is added once, for the whole box; it only fills gaps, so it changes nothing else."""

import os

from .ui import PLUGIN_DIR

FONT_FILE = os.path.join(PLUGIN_DIR, "fonts", "DejaVuSans.ttf")
_done = False


def ensure_fonts():
    global _done
    if _done:
        return
    _done = True
    try:
        from enigma import addFont
        if os.path.exists(FONT_FILE):
            # (file, name, scale=100, is_replacement=1 -> global fallback for missing glyphs)
            addFont(FONT_FILE, "XCDiamondFallback", 100, 1)
            print("[XCDiamond] fallback font registered (Arabic and other scripts)")
    except Exception as e:
        print("[XCDiamond] font: %s" % e)
