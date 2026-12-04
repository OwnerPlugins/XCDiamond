# -*- coding: utf-8 -*-
"""Network: HTTP requests, JSON, image downloads, background execution, /tmp cache upkeep.
No Enigma2 dependency except twisted (present on every image)."""

import hashlib
import json
import os
import ssl
import sys
import threading
import time

PY3 = sys.version_info[0] >= 3

if PY3:
    from urllib.request import Request, urlopen
    from urllib.parse import urlencode as _urlencode, quote
else:  # Python 2
    from urllib2 import Request, urlopen
    from urllib import urlencode as _urlencode, quote


def urlencode(params):
    """Like urllib.urlencode, but does not break on accented letters with Python 2."""
    items = params.items() if isinstance(params, dict) else params
    if not PY3:
        items = [(k.encode("utf-8") if isinstance(k, unicode) else k,  # noqa: F821
                  v.encode("utf-8") if isinstance(v, unicode) else v)  # noqa: F821
                 for k, v in items]
    return _urlencode(list(items))


def quote_part(text):
    """One URL path segment (username, password...): '/', '#', '?', '&' and spaces are escaped."""
    text = u"%s" % (text or u"")
    if not PY3:
        text = text.encode("utf-8")
    return quote(text, safe="")


USER_AGENT = "Mozilla/5.0 (Linux; Enigma2) XCDiamond/1.0"
CACHE_DIR = "/tmp/xcdiamond"
# a poster bigger than this is not a poster
MAX_IMAGE_BYTES = 5 * 1024 * 1024
CACHE_MAX_BYTES = 40 * 1024 * 1024       # /tmp is RAM on most receivers
CACHE_MAX_AGE = 7 * 86400

__all__ = [
    "http_get",
    "get_json",
    "open_stream",
    "download",
    "run_async",
    "on_main",
    "prune_cache",
    "urlencode",
    "quote",
    "quote_part",
    "CACHE_DIR"]


class TooLarge(IOError):
    pass


def _ssl_context(verify):
    """verify=False: many receivers have old CA certificates and IPTV panels often use
    self-signed certificates, so content requests do not check them.
    verify=True: used for code and licence (updater, license_box), where checking is a must."""
    try:
        if verify:
            ctx = ssl.create_default_context()
            ctx.check_hostname = True
            ctx.verify_mode = ssl.CERT_REQUIRED
        else:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
        return ctx
    except Exception:
        return None


_CTX = _ssl_context(False)
_CTX_VERIFIED = None


def verified_context():
    global _CTX_VERIFIED
    if _CTX_VERIFIED is None:
        _CTX_VERIFIED = _ssl_context(True)
        if _CTX_VERIFIED is not None:
            # Some images ship the CA bundle in a non-standard place
            for bundle in (
                "/etc/ssl/certs/ca-certificates.crt",
                "/etc/pki/tls/certs/ca-bundle.crt",
                    "/usr/lib/ssl/certs/ca-certificates.crt"):
                if os.path.exists(bundle):
                    try:
                        _CTX_VERIFIED.load_verify_locations(bundle)
                    except Exception:
                        pass
                    break
    return _CTX_VERIFIED


def has_ca_certificates():
    """True when the receiver has a CA bundle, so HTTPS certificates can be checked."""
    try:
        paths = ssl.get_default_verify_paths()
        if paths.cafile and os.path.exists(paths.cafile):
            return True
        if paths.capath and os.path.isdir(
                paths.capath) and os.listdir(
                paths.capath):
            return True
    except Exception:
        pass
    return any(
        os.path.exists(b) for b in (
            "/etc/ssl/certs/ca-certificates.crt",
            "/etc/pki/tls/certs/ca-bundle.crt",
            "/usr/lib/ssl/certs/ca-certificates.crt"))


def _open(url, timeout, headers, data=None, verify=False):
    h = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if headers:
        h.update(headers)
    req = Request(url, data=data, headers=h)
    if url.startswith("https"):
        ctx = verified_context() if verify else _CTX
        if ctx is None:
            if verify:
                raise IOError("TLS not available on this receiver")
            return urlopen(req, timeout=timeout)
        try:
            return urlopen(req, timeout=timeout, context=ctx)
        except TypeError:                     # very old Python 2.7 without context=
            if verify:
                raise IOError("this Python cannot verify HTTPS certificates")
            return urlopen(req, timeout=timeout)
    return urlopen(req, timeout=timeout)


