#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Refresh the translation template and the .po/.mo files of XC Diamond.

Run from the plugin folder (the "Update Translations" GitHub workflow does this for you):
    python3 update_translations.py

It extracts the strings marked with _(), N_() and ngettext() from the .py files into
locale/XCDiamond.pot, merges them into each locale/<lang>/LC_MESSAGES/XCDiamond.po
(keeping the existing translations) and compiles the .mo files.
Needs GNU gettext (xgettext, msgmerge, msgfmt). Without it, it exits without changes.
"""

import glob
import os
import subprocess
import sys

DOMAIN = "XCDiamond"
HERE = os.path.dirname(os.path.abspath(__file__))
LOCALE = os.path.join(HERE, "locale")
POT = os.path.join(LOCALE, DOMAIN + ".pot")


def have(tool):
    try:
        subprocess.check_output([tool, "--version"])
        return True
    except Exception:
        return False


def main():
    if not all(have(t) for t in ("xgettext", "msgmerge", "msgfmt")):
        print("GNU gettext not found (xgettext/msgmerge/msgfmt): nothing to do.")
        return 0
    if not os.path.isdir(LOCALE):
        os.makedirs(LOCALE)
    sources = sorted(glob.glob(os.path.join(HERE, "*.py")))
    subprocess.check_call(["xgettext",
                           "--language=Python",
                           "--from-code=UTF-8",
                           "--keyword=_",
                           "--keyword=N_",
                           "--keyword=ngettext:1,2",
                           "--package-name=XC Diamond",
                           "--no-location",
                           "--sort-output",
                           "-o",
                           POT] + sources)
    print("Template updated: %s" % POT)
    for po in glob.glob(
        os.path.join(
            LOCALE,
            "*",
            "LC_MESSAGES",
            DOMAIN +
            ".po")):
        subprocess.check_call(["msgmerge",
                               "--quiet",
                               "--update",
                               "--backup=none",
                               "--no-location",
                               "--sort-output",
                               po,
                               POT])
        subprocess.check_call(["msgfmt", "-o", po[:-3] + ".mo", po])
        print("Updated: %s" % po)
    return 0


if __name__ == "__main__":
    sys.exit(main())
