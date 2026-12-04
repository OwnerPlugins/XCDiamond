# -*- coding: utf-8 -*-
"""XC Diamond: plugin metadata and gettext setup.

The single source of the version is __version__ here: core.py, the Info screen, the updater
and tools/make_release.py all read it from this file (same workflow as the other repos).

Source strings are English. Translations live in locale/<lang>/LC_MESSAGES/XCDiamond.mo
(template: locale/XCDiamond.pot). Strings not found in the plugin domain fall back to the
Enigma2 domain, so common words ("Yes", "No", "Cancel") use the image translation.
"""

import gettext
import os

__author__ = "Lululla"
__email__ = "ekekaz@gmail.com"
__copyright__ = "Copyright (c) 2026 Lululla"
__license__ = "GPL-v2"
__version__ = "1.1"

PLUGIN_NAME = "XC Diamond"
PLUGIN_DOMAIN = "XCDiamond"
LOCALE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "locale")
# Debug logging off in releases; create /etc/enigma2/xc/debug to switch it on
# (same switch as ui.py). Only the developer tools read this flag.
DEBUG = os.path.exists("/etc/enigma2/xc/debug")
SYSTEM_DIR = '/etc/enigma2/xcdiamond'

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/134.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "it-IT,it;q=0.9,en-US;q=0.8,en;q=0.7",
    "Connection": "keep-alive",
}


def locale_init():
    gettext.bindtextdomain(PLUGIN_DOMAIN, LOCALE_DIR)


def _(text):
    if not text:
        return text
    translated = gettext.dgettext(PLUGIN_DOMAIN, text)
    if translated == text:
        translated = gettext.gettext(text)
    return translated


def ngettext(singular, plural, n):
    translated = gettext.dngettext(PLUGIN_DOMAIN, singular, plural, n)
    if translated in (singular, plural):
        translated = gettext.ngettext(singular, plural, n)
    return translated


locale_init()
try:
    from Components.Language import language
    language.addCallback(locale_init)
except Exception:          # outside Enigma2 (tests)
    pass