def http_get(
        url,
        timeout=15,
        headers=None,
        max_bytes=0,
        verify=False,
        data=None):
    """GET (POST when data is given) and return the response bytes. Raises on error.
    max_bytes: stop with TooLarge beyond that size (0 = no limit).
    verify: check the HTTPS certificate (always for code and licences)."""
    resp = _open(url, timeout, headers, data=data, verify=verify)
    try:
        if not max_bytes:
            return resp.read()
        try:
            declared = int(resp.headers.get("Content-Length") or 0)
        except (TypeError, ValueError, AttributeError):
            declared = 0
        if declared > max_bytes:
            raise TooLarge("reply too large (%d bytes)" % declared)
        chunks, size = [], 0
        while True:
            chunk = resp.read(64 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > max_bytes:
                raise TooLarge("reply too large (> %d bytes)" % max_bytes)
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        resp.close()


def open_stream(url, timeout=60, headers=None):
    """Open an HTTP response to read in chunks (EPG guide, downloads). headers: e.g. Range."""
    return _open(url, timeout, headers)


def get_json(url, timeout=15, headers=None, verify=False):
    data = http_get(url, timeout, headers, verify=verify)
    if not data:
        return None
    if PY3 or isinstance(data, bytes):
        data = data.decode("utf-8", "replace")
    return json.loads(data)


def ensure_dir(path):
    if not os.path.isdir(path):
        try:
            os.makedirs(path)
        except OSError:
            pass
    return path


def cached_image_path(url):
    if not url:
        return ""
    name = hashlib.md5(url.encode("utf-8")).hexdigest()
    ext = ".png" if url.lower().split("?")[0].endswith(".png") else ".jpg"
    return os.path.join(ensure_dir(os.path.join(CACHE_DIR, "img")), name + ext)


def image_kind(data):
    """Format from the first bytes; None when the box decoder cannot read it (WebP, HTML...)."""
    head = data[:12]
    if head[:3] == b"\xff\xd8\xff":
        return "jpg"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    return None


def download(url, timeout=15):
    """Download an image into the cache and return the local path ('' on failure
    or when the box cannot show that format)."""
    if not url:
        return ""
    path = cached_image_path(url)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    try:
        data = http_get(url, timeout, max_bytes=MAX_IMAGE_BYTES)
        if not data or len(data) < 100:
            return ""
        if image_kind(
                data) is None:          # WebP, error pages...: the decoder would hang
            return ""
        tmp = "%s.%d.part" % (path, threading.current_thread().ident or 0)
        with open(tmp, "wb") as f:
            f.write(data)
        os.rename(tmp, path)
        note_cached(len(data))
        return path
    except Exception:
        return ""


# ------------------------------------------------------------------
# /tmp/xcdiamond upkeep: posters and TMDB answers would otherwise fill the RAM
# ------------------------------------------------------------------
_prune_state = {"written": 0, "lock": threading.Lock()}


def note_cached(nbytes):
    """Count the bytes added to the cache; prune now and then (in the calling worker thread)."""
    with _prune_state["lock"]:
        _prune_state["written"] += nbytes
        due = _prune_state["written"] > 4 * 1024 * 1024
        if due:
            _prune_state["written"] = 0
    if due:
        prune_cache()


def prune_cache(
    max_bytes=CACHE_MAX_BYTES,
    max_age=CACHE_MAX_AGE,
    folders=(
        "img",
        "tmdb")):
    """Delete expired files, then the least recently used ones until the cache fits in max_bytes.
    Returns (files removed, bytes kept)."""
    now = time.time()
    files, removed = [], 0
    for sub in folders:
        base = os.path.join(CACHE_DIR, sub)
        try:
            names = os.listdir(base)
        except OSError:
            continue
        for name in names:
            path = os.path.join(base, name)
            try:
                st = os.stat(path)
            except OSError:
                continue
            last = max(st.st_mtime, st.st_atime)
            if now - \
                    last > max_age or name.endswith(".part") and now - st.st_mtime > 600:
                try:
                    os.remove(path)
                    removed += 1
                except OSError:
                    pass
                continue
            files.append((last, st.st_size, path))
    total = sum(f[1] for f in files)
    if total > max_bytes:
        files.sort()                       # oldest first
        for last, size, path in files:
            if total <= max_bytes * 0.8:   # leave some room, so it does not run at every image
                break
            try:
                os.remove(path)
                total -= size
                removed += 1
            except OSError:
                pass
    return removed, total


# ------------------------------------------------------------------
# Threads
# ------------------------------------------------------------------
def on_main(func, *args):
    """Run func(*args) in the Enigma2 GUI thread (the Enigma2 API is not thread safe).
    Called from the GUI thread it runs at the next reactor turn; outside Enigma2 it runs now."""
    try:
        from twisted.internet import reactor
        if getattr(reactor, "running", False):
            reactor.callFromThread(func, *args)
            return
    except ImportError:
        pass
    func(*args)


def _log_failure(failure):
    try:
        print(
            "[XCDiamond] background task error: %s" %
            failure.getErrorMessage())
    except Exception:
        pass
    return None


def run_async(func, args=(), callback=None, errback=None):
    """Run func(*args) in a thread; callback/errback run in the GUI thread.
    An exception raised by the callback is logged, it does not call errback as well.
    Outside Enigma2 (tests) everything runs immediately."""
    try:
        from twisted.internet import threads
    except ImportError:
        threads = None
    if threads is None:
        try:
            result = func(*args)
        except Exception as e:
            if errback:
                errback(e)
            return None
        if callback:
            callback(result)
        return None
    d = threads.deferToThread(func, *args)

    def ok(result):
        if callback:
            callback(result)

    def failed(failure):
        if errback:
            errback(failure.value)
        else:
            _log_failure(failure)

    d.addCallbacks(ok, failed)
    # errors of callback/errback themselves: logged only
    d.addErrback(_log_failure)
    return d
