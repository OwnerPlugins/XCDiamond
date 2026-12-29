# -*- coding: utf-8 -*-
"""Shades and panels blended into a picture once, instead of on every redraw.

OpenPLi (and every image where the CPU draws the OSD) blends each semi-transparent PNG again
whenever a text above it changes: the screen redraws like a shutter.  Here the picture and the
layers above it become one opaque JPEG with the size of the widget.
Needs python3-pillow; without it AVAILABLE is False and the skins keep their separate layers."""
from __future__ import print_function

import os
from hashlib import md5

try:
    from PIL import Image
    AVAILABLE = True
except Exception:
    Image = None
    AVAILABLE = False

KEEP = 24  # pictures kept in the folder


def _clean(folder):
    files = [os.path.join(folder, f) for f in os.listdir(folder)]
    files = [f for f in files if f.endswith(".jpg")]
    files.sort(key=os.path.getmtime)
    for f in files[:-KEEP]:
        os.remove(f)


def compose(source, size, layers, folder):
    """source: picture file; size: (width, height) of the widget in pixels;
    layers: [(png, x, y, w, h)] in pixels of the widget, bottom first.
    Returns the file of the finished picture, or None.  Slow: call it in a thread."""
    if not AVAILABLE:
        return None
    try:
        key = "%s|%s|%s|%s" % (source, os.path.getmtime(source), size, layers)
        target = os.path.join(
            folder, md5(
                key.encode("utf-8")).hexdigest() + ".jpg")
        if os.path.isfile(target):
            return target
        if not os.path.isdir(folder):
            os.makedirs(folder)
        with Image.open(source) as picture:
            canvas = picture.convert("RGB").resize(size, Image.BILINEAR)
        for name, x, y, w, h in layers:
            with Image.open(name) as layer:
                layer = layer.convert("RGBA")
            if layer.size != (w, h):
                layer = layer.resize((w, h), Image.BILINEAR)
            canvas.paste(layer, (x, y), layer)
        part = "%s.%s.part" % (target, id(canvas))
        canvas.save(part, "JPEG", quality=90)
        os.rename(part, target)
        _clean(folder)
        return target
    except Exception as err:
        print("[flatart] %s: %s" % (source, err))
        return None


def composeAsync(source, size, layers, folder, callback):
    """compose() in a thread; callback(file or None) on the main loop."""
    from twisted.internet import reactor

    def work():
        result = compose(source, size, layers, folder)
        reactor.callFromThread(callback, result)
    reactor.callInThread(work)
